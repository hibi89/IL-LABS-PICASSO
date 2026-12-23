"""Cumulative ledger controls. Comparisons never change MD-1 monetary decisions."""

from collections import defaultdict
import json

from engine import FIELDS, KEY, PLACES, D
from store import dump, fail, log, one, load_items

KINDS = {"orders": "발주", "receipts": "입고", "invoices": "청구"}
TREND = {"added": "신규", "changed": "변경", "removed": "소멸", "same": "동일"}
UNCHECKED = "원천 대조 미확인"
PENDING = "원장 확인"
REQUESTED = "확인 요청"
DONE = "확인 완료"


def setup_controls(c):
    for sql in (
        "create table if not exists comparisons(bid integer primary key, fingerprint text not null, body text not null)",
        """create table if not exists guards(
            bid integer, item text, body text not null, status text not null,
            revision integer not null default 0, requester text not null default '',
            primary key (bid,item))""",
        "create table if not exists layouts(name text primary key, mapping text not null, owner text not null)",
    ):
        c.execute(sql)


def comparison(c, bid):
    row = one(c, "select body from comparisons where bid=?", bid)
    if row:
        return json.loads(row[0])
    return dict(
        status=UNCHECKED, legacy=True, counts={}, ledger={}, items={}, previous_cut=None
    )


def gates(c, bid):
    result = {}
    for r in c.execute("select * from guards where bid=?", (bid,)):
        result[r["item"]] = dict(
            **json.loads(r["body"]),
            status=r["status"],
            revision=r["revision"],
            requester=r["requester"],
        )
    return result


def tagged(rows):
    """Stable ledger identity within a PO. Ignore CSV position, display filename and row renumbering."""
    docs = {
        (r["source"], r["row_id"]): (r.get("doc", ""), r.get("seq", ""))
        for r in rows
        if r["included"]
    }
    by = defaultdict(dict)
    for r in rows:
        if not r["included"]:
            continue
        kind = r["source"]
        ident = (kind, *(r[k] for k in KEY), r.get("doc", ""), r.get("seq", ""))

        def value(k):
            v = r[k]
            if k in PLACES:
                return D(v)
            if k == "ref" and v:
                return docs.get((kind, v), ("unresolved", v))
            return v

        values = tuple(value(k) for k in FIELDS[kind] if k != "row_id")
        by[ident].setdefault(values, []).append(r)
    return by


def change_log(old, new):
    # Fast path only for exactly equal business fields, references and cutoff membership.
    if len(old) == len(new) and all(
        a["source"] == b["source"]
        and a["included"] == b["included"]
        and all(a[k] == b[k] for k in FIELDS[a["source"]])
        for a, b in zip(old, new)
    ):
        return []
    a, b = tagged(old), tagged(new)
    changes = []
    for ident in sorted(a.keys() | b.keys()):
        left, right = a.get(ident, {}), b.get(ident, {})
        # Remove equal records as a multiset, not a dict keyed by a possibly duplicate document.
        before, after = [], []
        for values in sorted(left.keys() | right.keys(), key=repr):
            x, y = left.get(values, []), right.get(values, [])
            common = min(len(x), len(y))
            before.extend(x[common:])
            after.extend(y[common:])
        for i in range(max(len(before), len(after))):
            x = before[i] if i < len(before) else None
            y = after[i] if i < len(after) else None
            op = "added" if not x else "removed" if not y else "changed"
            kind = ident[0]
            diff = {
                k: [(x or {}).get(k), (y or {}).get(k)]
                for k in FIELDS[kind]
                if k != "row_id" and (x or {}).get(k) != (y or {}).get(k)
            }
            changes.append(
                dict(
                    kind=kind,
                    op=op,
                    doc=ident[-2],
                    seq=ident[-1],
                    old_row=(x or {}).get("row_id"),
                    new_row=(y or {}).get("row_id"),
                    fields=diff,
                )
            )
    return changes


def describe(change):
    key = change["doc"] or change["old_row"] or change["new_row"]
    return f"{KINDS[change['kind']]} {key}" + (
        f" / {change['seq']}" if change["seq"] else ""
    )


