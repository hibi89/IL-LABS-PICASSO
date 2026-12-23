"""RL-1 CSV boundary. No store, user, current date, fixture or display assumptions."""
import base64
import binascii
import csv
import hashlib
import io
import json
import re
import unicodedata
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
HEADERS = {
    "clauses.csv": "id doc version lineage number title text owner locator published start end state acl topic event scope fact value unit review".split(),
    "links.csv": "old_id new_id kind effective review".split(),
    "terms.csv": ["term", "topic"],
}
BYTES = 16 * 1024 * 1024
LIMIT = 12000
DISPLAY = {"title", "text", "locator", "owner", "number", "term"}
IMMUTABLE = "doc version lineage number title text topic event scope fact value unit".split()
META = {"record", "file"}
NO_SOURCE = "선택한 조건에서 확인 가능한 근거가 없습니다."


def now():
    return datetime.now(KST).isoformat(timespec="seconds")


def today():
    return now()[:10]


def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def sha(value):
    return hashlib.sha256(value if isinstance(value, bytes) else canonical(value)).hexdigest()


def pack(raw):
    return base64.b64encode(raw).decode("ascii")


def unpack(value):
    if not isinstance(value, str):
        raise Fault("FORMAT", "파일 형식을 확인해 주세요.")
    try:
        return base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error):
        raise Fault("FORMAT", "파일을 읽지 못했습니다. 원본을 다시 선택하세요.") from None


def literal(s):
    return unicodedata.normalize("NFC", s.replace("\r\n", "\n").replace("\r", "\n"))


def normal(s):
    return " ".join(literal(s).casefold().split())


def valid_date(s):
    if not isinstance(s, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", s):
        return False
    try:
        date.fromisoformat(s)
        return True
    except ValueError:
        return False


class Fault(Exception):
    """Safe message, no raw contents. All other exceptions fail closed at the HTTP edge."""
    def __init__(self, code="DENY", message=NO_SOURCE, status=403, **details):
        super().__init__(message)
        self.code, self.message, self.status, self.details = code, message, status, details


def fail(row, why, **kw):
    raise Fault("REJECT", why, 422, file=row["file"], record=row["record"], **kw)


def fingerprint(row):
    return sha({k: row[k] for k in IMMUTABLE})


def decode_rows(filename, body):
    meta = {"file": filename, "record": 1}
    if not isinstance(body, bytes) or len(body) > BYTES:
        fail(meta, "파일은 각각 16 MiB 이내여야 합니다.")
    try:
        text = body.decode("utf-8-sig")
    except UnicodeDecodeError as err:
        fail(meta, "UTF-8 파일인지 확인하세요.", byte=err.start)
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    required = HEADERS[filename]
    try:
        head = next(reader, [])
        if len(set(head)) != len(head) or set(head) != set(required):
            # Untrusted column names never enter diagnostics beyond the authorized preparer.
            fail(meta, "필수 열이 누락·중복되었거나 알 수 없는 열이 있습니다.",
                 expected=required, actual=[v[:64] for v in head[:32]])
        for counter in range(2, LIMIT + 3):
            meta = {"file": filename, "record": counter}
            fields = next(reader, None)
            if fields is None:
                break
            if counter > LIMIT + 1:
                fail(meta, f"원장별 한도 {LIMIT:,}개 레코드를 넘었습니다.")
            if len(head) != len(fields):
                fail(meta, "열 수가 다릅니다. 쉼표와 따옴표를 확인하세요.",
                     expected=len(head), actual=len(fields))
            row = dict(meta)
            for col, value in zip(head, fields):
                if len(value) > (32000 if col == "text" else 512 if col in DISPLAY else 128):
                    fail(meta, f"{col} 열 길이를 확인하세요.")
                if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u202a-\u202e\u2066-\u2069]", value):
                    fail(meta, f"{col} 열에 표시할 수 없는 제어 문자가 있습니다.")
                if col not in DISPLAY:
                    value = value.strip()
                    if "\n" in value or "\r" in value or "\t" in value:
                        fail(meta, f"{col} 코드에 줄바꿈이나 탭이 있습니다.")
                if col not in ("old_id", "new_id", "end", "value") and not value.strip():
                    fail(meta, f"{col} 열 값이 비어 있습니다.")
                row[col] = value
            yield row
    except csv.Error:
        fail(meta, "CSV 인용부호 또는 필드 길이가 잘못되었습니다.")


def code_date(row, name):
    if not valid_date(row[name]):
        fail(row, f"{name} 열은 실제 날짜를 YYYY-MM-DD로 입력하세요.")


def validate_clause(r, groups):
    code_date(r, "published")
    code_date(r, "start")
    if r["end"]:
        code_date(r, "end")
        if r["end"] <= r["start"]:
            fail(r, "종료일은 시행일보다 뒤여야 합니다. 종료일은 포함하지 않습니다.")
    if r["state"] not in ("APPROVED", "DRAFT"):
        fail(r, "state 열은 APPROVED 또는 DRAFT여야 합니다.")
    if r["acl"] not in groups:
        fail(r, "등록되지 않은 열람군입니다. 원장·명부를 확인하세요.")
    if r["review"] not in ("OK", "MANUAL") or (not r["value"] and r["review"] != "MANUAL"):
        fail(r, "review를 확인하세요. 정규값이 없으면 MANUAL을 지정하세요.")
    v = r["value"]
    if v and not re.fullmatch(r"(?:0|-?[1-9][0-9]*|[^\W\d][\w./:-]*)", v):
        fail(r, "value는 앞자리 0이 없는 십진 정수 또는 코드로 입력하세요.")


