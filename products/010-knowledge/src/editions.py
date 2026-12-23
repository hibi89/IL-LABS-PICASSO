"""Full-edition import, preview, four-eyes approval and atomic activation."""
from .accounts import backup_due, check, role, text
from .contract import (Fault, difference, fingerprint, notices, now, parse, sha, unpack, warnings)
from .decision import permitted
from .vault import identifier, require


def may_edit(actor, *books):
    for book in books:
        if book and not all(permitted(actor, row) for row in book["rows"].values()):
            raise Fault("DENY", "이 작업을 수행할 수 없습니다.")
    return True


def prepare(tx, actor, uploads, base):
    role(actor, "editor", "approver")
    previous = tx.book()
    may_edit(actor, previous)
    check(base == tx.s["active"], "새 승인본이 있습니다. 검증부터 다시 시작하세요.", "STALE")
    check(isinstance(uploads, dict) and len(uploads) == 3, "세 원장을 함께 선택하세요.")
    book = parse({k: unpack(v) for k, v in uploads.items()}, tx.s["groups"], tx.s["seen"])
    may_edit(actor, book)
    return previous, book


def preview_summary(previous, book, detailed):
    delta = difference(previous, book, detailed)
    rows = book["rows"]
    # Carry forward the previously approved notice only for the very same
    # relationship and date. A link-local locator follows a reordered file.
    prior = {(e["old_id"], e["new_id"], e["effective"], e["kind"]): e
             for e in (previous or {}).get("edges", []) if "notice" in e}
    suggested = {}
    if not detailed:
        for edge in book["edges"]:
            former = prior.get((edge["old_id"], edge["new_id"], edge["effective"], edge["kind"]))
            if former:
                note = dict(former["notice"])
                if note["locator"] == f'links.csv #{former["record"]}':
                    note["locator"] = f'links.csv #{edge["record"]}'
                suggested[str(edge["record"])] = note
    return {"prior_notices": suggested, "counts": {"rows": len(rows), "edges": len(book["edges"]),
                       "terms": len(book["terms"]), "changed": len(delta),
                       "risk": sum(bool(d["risk"]) for d in delta)},
            "groups": sorted({r["acl"] for r in rows.values()}), "topics": sorted({r["topic"] for r in rows.values()}),
            "rules": list(rows.values()), "terms": list(book["terms"].values()), "edges": book["edges"],
            "warnings": warnings(book), "changes": delta, "hashes": book["hashes"],
            "manual": book.get("manual", previous.get("manual", []) if previous else [])}


def preview(tx, actor, payload):
    role(actor, "editor")
    prior, book = prepare(tx, actor, payload.get("files"), payload.get("base"))
    return preview_summary(prior, book, False)


def submit(tx, actor, payload):
    role(actor, "editor")
    base = payload.get("base")
    prior, book = prepare(tx, actor, payload.get("files"), base)
    notices(book, payload.get("notices", {}), payload.get("manual", []))
    signature = sha(book)
    if prior and prior["approval"]["digest"] == signature:
        return {"status": "IDEMPOTENT", "id": base}
    for rid, meta in tx.all("request", True):
        if meta["base"] == base and meta["digest"] == signature and meta["status"] == "PENDING":
            return {"status": "IDEMPOTENT", "id": rid}
    delta = difference(prior, book)
    risk = sum(bool(d["risk"]) for d in delta)
    reason = text(payload.get("reason", ""), 1000, True)
    check(not risk or reason, "소실·권한·기간·정책 변경의 사유를 적어 주세요.", "BLOCK_PUBLISH")
    check(payload.get("verified") is True, "원문 위치와 비교 항목, 제한 업무의 회신 정책을 대조하세요.")
    rid = identifier()
    item = dict(id=rid, author=actor["id"], at=now(), base=base, reason=reason, digest=signature,
                status="PENDING", risk=risk, rows=len(book["rows"]), changes=len(delta), manual=book["manual"],
                notices=payload.get("notices", {}), files=payload["files"])
    tx.put("request", rid, item)
    tx.mark()
    tx.log("SUBMIT", actor["id"], rid)
    return {"status": "PENDING", "id": rid, "risk": risk, "changes": len(delta)}


def reviewable(tx, actor, item):
    if actor["role"] == "editor" and item["author"] != actor["id"]:
        return False
    prev = tx.book(item["base"]) if item["base"] else None
    try:
        may_edit(actor, prev)
        book = parse({k: unpack(v) for k, v in item["files"].items()}, tx.s["groups"])
        may_edit(actor, book)
        # Losing a current grant also revokes the old review channel.
        for original in (prev, book):
            if original and any(tx.s["policy"].get(i, {"acl": r["acl"]})["acl"] not in actor["groups"]
                                for i, r in original["rows"].items()):
                return False
        return True
    except Fault as e:
        if e.code != "DENY":
            raise
        return False


