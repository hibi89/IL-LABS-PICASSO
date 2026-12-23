"""Identity and explicit grants. Session credentials never enter a business record."""
import hmac
import re
import secrets
import time
from datetime import datetime, timedelta

from .contract import Fault, now, sha, today
from .decision import permitted
from .vault import authentic, identifier, password_hash, portable_key

ROLES = {"reader", "editor", "approver", "operator"}
ACCOUNT = re.compile(r"[\w.-]{2,40}", re.UNICODE)
GROUP = re.compile(r"[\w.-]{1,48}", re.UNICODE)
IDLE = 15 * 60
BLOCK_SECONDS = 120
MAX_FAILURES = 5


def check(condition, message="입력 내용을 확인하세요.", code="FORMAT"):
    if not condition:
        raise Fault(code, message, 422)


def text(value, limit=512, optional=False):
    check(isinstance(value, str) and len(value) <= limit and "\0" not in value and (optional or value.strip()))
    return value.strip()


def role(actor, *roles):
    if not actor or actor["role"] not in roles or not actor["enabled"]:
        raise Fault()


def permission_id(state):
    return sha({k: state[k] for k in ("org", "groups", "users", "epoch", "access_id", "policy")})


def setup(tx, payload):
    if tx.s:
        raise Fault()
    people, groups = payload.get("users"), payload.get("groups")
    check(isinstance(people, list) and len(people) == 5, "개인 계정 5개가 필요합니다.")
    check(isinstance(groups, list) and all(isinstance(g, str) and GROUP.fullmatch(g) for g in groups)
          and len(set(groups)) == len(groups) and "ALL" in groups and len(groups) <= 32, "열람군 등록값을 확인하세요.")
    title = text(payload.get("name"), 64)
    users, passwords = {}, set()
    for person in people:
        check(isinstance(person, dict))
        uid = text(person.get("id"), 40)
        role_name, grants = text(person.get("role")), person.get("groups")
        check(ACCOUNT.fullmatch(uid) and uid.casefold() not in {i.casefold() for i in users},
              "계정 ID는 공백 없는 고유 문자열 2~40자로 입력하세요.")
        check(role_name in ROLES and isinstance(grants, list) and all(g in groups for g in grants)
              and (not grants if role_name == "operator" else "ALL" in grants), "역할과 열람군 조합을 확인하세요.")
        password = person.get("password")
        check(isinstance(password, str) and password not in passwords and password.casefold() != uid.casefold(),
              "서로 다른 개인 암호를 사용하세요.")
        users[uid] = dict(id=uid, role=role_name, groups=sorted(set(grants)), deny=[],
                          enabled=True, verifier=password_hash(password))
        passwords.add(password)
    check({a["role"] for a in users.values()} == ROLES and sum(a["role"] == "operator" for a in users.values()) == 1,
          "열람·작성·승인 계정과 운영자 한 명을 지정하세요.")
    secret = secrets.token_hex(32)
    tx.s = dict(schema=1, name=title, org=identifier(), users=users, groups=sorted(groups), policy={},
                key_check=sha(portable_key(secret)), seen={}, epoch=1, access_id=identifier(), roster_at="",
                created=now(), locked=False, events=0, chain="", active="", revision=1, editions=0,
                records=0, backup={}, attempts={}, restore=None, generation=identifier())
    tx.log("SETUP", "system")
    return {"org": tx.s["org"], "key": secret, "name": title}


def verify_credential(tx, user, password, bucket, stamp):
    # Failures are persisted in the calling transaction, including recovery mode.
    attempts = tx.s["attempts"]
    limit = attempts.get(bucket, {})
    limited = limit.get("until", 0) > stamp
    if limit.get("until") and not limited:
        limit = {}
    ok = authentic(password, user["verifier"] if user else None)
    if limited or not ok or not user or not user["enabled"]:
        if not limited:
            count = limit.get("count", 0) + 1
            attempts[bucket] = {"count": count, "until": stamp + BLOCK_SECONDS if count >= MAX_FAILURES else 0}
            tx.log("LOGIN_FAILED", user["id"] if user else "unknown")
        return False
    attempts.pop(bucket, None)
    return True


