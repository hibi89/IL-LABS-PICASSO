"""One decision kernel for interactive queries and the frozen evidence record."""
from collections import defaultdict
from difflib import SequenceMatcher

from .contract import Fault, NO_SOURCE, literal, normal, today, valid_date

LABEL = {
    "FOUND": "근거 확인", "NONE": "근거 부족", "INVALID": "입력 오류", "REVIEW": "확인 필요",
    "CONFLICT": "상충", "MOVED": "이동", "EDITED": "문구 변경", "MOVED_EDITED": "이동 · 문구 변경",
    "UNCHANGED": "변경 없음", "ADDED": "신설", "DELETED": "폐지", "SOURCE": "원문 탐색",
}
FIELDS = ("mode", "query", "event", "scope", "d1", "d2", "known", "field", "doc")
ORDER = lambda r: (r["doc"], r["lineage"], r["id"])
BLOCK = frozenset({"REVIEW", "INVALID", "NONE", "CONFLICT", "SOURCE"})


def permitted(actor, row):
    if not actor.get("enabled") or actor["role"] == "operator" or row["acl"] not in actor["groups"]:
        return False
    for rule in actor.get("deny", []):
        # Restrictions are cumulative. Requests cannot supply any actor object.
        if all(row.get(dim) == val for dim, val in rule.items()):
            return False
    return True


def qualified(rows, actor, cutoff):
    return {i: r for i, r in rows.items() if permitted(actor, r)
            and r["state"] == "APPROVED" and r["published"] <= cutoff}


def covers(r, day):
    return r["start"] <= day and (not r["end"] or day < r["end"])


def by_scope(r, event, scope):
    return r["event"] == event and r["scope"] in (scope, "ALL")


def status(code="NONE", reason=NO_SOURCE, before=(), after=(), path="", links=(), parts=()):
    return dict(status=code, reason=reason, label=LABEL[code], certainty="NO" if code in BLOCK else "YES",
                before=list(before), after=list(after), before_ids=[r["id"] for r in before],
                after_ids=[r["id"] for r in after], match=path, links=list(links), parts=list(parts))


def clean_request(data):
    if not isinstance(data, dict):
        return None
    p = {k: data.get(k, "") for k in FIELDS}
    if not all(isinstance(v, str) and len(v) <= 512 and "\0" not in v for v in p.values()):
        return None
    return {k: v.strip() for k, v in p.items()}


def token_match(needle, row):
    s = normal(row["title"] + " " + row["text"])
    return all(t in s for t in needle.split())


def at_source(needle, r, p):
    if p["doc"] and p["doc"] != r["doc"]:
        return False
    if p["field"] in ("id", "number"):
        return r[p["field"]].strip() == p["query"]
    return token_match(needle, r)


def check_set(rows, automatic, manual):
    if not rows:
        return "NONE", NO_SOURCE
    if not automatic:
        return "REVIEW", "등록된 업무명과 일치하지 않아 제목·본문에서 찾은 후보만 표시합니다."
    if any(r["review"] == "MANUAL" or r["topic"] in manual for r in rows):
        return "REVIEW", "부칙·예외 또는 소관 부서의 해석이 필요합니다."
    if len({(r["doc"], r["lineage"]) for r in rows}) < len(rows):
        return "REVIEW", "같은 계보의 시행 기간이 겹칩니다. 시행 구간을 확인하세요."
    if len({(r["fact"], r["unit"]) for r in rows}) > 1:
        return "REVIEW", "비교 항목 또는 단위가 다릅니다. 조건을 함께 확인하세요."
    if len({r["value"] for r in rows}) > 1:
        return "CONFLICT", "같은 항목의 값이 다릅니다. 양쪽 원문을 소관 부서에 전달하세요."
    return "FOUND", ("같은 값의 승인 근거를 모두 표시합니다." if len(rows) > 1
                     else "현재 열람 범위에서 적용되는 승인 근거입니다.")


def highlight(a, b):
    left, right = literal(a), literal(b)
    # Cap quadratic worst-case cost for pathological repeated text. Never
    # truncate evidence. In very long changes keep the exact prefix and suffix.
    if left == right:
        return [[[left, False]], [[right, False]]]
    if len(left) * len(right) > 4_000_000:
        i = 0
        while i < min(len(left), len(right)) and left[i] == right[i]:
            i += 1
        j = 0
        while j < min(len(left), len(right)) - i and left[-1-j] == right[-1-j]:
            j += 1
        return [[[s[:i], False], [s[i:len(s)-j], True], [s[len(s)-j:], False]] for s in (left, right)]
    result = [[], []]
    for tag, i, j, k, n in SequenceMatcher(None, left, right, autojunk=False).get_opcodes():
        if i < j:
            result[0].append([left[i:j], tag != "equal"])
        if k < n:
            result[1].append([right[k:n], tag != "equal"])
    return result