def validate_edges(links, by_id):
    out, inc, pairs = defaultdict(list), defaultdict(list), set()
    for e in links:
        code_date(e, "effective")
        a, b, k = e["old_id"], e["new_id"], e["kind"]
        if k not in ("ADD", "DROP", "SAME", "SPLIT", "MERGE") or e["review"] not in ("CONFIRMED", "PENDING"):
            fail(e, "연결 종류 또는 승인 상태를 확인하세요.")
        if (not a) != (k == "ADD") or (not b) != (k == "DROP"):
            fail(e, "신설은 이전 ID, 폐지는 이후 ID만 비워야 합니다.")
        if (a and a not in by_id) or (b and b not in by_id):
            fail(e, "원장에서 개정 관계의 대상 ID를 찾을 수 없습니다.")
        if a == b or (a, b) in pairs:
            fail(e, "자기 자신을 연결하거나 같은 관계를 두 번 등록할 수 없습니다.")
        pairs.add((a, b))
        # Positive intervals and exact boundary equality strictly increase start
        # along each edge, excluding ALL cycles including split and merge cycles.
        if (a and by_id[a]["end"] != e["effective"]) or (b and by_id[b]["start"] != e["effective"]):
            fail(e, "연결일과 이전 종료일 또는 다음 시행일이 다릅니다. 역방향·순환은 허용하지 않습니다.")
        if k == "SAME" and any(by_id[a][c] != by_id[b][c] for c in ("doc", "lineage")):
            fail(e, "승계는 같은 규정과 계보 안에서만 가능합니다.")
        if a:
            out[a].append(e)
        if b:
            inc[b].append(e)
    for mapping, many in ((out, "SPLIT"), (inc, "MERGE")):
        for edges in mapping.values():
            if len(edges) == 1 and edges[0]["kind"] == many:
                fail(edges[0], "분할·통합은 각 대상 전체를 연결하세요.")
            if len(edges) > 1 and any(e["kind"] != many for e in edges):
                fail(edges[-1], "하나의 경계에 상충하는 연결을 등록할 수 없습니다.")


def parse(files, groups, seen=None):
    if not isinstance(files, dict) or set(files) != set(HEADERS):
        raise Fault("REJECT", "clauses.csv, links.csv, terms.csv 세 파일을 함께 선택하세요.", 422)
    seen = seen or {}
    by_id, addresses, terms = {}, set(), {}
    for r in decode_rows("clauses.csv", files["clauses.csv"]):
        validate_clause(r, groups)
        key = r["id"]
        if key in by_id:
            fail(r, "같은 id가 두 번 있습니다. 다른 원문에 새 id를 부여하세요.")
        if key in seen and seen[key] != fingerprint(r):
            fail(r, "이미 승인된 id의 원문 또는 적용 조건을 바꿀 수 없습니다. 새 id로 개정하세요.")
        address = tuple(literal(r[c]).strip() for c in ("doc", "version", "number", "scope"))
        if address in addresses:
            fail(r, "규정·판본·번호·대상이 중복됩니다. 항·호까지 구분하세요.")
        addresses.add(address)
        by_id[key] = r
    if not by_id:
        fail({"file": "clauses.csv", "record": 2}, "원문이 한 건도 없습니다.")
    links = list(decode_rows("links.csv", files["links.csv"]))
    validate_edges(links, by_id)
    topics = {r["topic"] for r in by_id.values()}
    for t in decode_rows("terms.csv", files["terms.csv"]):
        term = normal(t["term"])
        if term in terms:
            fail(t, "공백·대소문자를 정리했을 때 같은 검색어가 두 번 등록되어 있습니다.")
        if t["topic"] not in topics:
            fail(t, "용어에 대응하는 업무가 원장에 없습니다.")
        terms[term] = t
    return {"rows": by_id, "edges": links, "terms": terms,
            "hashes": {key: sha(v) for key, v in files.items()}}


