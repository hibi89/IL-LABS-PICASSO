"""Authenticated portable backup. Opening an older backup never grants access."""
from datetime import datetime, timedelta

import time

from .accounts import check, permission_id, role, text, verify_credential
from .contract import Fault, now, pack, sha, unpack
from .vault import (OBJECTS, SCHEMA, identifier, portable_key, portable_open,
                    portable_pack, require)

ACCESS_FIELDS = ("org", "groups", "users", "epoch", "access_id", "policy")
ARTIFACTS = ("backup", "roster")


def recovery_key(state, payload):
    key = portable_key(payload.get("key"))
    if sha(key) != state["key_check"]:
        raise Fault("KEY", "복구키와 보관 매체를 확인하세요.", 403)
    return key


def envelope(tx, kind):
    s = tx.s
    base = {"schema": SCHEMA, "at": now(), "kind": kind, "org": s["org"],
            "epoch": s["epoch"], "revision": s["revision"], "id": identifier()}
    if kind == "backup":
        base.update(manifest=tx.manifest(), state=s,
                    contents={k: [list(p) for p in tx.all(k)] for k in OBJECTS})
    elif kind == "roster":
        base.update(rights={k: s[k] for k in ACCESS_FIELDS}, digest=permission_id(s))
    else:
        raise Fault()
    return base


def create_media(tx, actor, payload):
    role(actor, "operator")
    kind = text(payload.get("kind"))
    key = recovery_key(tx.s, payload)
    bundle = envelope(tx, kind)
    encrypted = portable_pack(key, kind, bundle)
    check(len(encrypted) <= 90 * 1024 * 1024,
          "복원할 수 있는 파일 크기를 초과했습니다. 자료를 보존하고 운영 담당자에게 문의하세요.", "BACKUP")
    check(portable_open(key, kind, encrypted) == bundle, "내보낸 사본이 원본과 다릅니다.", "BACKUP")
    digest = sha(encrypted)
    tx.s["issued_" + kind] = digest
    tx.log("MEDIA_" + kind.upper(), actor["id"])
    return {"file": pack(encrypted), "hash": digest, "at": bundle["at"], "id": bundle["id"]}


def verify_media(tx, actor, payload):
    role(actor, "operator")
    kind = text(payload.get("kind"))
    check(kind in ARTIFACTS)
    body = unpack(payload.get("file"))
    obj = portable_open(recovery_key(tx.s, payload), kind, body)
    check(obj["org"] == tx.s["org"] and sha(body) == tx.s.get("issued_" + kind),
          "이 장비에서 최근에 만든 사본을 선택하세요.", "BACKUP")
    if kind == "backup":
        check(obj["revision"] == tx.s["revision"] and obj["epoch"] == tx.s["epoch"],
              "새 업무 기록이 있습니다. 다시 백업하세요.", "STALE")
        tx.s["backup"] = {k: obj[k] for k in ("revision", "at", "id")} | {"hash": sha(body)}
        stats = summarize(obj["manifest"])
    else:
        check(obj["digest"] == permission_id(tx.s), "권한 명부가 바뀌었습니다.", "STALE")
        tx.s["roster_at"] = obj["at"]
        stats = {"epoch": tx.s["epoch"], "access_id": tx.s["access_id"]}
    tx.log("VERIFIED_" + kind.upper(), actor["id"])
    return {"verified": True, "stats": stats, "hash": sha(body)}


def summarize(manifest):
    editions = manifest["editions"]
    return dict(editions=len(editions), rows=editions[-1]["rows"] if editions else 0,
                versions=editions[-1]["versions"] if editions else 0,
                lineages=editions[-1]["lineage"] if editions else 0,
                records=manifest["records"], events=manifest["events"], manifest=sha(manifest))