def compare(c, previous, data, policy):
    """Compare one organization's full cumulative extracts. Only included rows affect controls."""
    prev = one(c, "select cut,policy from batches where id=?", previous)
    by_id = {x["id"]: x for x in data["results"]}
    counts = dict.fromkeys(TREND, 0)
    ledger = {k: dict(added=0, changed=0, removed=0) for k in FIELDS}
    diffs = {}
    flags = {}
    carry = gates(c, previous)
    prior_ids = set()

    def visit(old, x):
        ident = (x or old)["id"]
        changes = (
            change_log(old["rows"] if old else [], x["rows"] if x else [])
            if prev
            else []
        )
        policy_changed = bool(prev and prev["policy"] != policy)
        status = (
            "added"
            if old is None
            else "removed"
            if x is None
            else (
                "changed"
                if changes
                or policy_changed
                or any(
                    x[k] != old[k] for k in ("decision", "delta", "reasons", "similar")
                )
                else "same"
            )
        )
        counts[status] += 1
        if not prev:
            for r in x["rows"]:
                if r["included"]:
                    ledger[r["source"]]["added"] += 1
            return
        for ch in changes:
            ledger[ch["kind"]][ch["op"]] += 1
        if status != "same":
            diffs[ident] = dict(
                trend=status, changes=changes, policy_changed=policy_changed
            )
        reasons = []
        if not x:
            reasons.append("발주 단위 소멸")
        if any(r["op"] == "removed" for r in changes):
            reasons.append("원장 행 누락")
        if (
            old
            and x
            and old["stage"] not in ("이월", "일치", "종결")
            and x["decision"] == "MATCH"
        ):
            reasons.append("미결 → 일치")
        if reasons:
            ref = old or x
            flags[ident] = dict(
                key=ref["key"],
                item=ref["item"],
                origin=previous,
                reasons=reasons,
                changes=changes,
                old_delta=old["delta"] if old else None,
            )

    if prev:
        for old in load_items(c, previous):
            prior_ids.add(old["id"])
            visit(old, by_id.get(old["id"]))
    for ident, x in by_id.items():
        if ident not in prior_ids:
            visit(None, x)
    # An unrelated third import cannot clear an unresolved removal. A fresh review is required.
    for ident, g in carry.items():
        if g["status"] == DONE:
            continue
        prior = {
            k: g[k]
            for k in ("key", "item", "origin", "reasons", "changes", "old_delta")
        }
        if ident in flags:
            current = flags[ident]
            prior["reasons"] = list(
                dict.fromkeys(prior["reasons"] + current["reasons"])
            )
            prior["changes"] += current["changes"]
        prior["continued_from"] = previous
        flags[ident] = prior
    return (
        dict(
            status=UNCHECKED,
            previous_cut=prev["cut"] if prev else None,
            ledger=ledger,
            counts=counts,
            items=diffs,
        ),
        flags,
    )


def record(c, bid, sig, comp, flags):
    c.execute("insert into comparisons values(?,?,?)", (bid, sig, dump(comp)))
    c.executemany(
        "insert into guards(bid,item,body,status) values(?,?,?,?)",
        ((bid, k, dump(d), PENDING) for k, d in flags.items()),
    )


def decorate(c, batch, rows):
    comp = comparison(c, batch["id"])
    flags = gates(c, batch["id"])
    comp["open"] = sum(g["status"] != DONE for g in flags.values())
    diffs = comp.pop("items")
    absent = dict(flags)
    for x in rows:
        i = x["id"]
        change = diffs.get(i, {})
        x["trend"] = change.get(
            "trend",
            "legacy"
            if comp.get("legacy")
            else "same"
            if batch["previous"]
            else "added",
        )
        if change:
            x["changes"] = change["changes"]
        if i in flags:
            x["gate"] = g = absent.pop(i)
            if g["status"] != DONE:
                x["base_stage"] = x["stage"]
                x["stage"] = g["status"]
    removed = []
    for i, g in absent.items():
        removed.append(
            dict(
                id=i,
                key=g["key"],
                item=g["item"],
                gate=g,
                absent=True,
                trend="removed" if i in diffs else "carried",
                changes=diffs.get(i, {}).get("changes", []),
                stage=g["status"],
                decision="MISSING",
                delta=None,
                rows=[],
                reasons=[],
                owner="",
                due="",
                revision=0,
            )
        )
    return comp, removed


def resolve(c, batch, user, role, p):
    if role not in ("buyer", "finance"):
        raise PermissionError
    bid = batch["id"]
    g = one(c, "select * from guards where bid=? and item=?", bid, p["id"])
    if not g:
        fail("원장 확인 대상이 아닙니다.")
    if (
        bid != one(c, "select max(id) from batches")[0]
        or p["revision"] != g["revision"]
    ):
        raise RuntimeError("최신 배치와 원장 확인 상태를 다시 확인하세요.")
    reason, proof = p["reason"].strip(), p["proof"].strip()
    if not reason or not proof or max(len(reason), len(proof)) > 500:
        fail("사유와 증빙 참조를 각각 1~500자로 입력하세요.")
    actor = g["requester"]
    if role == "buyer" and p["action"] == "요청" and g["status"] == PENDING:
        status, actor = REQUESTED, user
    elif (
        role == "finance"
        and p["action"] in ("확인", "반려")
        and g["status"] == REQUESTED
        and user not in {actor, batch["user"]}
    ):
        status = DONE if p["action"] == "확인" else PENDING
    else:
        raise PermissionError
    c.execute(
        "update guards set status=?,requester=?,revision=revision+1 where bid=? and item=?",
        (status, actor, bid, p["id"]),
    )
    log(
        c,
        user,
        "원장 " + p["action"],
        bid,
        p["id"],
        before=g["status"],
        after=status,
        proof=proof,
        reason=reason,
        version=g["revision"] + 1,
    )