def describe(left, right):
    if not left or not right:
        change = "ADDED" if right else "DELETED"
        diff = {}
    else:
        moved = literal(left["number"]) != literal(right["number"])
        diff = {k: highlight(left[k], right[k]) for k in ("title", "text", "event", "scope", "fact", "value", "unit")
                if literal(left[k]) != literal(right[k])}
        change = ("MOVED_EDITED" if moved else "EDITED") if diff else ("MOVED" if moved else "UNCHANGED")
    return {"before": left["id"] if left else "", "after": right["id"] if right else "",
            "change": change, "label": LABEL[change], "diff": diff}


def usable_edges(book, visible, known, start, end):
    return [e for e in book["edges"] if start < e["effective"] <= end
            and e["published"] <= known and all(not e[k] or e[k] in visible for k in ("old_id", "new_id"))]


def compare(book, p, visible, cutoff, left, right, path, checked):
    if not (left or right):
        return status()
    d1, d2 = p["d1"], p["d2"]
    edges = usable_edges(book, visible, cutoff, d1, d2)
    forward, origins = defaultdict(list), {}
    for e in edges:
        if e["old_id"]:
            forward[e["old_id"]].append(e)
        else:
            origins[e["new_id"]] = e

    def chain(a, b):
        if a is None:
            # A single new edition may itself have been superseded after an ADD.
            reverse = {e["new_id"]: e for e in edges if e["kind"] == "SAME"}
            tail = []
            cursor = b["id"]
            while cursor in reverse:
                link = reverse[cursor]
                if link["review"] != "CONFIRMED":
                    return None
                tail.append(link)
                cursor = link["old_id"]
            origin = origins.get(cursor)
            if not origin or origin["review"] != "CONFIRMED":
                return None
            return [origin] + tail[::-1]
        cursor, followed = a["id"], []
        while b is None or cursor != b["id"]:
            options = forward.get(cursor, [])
            if len(options) != 1 or options[0]["review"] != "CONFIRMED":
                return None
            edge = options[0]
            followed.append(edge)
            if not b and edge["kind"] == "DROP":
                return followed
            if edge["kind"] != "SAME":
                return None
            cursor = edge["new_id"]
        return followed

    lmap = {(r["doc"], r["lineage"]): r for r in left}
    rmap = {(r["doc"], r["lineage"]): r for r in right}
    parts, used, unresolved = [], [], False
    for key in sorted(lmap.keys() | rmap.keys()):
        a, b = lmap.get(key), rmap.get(key)
        seq = chain(a, b)
        if seq is None:
            unresolved = True
            continue
        used.extend(seq)
        parts.append(describe(a, b))
    if not (left and right) and unresolved:
        return status()
    # Only expose relationship evidence when BOTH ends are accessible.
    displayed = {r["id"] for r in left + right}
    for e in edges:
        if e not in used and e["old_id"] in displayed and e["new_id"] in displayed:
            used.append(e)
    for code in ("REVIEW", "CONFLICT"):
        for verdict, why in checked:
            if verdict == code:
                # Show literal changes for independently proven 1:1 links even when
                # a manual clause prevents a final decision. Never pair overlapping rows.
                unique = len(lmap) == len(left) and len(rmap) == len(right)
                return status(code, why, left, right, path, used, parts if unique else ())
    if unresolved or len(parts) != 1:
        return status("REVIEW", "연결 미확정·분할·공백 또는 복수 계보입니다. 이력과 원문을 확인하세요.",
                      left, right, path, used, parts)
    part = parts[0]
    reason = {"ADDED": "최초 도입을 승인한 연결을 확인했습니다.",
              "DELETED": "후속 조항 없이 폐지한 승인 이력을 확인했습니다.",
              "UNCHANGED": "번호와 내용이 같습니다. 선택한 양쪽 근거를 확인하세요.",
              "MOVED": "내용은 같고 조 번호가 바뀌었습니다.",
              "EDITED": "번호는 같고 제목·본문 또는 조건이 바뀌었습니다.",
              "MOVED_EDITED": "조 번호와 제목·본문 또는 조건이 함께 바뀌었습니다."}[part["change"]]
    return status(part["change"], reason, left, right, path, used, parts)