def login(tx, payload, now_seconds):
    """Return a failure sentinel so the transaction commits the lockout."""
    s = tx.s
    if not s or s["locked"]:
        return Fault("LOCKED", "설치 상태와 복원 잠금을 확인하세요.", 403)
    uid = text(payload.get("id", ""), 40, optional=True)
    person = s["users"].get(uid)
    if not verify_credential(tx, person, payload.get("password"), uid if person else "_", now_seconds):
        return Fault("AUTH", "로그인할 수 없습니다. 계정과 암호를 확인하세요. 5회 실패 시 2분간 잠깁니다.", 401)
    s["generation"] = identifier()
    tx.log("LOGIN", uid)
    return person


def backup_due(s):
    last = s["backup"]
    if not last:
        return True
    age = datetime.fromisoformat(now()) - datetime.fromisoformat(last["at"])
    return age < timedelta(0) or age > timedelta(hours=24) or last["revision"] != s["revision"]


def public_profile(s, actor):
    return {"id": actor["id"], "role": actor["role"], "groups": actor["groups"],
            "name": s["name"], "today": today(), "idle": IDLE}


def members(tx, actor):
    role(actor, "reader", "editor", "approver")
    return {"recipients": [i for i, u in tx.s["users"].items() if u["enabled"] and u["role"] != "operator"
                           and i != actor["id"]]}


def admin(tx, actor):
    role(actor, "operator")
    people = [{k: a[k] for k in ("id", "role", "enabled", "groups")} | {"restrictions": len(a["deny"])}
              for a in tx.s["users"].values()]
    # Do not expose the identifiers of denied clauses to operators.
    return {"org": tx.s["org"], "users": people, "groups": tx.s["groups"], "backup": tx.s["backup"],
            "due": backup_due(tx.s), "roster": tx.s["roster_at"], "epoch": tx.s["epoch"],
            "roster_id": tx.s["access_id"], "restore": tx.s["restore"],
            "audit": [{"action": e["action"], "actor": e["actor"], "at": e["at"], "seq": e["seq"]}
                      for _, e in tx.all("audit", True, 100)]}


def change_secret(tx, actor, payload):
    if not verify_credential(tx, actor, payload.get("current"), actor["id"], time.time()):
        return Fault("AUTH", "현재 암호를 확인하세요. 5회 실패 시 2분간 변경이 제한됩니다.", 403)
    new = payload.get("new")
    check(new != payload["current"] and new != actor["id"], "새로운 암호를 입력하세요.")
    actor["verifier"] = password_hash(new)
    tx.s["generation"] = identifier()
    tx.mark(policy=True)
    tx.log("PASSWORD", actor["id"])
    return {"status": "LOGOUT"}


def restriction(payload):
    scope = text(payload.get("scope"))
    keys = {"clause": ["id"], "doc": ["doc"], "version": ["doc", "version"]}.get(scope)
    check(keys)
    terms = payload.get("values")
    check(isinstance(terms, dict))
    return {k: text(terms.get(k), 128) for k in keys}


