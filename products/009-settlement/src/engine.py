"""Pure MD-1 reconciliation. No database, web or answer-key dependencies."""

import csv, io, hashlib, re, json
from collections import defaultdict, Counter
from datetime import date
from decimal import Decimal as D, ROUND_HALF_UP, localcontext

KEY = ("vendor", "po", "line", "sku")
COMMON = "row_id vendor po line sku date qty uom "
FIELDS = {
    k: (COMMON + s).split()
    for k, s in dict(
        orders="item price tax_code",
        receipts="doc seq ref",
        invoices="doc seq ref price net vat",
    ).items()
}
PLACES = dict(qty=3, price=4, net=0, vat=0)
LIMIT = 999999999999999


def digest(data):
    return hashlib.sha256(data).hexdigest()


def day(s):
    if not re.fullmatch("[0-9]{4}-[0-9]{2}-[0-9]{2}", s):
        raise ValueError("날짜는 YYYY-MM-DD")
    return date.fromisoformat(s).isoformat()


def parse(kind, name, data, mapping=None):
    fields = FIELDS[kind]
    if mapping is not None and (
        not isinstance(mapping, dict)
        or any(
            k not in fields or not isinstance(v, str) or not v
            for k, v in mapping.items()
        )
    ):
        raise ValueError(f"{name} · 1행 · 열 매핑 형식 오류")

    def fail(n, col, msg):
        raise ValueError(f"{name} · {n}행 · {col} 열 · {msg}")

    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as e:
        fail(1 + data[: e.start].count(b"\n"), f"byte {e.start}", "UTF-8 필요")
    rows = []
    seen = set()
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    try:
        head = next(reader, [])
        from columns import validate_mapping

        validate_mapping(kind, name, head, mapping)
        names = [(mapping or {}).get(f, f) for f in fields]
        for f in names:
            if head.count(f) != 1 or names.count(f) != 1:
                fail(1, f, "필수 열 누락 또는 중복")
        idx = [head.index(f) for f in names]
        for n, arr in enumerate(reader, 2):
            if n > 50001:
                fail(n, 1, "원장당 50,000행 한도")
            if len(arr) != len(head):
                fail(n, min(len(arr), len(head)) + 1, "열 수 불일치")
            r = {"source": kind, "n": n, "file": name}
            for f, i in zip(fields, idx):
                s = arr[i].strip()
                if len(s) > 300 or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", s):
                    fail(n, head[i], "문자 길이 또는 제어문자")
                if f == "row_id":
                    if not s or s in seen:
                        fail(n, head[i], "행 ID 누락 또는 중복")
                    seen.add(s)
                if f == "date":
                    try:
                        day(s)
                    except ValueError:
                        fail(n, head[i], "존재하는 날짜 YYYY-MM-DD 필요")
                if f in PLACES:
                    d = PLACES[f]
                    if not re.fullmatch(
                        r"[+-]?[0-9]{1,15}" + (rf"(?:\.[0-9]{{1,{d}}})?" if d else ""),
                        s,
                    ):
                        fail(n, head[i], f"십진수 필요 (소수 {d}자리 이내)")
                r[f] = s
            rows.append(r)
    except csv.Error as e:
        fail(len(rows) + 2, reader.line_num, str(e))
    return rows, dict(zip(fields, names))


def H(x):
    return int(x.to_integral_value(rounding=ROUND_HALF_UP))


def key(r):
    return tuple(r[x] for x in KEY)


def summary(results):
    ds = [x["delta"] for x in results if x["delta"] is not None]
    return dict(
        total=len(results),
        positive=sum(max(0, d) for d in ds),
        negative=sum(min(0, d) for d in ds),
        net=sum(ds),
        absolute=sum(map(abs, ds)),
        unknown=len(results) - len(ds),
    )


def reconcile(files, cut, box=10, maps=None):
    if maps is not None and (
        not isinstance(maps, dict) or any(k not in FIELDS for k in maps)
    ):
        raise ValueError("매핑은 세 원장의 열 이름 객체여야 합니다.")
    with localcontext() as ctx:
        ctx.prec = 56
        return compute(files, day(cut), box, maps or {})