def decide(book, actor, request, current=None):
    p = clean_request(request)
    if not p or p["mode"] not in ("LOOKUP", "COMPARE", "SOURCE") or not p["query"]:
        return status("INVALID", "검토 방식과 검색어를 확인하세요.")
    d1, d2, known = p["d1"], p["d2"], p["known"]
    comparison = p["mode"] == "COMPARE"
    if not valid_date(d1) or not valid_date(known) or (comparison and not valid_date(d2)):
        return status("INVALID", "사건일과 자료 기준일을 실제 날짜로 입력하세요.")
    if comparison and d1 >= d2:
        return status("INVALID", "과거 날짜가 이후 날짜보다 앞서야 합니다. 직접 날짜를 바꾸세요.")
    if not comparison and d2:
        return status("INVALID", "두 날짜를 보려면 개정 비교를 선택하세요.")
    if p["mode"] == "SOURCE" and p["field"] not in ("", "text", "id", "number"):
        return status("INVALID", "원문 검색 기준을 확인하세요.")
    if not p["event"] or not p["scope"]:
        return status("REVIEW", "기준 사건과 대상 사업장을 선택하세요.")
    cutoff = min(current or today(), known)
    if (d2 or d1) > cutoff:
        return status("REVIEW", "실제 조회일 또는 자료 기준일보다 늦은 사건입니다. 예정 검토만 가능합니다.")
    if not book:
        return status()
    visible = qualified(book["rows"], actor, cutoff)
    eligible = [r for r in visible.values() if by_scope(r, p["event"], p["scope"])]
    needle = normal(p["query"])
    if p["mode"] == "SOURCE":
        rows = sorted([r for r in eligible if covers(r, d1) and at_source(needle, r, p)], key=ORDER)
        return status("SOURCE", "원문 탐색 결과입니다. 회신 전 적용 검토를 진행하세요.", rows,
                      path={"id": "ID 일치", "number": "번호 일치"}.get(p["field"], "제목·본문")) if rows else status()
    term = book["terms"].get(needle)
    if term and not any(r["topic"] == term["topic"] for r in visible.values()):
        term = None
    path = "승인 용어" if term else "제목·본문"
    relevant = ([r for r in eligible if r["topic"] == term["topic"]] if term else
                [r for r in eligible if token_match(needle, r)])
    def evaluate(day):
        hits = sorted([r for r in relevant if covers(r, day)], key=ORDER)
        return hits, check_set(hits, bool(term), book["manual"])
    left, first = evaluate(d1)
    if not comparison:
        return status(*first, before=left, path=path) if left else status()
    right, last = evaluate(d2)
    answer = compare(book, p, visible, cutoff, left, right, path, (first, last))
    if answer["status"] in ("MOVED", "MOVED_EDITED"):
        old = left[0]
        reused = []
        for edge in usable_edges(book, visible, cutoff, d1, d2):
            if edge["kind"] != "ADD" or edge["review"] != "CONFIRMED":
                continue
            row = visible[edge["new_id"]]
            if (row["doc"] == old["doc"] and row["number"] == old["number"]
                    and row["lineage"] != old["lineage"] and covers(row, d2)
                    and row["scope"] in ("ALL", p["scope"])):
                reused.append({"edge": edge, "row": row})
        if reused:
            answer["reuse"] = sorted(reused, key=lambda item: ORDER(item["row"]))
    return answer


def dependencies(result):
    ids = set(result["before_ids"] + result["after_ids"])
    ids.update(e[k] for e in result["links"] for k in ("old_id", "new_id") if e[k])
    ids.update(item["row"]["id"] for item in result.get("reuse", []))
    return sorted(ids)


def suggestions(book, actor, data):
    p = clean_request(data)
    if not book or not p or not valid_date(p["known"]) or not valid_date(p["d1"]):
        return []
    cutoff = min(today(), p["known"])
    if p["d1"] > cutoff or p["mode"] == "SOURCE":
        return []
    allowed = qualified(book["rows"], actor, cutoff)
    topics = {r["topic"] for r in allowed.values() if by_scope(r, p["event"], p["scope"]) and
              (covers(r, p["d1"]) or (p["mode"] == "COMPARE" and valid_date(p["d2"]) and
                                    p["d1"] < p["d2"] <= cutoff and covers(r, p["d2"])))}
    term = normal(p["query"])
    return sorted([t["term"] for s, t in book["terms"].items() if term in s and t["topic"] in topics])[:10]
