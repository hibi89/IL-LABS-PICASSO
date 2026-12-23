"""The server recomputes before storing or copying. No client-supplied citations."""
from .accounts import check, current_read, role, scoped_book, text
from .contract import Fault, now, sha, today, valid_date
from .decision import (clean_request, decide, dependencies, qualified, status, suggestions)
from .vault import verify_record

READERS = ("reader", "editor", "approver")


def search(tx, actor, data):
    role(actor, *READERS)
    book = scoped_book(tx.s, actor, tx.book())
    answer = decide(book, actor, data)
    if not answer["before"] and not answer["after"]:
        return answer
    answer.update(conditions=clean_request(data), approval=book["approval"])
    answer["proof"] = sha([actor["id"], tx.s["access_id"], answer])
    return answer


def suggest(tx, actor, data):
    role(actor, *READERS)
    return {"terms": suggestions(scoped_book(tx.s, actor, tx.book()), actor, data)}


def original(tx, actor, data):
    role(actor, *READERS)
    i = text(data.get("id", ""), 128, True)
    known = data.get("known", today())
    if not valid_date(known):
        return status("INVALID", "자료 기준일을 확인하세요.")
    book = scoped_book(tx.s, actor, tx.book())
    if book:
        seen = qualified(book["rows"], actor, min(known, today()))
        row = seen.get(i)
        if row:
            timeline = sorted((v for v in seen.values() if v["doc"] == row["doc"] and
                               v["lineage"] == row["lineage"]), key=lambda v: (v["start"], v["id"]))
            return {"status": "SOURCE", "row": row, "history": timeline, "approval": book["approval"]}
    return status()


def can_open(s, actor, book, result):
    return all(i in book["rows"] and current_read(s, actor, book["rows"][i])
               for i in dependencies(result))


def load_record(tx, actor, reference):
    role(actor, *READERS)
    rec = tx.get("record", reference, False)
    if not rec or actor["id"] not in (rec["author"], rec["recipient"]):
        raise Fault()
    book = verify_record(tx, reference, rec)
    if not can_open(tx.s, actor, book, rec["result"]):
        raise Fault()
    return rec


def save(tx, actor, payload, checkpoint):
    role(actor, *READERS)
    ticket = text(payload.get("ticket"), 96)
    check(len(ticket) >= 16, "저장 요청을 새로 시작하세요.")
    ref = sha([tx.s["org"], actor["id"], ticket])[:24]
    existing = tx.get("record", ref, False)
    if existing:
        check(existing["request_digest"] == sha(payload), "이미 사용한 저장 요청입니다.", "STALE")
        return {"status": "IDEMPOTENT", "record": load_record(tx, actor, ref)}
    verdict = search(tx, actor, payload.get("conditions"))
    check(verdict.get("proof") and verdict["proof"] == payload.get("proof"),
          "결과가 바뀌었거나 근거가 없습니다. 다시 조회하세요.", "STALE")
    check(payload.get("checked") is True, "근거 범위와 인계 대상을 확인하세요.")
    memo = text(payload.get("memo", ""), 1200, optional=verdict["certainty"] == "YES")
    if verdict["certainty"] != "YES":
        check(verdict["status"] in ("REVIEW", "CONFLICT") and payload.get("kind") == "NOTE",
              "검토 메모만 남길 수 있습니다.", "BLOCK_ISSUE")
    else:
        check(payload.get("kind") == "CITATION", "저장할 기록의 종류를 확인하세요.")
    target = text(payload.get("recipient", ""), 40, True) or actor["id"]
    book = tx.book(verdict["approval"]["id"])
    person = tx.s["users"].get(target)
    if not person or not can_open(tx.s, person, book, verdict):
        raise Fault("DENY", "현재 수신자에게 이 기록을 지정할 수 없습니다.")
    rec = {"id": ref, "request_digest": sha(payload), "result": verdict, "author": actor["id"],
           "org": tx.s["org"], "sid": book["approval"]["id"], "at": now(),
           "recipient": target, "kind": payload["kind"], "memo": memo}
    rec["seal"] = sha(rec)
    tx.put("record", ref, rec)
    checkpoint("record_write", tx)
    tx.s["records"] += 1
    tx.mark()
    tx.log("RECORD", actor["id"], ref)
    return {"status": "SAVED", "record": rec}


def reopen(tx, actor, data):
    record = load_record(tx, actor, text(data.get("id", ""), 64, True))
    tx.log("REOPEN", actor["id"], record["id"])
    return {"record": record}


def records(tx, actor, data):
    role(actor, *READERS)
    result = []
    for rid, rec in tx.all("record", True):
        if actor["id"] not in (rec["author"], rec["recipient"]):
            continue
        book = verify_record(tx, rid, rec)
        hit = rec["result"]
        if can_open(tx.s, actor, book, hit):
            result.append({"id": rid, "at": rec["at"], "label": hit["label"], "status": hit["status"],
                           "query": hit["conditions"]["query"], "date": hit["conditions"]["d1"],
                           "author": rec["author"], "recipient": rec["recipient"], "kind": rec["kind"]})
    return {"items": result}


def citation(tx, actor, payload):
    role(actor, *READERS)
    if payload.get("id"):
        hit = load_record(tx, actor, text(payload["id"], 64))["result"]
    else:
        hit = search(tx, actor, payload.get("conditions"))
        check(hit.get("proof") and hit["proof"] == payload.get("proof"),
              "근거나 조건이 변경되었습니다. 다시 조회하세요.", "STALE")
    check(hit["certainty"] == "YES" and payload.get("consent") is True,
          "확인한 근거만 복사할 수 있습니다.", "BLOCK_ISSUE")
    p, approved = hit["conditions"], hit["approval"]
    lines = ["[RuleLens · 현재 열람 범위의 승인 근거] " + hit["label"],
             f'{p["event"]} · {p["scope"]} · {p["d1"]}' + (" → " + p["d2"] if p["d2"] else ""),
             f'자료 기준일 {p["known"]} KST · 승인본 {approved["number"]} · {approved["at"]}']
    for r in hit["before"] + hit["after"]:
        lines.extend([f'{r["doc"]} {r["version"]} {r["number"]} · {r["title"]} · {r["owner"]}',
                      f'{r["start"]} ~ {r["end"] or "계속"} (종료일 제외) · {r["scope"]}',
                      r["text"], f'{r["locator"]} · {r["file"]} #{r["record"]} · {r["id"]}'])
    for e in hit["links"]:
        lines.append(f'{e["kind"]} {e["effective"]} · {e["file"]} #{e["record"]}')
        if "notice" in e:
            lines.append(" · ".join(e["notice"][k] for k in ("published", "locator", "reason")))
    tx.log("COPY", actor["id"])
    return {"plain": "\n".join(lines)}