def source_profile(rows, cut):
    """Audit the file as supplied, before policy conversions or matching."""

    def plain(value):
        if not value:
            return "0"
        text = format(value, "f")
        return text.rstrip("0").rstrip(".") if "." in text else text

    # Maximum 50,000 rows per source, each with 15 integral and 3 fractional digits.
    totals = defaultdict(lambda: [D(0), D(0), 0, 0])
    quantities = []
    with localcontext() as ctx:
        ctx.prec = 32
        for row in rows:
            group = totals[row["uom"]]
            side = 0 if row["date"] <= cut else 1
            group[side] += D(row["qty"])
            group[side + 2] += 1
        for unit in sorted(totals, key=lambda u: (u != "EA", u)):
            before, after, n, m = totals[unit]
            quantities.append(
                dict(
                    uom=unit,
                    all=plain(before + after),
                    included=plain(before),
                    excluded=plain(after),
                    count=n + m,
                    included_count=n,
                )
            )
    included = sum(q["included_count"] for q in quantities)
    return dict(
        first_date=min((r["date"] for r in rows), default=None),
        last_date=max((r["date"] for r in rows), default=None),
        included=included,
        excluded=len(rows) - included,
        quantities=quantities,
    )


def compute(files, cut, box, maps):
    meta = {}
    groups = defaultdict(list)
    flags = defaultdict(set)
    warn = set()
    excluded = []
    orders = defaultdict(list)
    docs = defaultdict(list)
    similar = defaultdict(list)
    missing = []
    for kind in FIELDS:
        name, data = files[kind]
        rows, mapping = parse(kind, name, data, maps.get(kind))

        meta[kind] = dict(
            **source_profile(rows, cut),
            file=name,
            sha256=digest(data),
            count=len(rows),
            mapping=mapping,
            preview=rows[:5],
            net=sum(int(r.get("net", 0)) for r in rows),
            vat=sum(int(r.get("vat", 0)) for r in rows),
        )
        if max(abs(meta[kind][k]) for k in ("net", "vat")) > LIMIT:
            fail_last = rows[-1]["n"]
            raise ValueError(
                f"{name} · {fail_last}행 · net/vat 열 · 누계 Excel 정밀도 초과"
            )
        for r in rows:
            k = key(r)
            if not all(k):
                k += (kind, r["row_id"])
            r["included"] = r["date"] <= cut
            if not r["included"]:
                excluded.append(r)
                continue
            groups[k].append(r)
            if len(k) > 4:
                flags[k].add("MISSING_KEY")
                missing.append(k)
            if kind == "orders":
                if all(k[:3]):
                    orders[k[:3]].append(k)
            else:
                if not r["doc"] or not r["seq"]:
                    flags[k].add("MISSING_KEY")
                elif r["vendor"]:
                    docs[kind, r["vendor"], r["doc"], r["seq"]].append(k)
                if kind == "invoices":
                    similar[r["vendor"], r["date"], int(r["net"])].append((r["doc"], k))
    for ks in orders.values():
        if len(ks) > 1:
            for k in ks:
                flags[k].add("DUP_ORDER")
    for (kind, *_), ks in docs.items():
        if len(ks) > 1:
            for k in ks:
                flags[k].add("DUP_RECEIPT" if kind == "receipts" else "DUP_INVOICE")
    for ls in similar.values():
        if len({doc for doc, k in ls}) > 1:
            warn.update(k for doc, k in ls)
    masks = {tuple(i for i in range(4) if k[i]) for k in missing}
    for mask in masks:
        index = defaultdict(list)
        for ks in orders.values():
            for k in ks:
                if len(k) == 4:
                    index[tuple(k[i] for i in mask)].append(k)
        ambiguous = set()
        for m in missing:
            if tuple(i for i in range(4) if m[i]) == mask:
                token = tuple(m[i] for i in mask)
                if token not in ambiguous:
                    ambiguous.add(token)
                    for k in index[token]:
                        flags[k].add("AMBIGUOUS")
    for k in groups:
        if len(k) == 4 and k[:3] in orders and k not in orders[k[:3]]:
            for target in orders[k[:3]]:
                flags[target].add("AMBIGUOUS")
    for r in excluded:
        if key(r) in groups:
            groups[key(r)].append(r)
    results = []
    for k, rows in sorted(groups.items()):
        rs = [[r for r in rows if r["source"] == s and r["included"]] for s in FIELDS]
        os, rec, inv = rs
        f = flags[k]
        o = os[0] if os else {}
        x = dict(
            id=digest(json.dumps(k).encode()),
            key=k[:4],
            item=o.get("item", ""),
            rows=rows,
            delta=None,
            similar=k in warn,
        )
        results.append(x)
        if not os:
            if len(k) == 4:
                f.add("ORPHAN")
        else:
            if len(os) > 1:
                f.add("DUP_ORDER")
            if any(
                D(t["qty"]) <= 0
                or D(t["price"]) <= 0
                or not t["item"]
                or t["tax_code"] not in ("ZERO", "T10")
                for t in os
            ):
                f.add("ORDER_INVALID")
            if any(t["uom"] != "EA" for t in os):
                f.add("UNIT_UNKNOWN")
            if not f.intersection({"AMBIGUOUS", "MISSING_KEY"}):
                if rec and not inv:
                    f.add("NO_INVOICE")
                if inv and not rec:
                    f.add("NO_RECEIPT")
        vat_error = False
        for ledger in [rec, inv]:
            byid = {r["row_id"]: r for r in ledger}
            for r in ledger:
                factor = (
                    1
                    if r["uom"] == "EA"
                    else box
                    if (r["vendor"], r["sku"], r["uom"]) == ("V03", "PACK", "BOX")
                    else None
                )
                if not factor:
                    f.add("UNIT_UNKNOWN")
                r["factor"] = factor
                if factor:
                    r["ea"] = str(D(r["qty"]) * factor)
                    if "price" in r:
                        r["unitPrice"] = str(D(r["price"]) / factor)
            used = Counter()
            for r in ledger:
                q = D(r["qty"])
                ref = r["ref"]
                base = byid.get(ref)
                if q == 0 or (q > 0 and ref):
                    f.add("INVALID_ADJUSTMENT")
                if q < 0:
                    if not base or D(base["qty"]) <= 0 or base["date"] > r["date"]:
                        f.add("INVALID_ADJUSTMENT")
                    elif r["factor"] and base["factor"]:
                        used[ref] -= D(r["ea"])
                        if used[ref] > D(base["ea"]) or (
                            "price" in r
                            and D(r["price"]) * base["factor"]
                            != D(base["price"]) * r["factor"]
                        ):
                            f.add("INVALID_ADJUSTMENT")
                if "net" in r:
                    n = int(r["net"])
                    v = int(r["vat"])
                    p = D(r["price"])
                    if p <= 0 or n * q < 0 or v * q < 0:
                        f.add("INVALID_ADJUSTMENT")
                    if n != H(q * p):
                        f.add("NET_ERROR")
                    if o.get("tax_code") in ("T10", "ZERO") and v != H(
                        D(n) * (D("0.1") if o["tax_code"] == "T10" else 0)
                    ):
                        vat_error = True
        if vat_error:
            f.add("VAT_ERROR")
        if f - {"VAT_ERROR"}:
            state = "HOLD"
        elif not rec and not inv:
            state = "OPEN"
        else:
            Q = D(o["qty"])
            P = D(o["price"])
            R = sum(D(r["ea"]) for r in rec)
            B = sum(D(r["ea"]) for r in inv)
            A = sum(int(r["net"]) for r in inv)
            E = H(R * P)
            at = H(B * P)
            if max(abs(t) for t in (H(Q * P), E, A, at, A - E, at - E, A - at)) > LIMIT:
                raise ValueError(
                    f"{o['file']} · {o['n']}행 · price 열 · Excel 정밀도 초과"
                )
            if B != R:
                f.add("QTY")
            if any(D(r["price"]) != P * r["factor"] for r in inv):
                f.add("PRICE")
            elif A != at:
                f.add("ROUNDING")
            if R > Q:
                f.add("OVER_RECEIPT")
            state = "REVIEW" if f else "PARTIAL" if R < Q else "MATCH"
            x.update(
                ordered=H(Q * P),
                Q=str(Q),
                P=str(P),
                R=str(R),
                B=str(B),
                A=A,
                E=E,
                delta=A - E,
                quantity=at - E,
                price=A - at,
                remaining=str(Q - R),
                unbilled=str(R - B),
            )
        x.update(decision=state, reasons=sorted(f))
    total = summary(results)
    if total["absolute"] > LIMIT:
        raise ValueError("차액 절대합 Excel 정밀도 초과")
    return dict(cut=cut, meta=meta, results=results, excluded=excluded, total=total)