def notices(book, input_notes, manual):
    """Publication attestation is approved together with every byte of the new edition."""
    if not isinstance(input_notes, dict) or not isinstance(manual, list) or not all(isinstance(v, str) for v in manual):
        raise Fault("REJECT", "공지 근거와 검토 대상 형식을 확인하세요.", 422)
    topics = {r["topic"] for r in book["rows"].values()}
    if set(manual) - topics:
        raise Fault("REJECT", "검토 전용 업무 코드를 확인하세요.", 422)
    book["manual"] = sorted(set(manual))
    allowed = set()
    for e in book["edges"]:
        effective = max(book["rows"][i]["published"] for i in (e["old_id"], e["new_id"]) if i)
        e["published"] = effective
        if e["kind"] in ("ADD", "DROP"):
            key = str(e["record"])
            allowed.add(key)
            note = input_notes.get(key)
            if not isinstance(note, dict) or not valid_date(note.get("published")):
                fail(e, "신설·폐지 공지일과 원문 위치, 사유를 입력하세요.")
            e["notice"] = {"published": note["published"]}
            for field in ("locator", "reason"):
                v = note.get(field)
                if not isinstance(v, str) or not v.strip() or len(v) > 512:
                    fail(e, "신설·폐지 공지 원문 위치와 사유를 입력하세요.")
                e["notice"][field] = v.strip()
            e["published"] = max(effective, note["published"])
    if set(input_notes) - allowed:
        raise Fault("REJECT", "다른 파일의 공지 기록이 섞였습니다.", 422)
    return book


def semantic(r):
    return {k: v for k, v in r.items() if k not in META}


def difference(old, new, with_notes=True):
    old = old or {"rows": {}, "edges": [], "terms": {}}
    prior, after = old["rows"], new["rows"]
    fields = []
    for key in sorted(set(prior) | set(after)):
        a, b = prior.get(key), after.get(key)
        if a and b and semantic(a) == semantic(b):
            continue
        risk = []
        if not b:
            risk.append("조항 소실")
        if a and b:
            if a["acl"] != b["acl"]:
                risk.append("열람군 변경")
            if a["state"] != b["state"] or a["review"] != b["review"]:
                risk.append("승인·검토 변경")
            if b["start"] > a["start"] or (b["end"] and (not a["end"] or b["end"] < a["end"])):
                risk.append("기간 단축")
            if a["published"] != b["published"] or b["start"] < a["start"]:
                risk.append("소급·공지 변경")
        fields.append({"kind": "수정" if a and b else "추가" if b else "소실",
                       "before": a, "after": b, "risk": risk})
    def map_links(data):
        return {(l["old_id"], l["new_id"]): l for l in data["edges"]}

    for kind, left, right in (("연결", map_links(old), map_links(new)), ("용어", old["terms"], new["terms"])):
        for key in sorted(set(left) | set(right)):
            a, b = left.get(key), right.get(key)
            if a and b:
                aa, bb = semantic(a), semantic(b)
                if with_notes and "notice" in aa and "notice" in bb:
                    # A locator to this link's logical record follows a reorder.
                    for entry, original in ((aa, a), (bb, b)):
                        if entry["notice"]["locator"] == f'links.csv #{original["record"]}':
                            entry["notice"] = dict(entry["notice"], locator="links.csv #self")
                if not with_notes:
                    for f in ("notice", "published"):
                        aa.pop(f, None)
                        bb.pop(f, None)
                if aa == bb:
                    continue
            effect = "수정" if a and b else "소실" if a else "추가"
            fields.append({"kind": kind + " " + effect, "before": a, "after": b,
                           "risk": [kind + " " + effect] if a else []})
    if with_notes and old.get("manual", []) != new.get("manual", []):
        fields.append({"kind": "검토 정책", "before": {"manual": old.get("manual", [])},
                       "after": {"manual": new.get("manual", [])}, "risk": ["검토 정책 변경"]})
    return fields


def warnings(book):
    """Non-fatal items. Never infer a rule from one of these hints."""
    notices_out, series, subjects = [], defaultdict(list), defaultdict(list)
    def warn(label, *rows):
        notices_out.append({"reason": label, "ids": [r["id"] for r in rows]})
    for row in book["rows"].values():
        if row["state"] == "DRAFT":
            warn("초안 제외", row)
            continue
        if row["review"] == "MANUAL":
            warn("수동 검토", row)
        series[(row["doc"], row["lineage"])].append(row)
        subjects[(row["topic"], row["event"])].append(row)
    for group in series.values():
        ordered = sorted(group, key=lambda r: r["start"])
        longest = ordered[0]
        for row in ordered[1:]:
            end = longest["end"]
            if not end or end > row["start"]:
                warn("계보 중복", longest, row)
            elif end < row["start"]:
                warn("공백", longest, row)
            if end and (not row["end"] or row["end"] > end):
                longest = row
    for rows in subjects.values():
        active = []
        for r in sorted(rows, key=lambda t: t["start"]):
            active = [s for s in active if not s["end"] or s["end"] > r["start"]]
            for s in active:
                if s["scope"] != r["scope"] and "ALL" not in (s["scope"], r["scope"]):
                    continue
                if (s["fact"], s["unit"]) != (r["fact"], r["unit"]):
                    warn("항목·단위 확인", s, r)
                    break
                if s["value"] != r["value"]:
                    warn("상충 후보", s, r)
                    break
            active.append(r)
        if len({s["acl"] for s in rows}) > 1:
            warn("열람 범위별 회신 정책 확인", rows[0])
    for e in book["edges"]:
        if e["review"] == "PENDING" or e["kind"] in ("SPLIT", "MERGE"):
            warn("연결 검토", *(book["rows"][k] for k in (e["old_id"], e["new_id"]) if k))
    return notices_out