def queue(tx, actor):
    role(actor, "editor", "approver")
    may_edit(actor, tx.book())
    entries = []
    for _, req in tx.all("request", True):
        if reviewable(tx, actor, req):
            item = {k: req[k] for k in ("id", "author", "at", "status", "risk", "rows", "changes")}
            if item["status"] == "PENDING" and req["base"] != tx.s["active"]:
                item["status"] = "STALE"
            entries.append(item)
    return {"base": tx.s["active"], "items": entries, "backup_due": backup_due(tx.s)}


def request_item(tx, actor, payload):
    role(actor, "editor", "approver")
    req = tx.get("request", text(payload.get("id"), 64), False)
    if not req or not reviewable(tx, actor, req):
        raise Fault()
    return req


def inflate(tx, req):
    old = tx.book(req["base"]) if req["base"] else None
    book = parse({k: unpack(v) for k, v in req["files"].items()}, tx.s["groups"])
    notices(book, req["notices"], req["manual"])
    require(sha(book) == req["digest"])
    return old, book


def detail(tx, actor, payload):
    req = request_item(tx, actor, payload)
    old, book = inflate(tx, req)
    return {**preview_summary(old, book, True), "request": {k: v for k, v in req.items() if k != "files"},
            "stale": req["base"] != tx.s["active"], "backup_due": backup_due(tx.s)}


def decide_request(tx, actor, payload, checkpoint):
    req = request_item(tx, actor, payload)
    rid = req["id"]
    action = payload.get("action")
    if action == "cancel":
        role(actor, "editor")
        if actor["id"] != req["author"]:
            raise Fault()
    else:
        role(actor, "approver")
        if actor["id"] == req["author"]:
            raise Fault()
    if action == "approve" and req["status"] == "APPROVED" and req["reviewer"] == actor["id"]:
        return {"status": "IDEMPOTENT", "id": rid}
    check(req["status"] == "PENDING", "이미 처리한 심사입니다.", "STALE")
    check(action in ("approve", "reject", "cancel"), "처리 방법을 선택하세요.")
    memo = text(payload.get("memo", ""), 1000, action != "reject")
    if action == "approve":
        check(req["base"] == tx.s["active"] and payload.get("digest") == req["digest"],
              "승인 대상이나 기준판이 달라졌습니다. 새 원장으로 다시 검증하세요.", "STALE")
        check(payload.get("verified") is True, "원문과 연결·공개 범위 확인이 필요합니다.", "BLOCK_PUBLISH")
        check(not req["risk"] or (req["reason"] and payload.get("risk") is True and memo),
              "변경 사유에 대한 별도 확인과 승인 근거가 필요합니다.", "BLOCK_PUBLISH")
        check(not backup_due(tx.s), "운영자가 게시 전 최신 백업을 별도 매체에서 다시 검증해야 합니다.", "BACKUP_REQUIRED")
        prev, book = prepare(tx, actor, req["files"], req["base"])
        notices(book, req["notices"], req["manual"])
        require(sha(book) == req["digest"])
        require(req["risk"] == sum(bool(d["risk"]) for d in difference(prev, book)))
        require(req["rows"] == len(book["rows"]))
        sid = identifier()
        approved = dict(id=sid, org=tx.s["org"], digest=req["digest"], author=req["author"],
                        reviewer=actor["id"], at=now(), number=tx.s["editions"] + 1)
        book["approval"] = approved
        tx.put("source", sid, req["files"])
        checkpoint("source_saved", tx)
        tx.put("edition", sid, book)
        checkpoint("index_write", tx)
        tx.book(sid, verify=True)
        policy_changed = False
        for i, r in book["rows"].items():
            tx.s["seen"][i] = fingerprint(r)
            control = {col: r[col] for col in ("state", "acl", "published")}
            if tx.s["policy"].get(i) != control:
                policy_changed = True
                tx.s["policy"][i] = control
        checkpoint("approving", tx)
        tx.s["editions"] += 1
        tx.mark(policy=policy_changed)
        req["edition"] = sid
        checkpoint("before_publication", tx)
        tx.s["active"] = sid
    if action != "approve":
        tx.mark()
    req.update(status={"approve": "APPROVED", "reject": "REJECTED", "cancel": "CANCELLED"}[action],
               memo=memo, decided=now(), reviewer=actor["id"])
    tx.put("request", rid, req, replace=True)
    tx.log(req["status"], actor["id"], rid)
    return {"status": req["status"], "id": rid}