def access(tx, actor, payload):
    role(actor, "operator")
    s = tx.s
    action = text(payload.get("action"))
    target = s["users"].get(text(payload.get("target"), 40))
    if not target or target["role"] == "operator":
        raise Fault()
    check(payload.get("epoch") == s["epoch"], "명부가 바뀌었습니다. 다시 열어 주세요.", "STALE")
    reason = text(payload.get("reason"))
    rid = identifier()
    change = {"id": rid, "action": action, "target": target["id"], "author": actor["id"], "reason": reason,
              "at": now(), "epoch": s["epoch"]}
    if action in ("remove", "grant"):
        group = text(payload.get("group"))
        check(group in s["groups"] and group != "ALL", "유효한 제한 열람군을 선택하세요.")
        change["group"] = group
    if action in ("deny", "allow"):
        change["rule"] = restriction(payload)
    if action in ("grant", "allow", "enable"):
        # A pending request must have a possible second signatory.
        check(any(a["enabled"] and a["role"] == "approver" and may_confirm(a, change, s)
                  for a in s["users"].values()),
              "해당 변경을 독립 확인할 승인자가 없습니다. 기존 제한을 유지합니다.", "NO_REVIEWER")
        change["status"] = "PENDING"
        tx.put("access", rid, change)
        tx.mark()
        tx.log("ACCESS_REQUEST", actor["id"], rid)
        return {"status": "PENDING", "id": rid}
    if action == "disable":
        check(target["enabled"], "이미 중지된 계정입니다.")
        target["enabled"] = False
    elif action == "remove":
        check(group in target["groups"], "회수할 열람군이 없습니다.")
        target["groups"].remove(group)
    elif action == "deny":
        check(change["rule"] not in target["deny"], "동일한 제한이 있습니다.")
        target["deny"].append(change["rule"])
    else:
        raise Fault("FORMAT", "변경할 항목을 확인하세요.", 422)
    change["status"] = "APPLIED"
    tx.put("access", rid, change)
    tx.mark(policy=True)
    tx.log("ACCESS_REVOKED", actor["id"], rid)
    return {"status": "APPLIED", "id": rid}


def may_confirm(actor, item, s):
    if actor["id"] in (item["author"], item["target"]):
        return False
    # A grant cannot be approved by a principal lacking that scope.
    if item["action"] == "grant":
        return item["group"] in actor["groups"] and not actor["deny"]
    return set(s["groups"]).issubset(actor["groups"]) and not actor["deny"]


def grants(tx, actor):
    role(actor, "approver")
    return {"pending": [v for _, v in tx.all("access", True) if v["status"] == "PENDING"
                        and v["epoch"] == tx.s["epoch"] and may_confirm(actor, v, tx.s)]}


def authorize(tx, actor, payload):
    role(actor, "approver")
    rid = text(payload.get("id"), 64)
    req = tx.get("access", rid, False)
    if not req or not may_confirm(actor, req, tx.s):
        raise Fault()
    check(req["status"] == "PENDING" and req["epoch"] == tx.s["epoch"], "명부가 변경되었습니다.", "STALE")
    req.update(reviewer=actor["id"], decided=now(), memo=text(payload.get("memo")))
    target = tx.s["users"][req["target"]]
    if payload.get("confirm") is True:
        if req["action"] == "grant" and req["group"] not in target["groups"]:
            target["groups"].append(req["group"])
            target["groups"].sort()
        elif req["action"] == "allow" and req["rule"] in target["deny"]:
            target["deny"].remove(req["rule"])
        elif req["action"] == "enable" and not target["enabled"]:
            target["enabled"] = True
        else:
            raise Fault("FORMAT", "적용할 변경이 없습니다.", 422)
        req["status"] = "APPLIED"
        tx.mark(policy=True)
    else:
        tx.mark()
        req["status"] = "REJECTED"
    tx.put("access", rid, req, True)
    tx.log("ACCESS_" + req["status"], actor["id"], rid)
    return {"status": req["status"]}


def current_read(s, actor, row):
    """An observed edition and the latest policy must BOTH allow historical reads."""
    control = s["policy"].get(row["id"])
    return bool(control and control["state"] == "APPROVED" and control["acl"] in actor["groups"]
                and control["published"] <= today() and permitted(actor, row))


def scoped_book(s, actor, book):
    if not book:
        return None
    rows = {i: row for i, row in book["rows"].items() if current_read(s, actor, row)}
    return {**book, "rows": rows}