def read_backup(tx, payload):
    key = portable_key(payload.get("key"))
    file = unpack(payload.get("file"))
    obj = portable_open(key, "backup", file)
    if (obj["org"] != payload.get("org") or obj["state"]["key_check"] != sha(key)
            or (tx.s and (obj["org"] != tx.s["org"] or sha(key) != tx.s["key_check"]))):
        raise Fault("BACKUP", "조직 식별번호 또는 복구키가 일치하지 않습니다.", 422)
    require(obj["org"] == obj["state"]["org"] and not obj["state"]["locked"])
    require(obj["manifest"]["state"] == sha(obj["state"]) and obj["epoch"] == obj["state"]["epoch"])
    age = datetime.fromisoformat(now()) - datetime.fromisoformat(obj["at"])
    summary = {"stats": summarize(obj["manifest"]), "hash": sha(file), "at": obj["at"],
               "older": age > timedelta(hours=24) or age < timedelta(0),
               "current": None if not tx.s else {k: tx.s[k] for k in ("editions", "records", "events", "revision")}}
    return obj, summary


def restore(tx, actor, payload, checkpoint):
    if tx.s:
        role(actor, "operator")
    obj, summary = read_backup(tx, payload)
    if not payload.get("apply"):
        return summary
    check(payload.get("confirm") is True and payload.get("hash") == summary["hash"],
          "사본을 먼저 검증하고 현재 자료의 보존을 확인하세요.", "BACKUP")
    if tx.s:
        check(payload.get("revision") == tx.s["revision"], "작업 내용이 달라졌습니다. 다시 확인하세요.", "STALE")
    # Keep the latest independently known permission floor across a rollback.
    previous = tx.s
    floor = max(obj["epoch"], previous["epoch"] if previous else 0)
    mark = permission_id(previous) if previous and previous["epoch"] == floor else permission_id(obj["state"])
    tx.db.execute("DELETE FROM objects")
    checkpoint("restore_replace", tx)
    tx.s = obj["state"]
    for kind in OBJECTS:
        for k, v in obj["contents"][kind]:
            tx.put(kind, k, v)
    require(tx.manifest() == obj["manifest"])
    tx.s["locked"] = True
    tx.s["generation"] = identifier()
    tx.s["backup"] = {}
    tx.s["restore"] = dict(backup_at=obj["at"], at=now(), stats=summary["stats"],
                            prior=summary["current"], hash=summary["hash"], min_epoch=floor, floor_digest=mark,
                            verified=False, older=summary["older"])
    tx.log("RESTORE_LOCKED", actor["id"] if actor else "recovery")
    checkpoint("restore_checked", tx)
    return {"status": "LOCKED", "summary": summary}


def unlock(tx, payload):
    s = tx.s
    if not s or not s["locked"]:
        raise Fault()
    check(payload.get("confirm") is True, "최근 권한 명부를 독립 기록과 대조하세요.", "LOCKED")
    key = recovery_key(s, payload)
    doc = portable_open(key, "roster", unpack(payload.get("file")))
    access = doc["rights"]
    require(doc["digest"] == permission_id(access) and access["org"] == s["org"] == doc["org"])
    gate = s["restore"]
    if (access["epoch"] < gate["min_epoch"] or access["access_id"] != payload.get("access_id")
            or (access["epoch"] == gate["min_epoch"] and gate["floor_digest"] != doc["digest"])):
        raise Fault("LOCKED", "최신 명부와 독립 보관한 명부 번호를 확인하세요. 열람 잠금을 유지합니다.", 403)
    user = access["users"].get(text(payload.get("id"), 40))
    operator = user if user and user["role"] == "operator" else None
    if not verify_credential(tx, operator, payload.get("password"), "#recovery", time.time()):
        return Fault("LOCKED", "운영자 인증을 확인하세요. 5회 실패 시 2분간 복원이 제한됩니다.", 403)
    s.update({k: access[k] for k in ACCESS_FIELDS})
    # Outstanding requests may no longer reflect the custodian's latest policy.
    for kind in ("access", "request"):
        for rid, req in list(tx.all(kind)):
            if req["status"] == "PENDING":
                req.update(status="CANCELLED", memo="복원 후 원장·권한 재확인 필요", decided=now(), reviewer=user["id"])
                tx.put(kind, rid, req, True)
    s["locked"] = False
    s["attempts"] = {}
    s["generation"] = identifier()
    s["roster_at"] = doc["at"]
    s["revision"] += 1
    s["restore"].update(verified=True, checked_at=now(), checked_epoch=s["epoch"])
    tx.log("ROSTER_VERIFIED", user["id"])
    return {"status": "READY", "stats": summarize(tx.manifest()), "epoch": s["epoch"]}
