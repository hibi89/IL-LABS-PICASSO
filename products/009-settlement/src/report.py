"""Five-sheet review workbook. Only trusted, row-based internal links are active."""

import json
from collections import defaultdict
from decimal import Decimal

from xlsxwriter import Workbook

from continuity import describe, decorate, DONE, KINDS, TREND
from engine import summary, FIELDS, LIMIT
from store import load_items, source_meta

DECISIONS = dict(HOLD="보류", REVIEW="검토", OPEN="대기", PARTIAL="부분", MATCH="일치")
REASONS = dict(
    DUP_RECEIPT="입고 중복",
    DUP_INVOICE="청구 중복",
    DUP_ORDER="발주 중복",
    MISSING_KEY="연결키 누락",
    AMBIGUOUS="연결 모호",
    NO_RECEIPT="입고 없음",
    NO_INVOICE="청구 없음",
    ORPHAN="발주 없음",
    QTY="수량 차이",
    PRICE="단가 차이",
    VAT_ERROR="세액 오류",
    NET_ERROR="공급가 오류",
    UNIT_UNKNOWN="환산 미등록",
    INVALID_ADJUSTMENT="정정 오류",
    ORDER_INVALID="발주 확인",
    OVER_RECEIPT="초과 입고",
    ROUNDING="반올림",
)


def decimal_cell(value):
    if value is None or value == "":
        return None
    d = Decimal(value)
    # No lossy conversion at Excel's 15 significant-digit boundary.
    if abs(d) <= LIMIT and d == Decimal(format(float(d), ".15g")):
        return float(d)
    return str(value)


def unit_caption(groups):
    if groups is None:
        return "단위 집계 미확인"
    if not groups:
        return "거래 행 없음"
    label = " · ".join(f"{q['all']} {q['uom'] or '단위 미입력'}" for q in groups)
    return label if len(label) <= 26 else f"원단위 {len(groups)}종 · 아래 표"


def report(c, b, path):
    bid = b["id"]
    data = list(load_items(c, bid))
    if not data:
        raise ValueError("대조 대상 없음 · 일반 검토본 출력 불가")
    comp, missing = decorate(c, b, data)
    pending = sum(
        x["stage"] not in ("종결", "일치", "이월", DONE) for x in data + missing
    )
    with Workbook(
        path,
        {
            "constant_memory": True,
            "strings_to_urls": False,
            "strings_to_formulas": False,
        },
    ) as w:
        title = w.add_format(
            {
                "bg_color": "#142947",
                "font_color": "white",
                "bold": True,
                "valign": "vcenter",
            }
        )
        money = w.add_format({"num_format": "#,##0;[Red]-#,##0;0"})
        decimals = w.add_format({"num_format": "#,##0.0###;[Red]-#,##0.0###;0"})
        link = w.add_format({"font_color": "#1955a6", "underline": 1})
        caution = w.add_format(
            {"bg_color": "#fff2d9", "font_color": "#693d09", "num_format": "@"}
        )

        def sheet(name, heads):
            s = w.add_worksheet(name)
            s.freeze_panes(1, 2)
            s.set_column(0, len(heads) - 1, 18)
            s.set_row(0, 26)
            s.write_row(0, 0, heads, title)
            return s

        def add(s, values, mark=()):
            n = s.dim_rowmax + 1
            for j, v in enumerate(values):
                if v is None:
                    ret = s.write_blank(n, j, None, money)
                elif type(v) in (int, float) and abs(v) <= LIMIT:
                    ret = s.write_number(n, j, v, money if int(v) == v else decimals)
                else:
                    ret = s.write_string(
                        n, j, str(v), caution if j in mark or type(v) == int else None
                    )
                if ret:
                    raise ValueError(f"{s.name} {n + 1}행 · 셀 크기 또는 행 한도 초과")

        s = sheet(
            "요약",
            [
                "미결 포함 검토본" if pending else "검토본",
                "지급 지시 아님",
                "초과",
                "부족",
                "순액",
                "절대합",
                "미확정 건수",
                "전체 건수",
            ],
        )
        s.set_column(0, 0, 26)
        s.set_column(1, 1, 30)
        s.set_column(2, 7, 22)
        s.set_column(8, 8, 30)
        s.write_string(0, 8, comp["status"], title)
        if comp["open"]:
            s.set_tab_color("#BF6412")
        # Put blockers alongside the batch identity even with many vendor rows.
        for key in ("id", "cut", "policy", "user", "t", "previous", "signature"):
            add(s, [key, b[key]])
            if key == "id":
                s.write_string(
                    1,
                    8,
                    "원장 확인 미결 " + str(comp["open"]) + "건",
                    caution if comp["open"] else None,
                )
            if key == "cut" and comp.get("legacy"):
                s.write_string(2, 8, "이전 형식 · 원장 변동 미검사", caution)
        add(s, ["미결", pending])
        add(s, ["이월", sum(x["stage"] == "이월" for x in data)])
        groups = defaultdict(list)
        for x in data:
            groups[x["key"][0]].append(x)
        for k, items in [("전체", data), *sorted(groups.items())]:
            t = summary(items)
            add(
                s,
                [
                    k,
                    "KRW",
                    *[
                        t[i]
                        for i in (
                            "positive",
                            "negative",
                            "net",
                            "absolute",
                            "unknown",
                            "total",
                        )
                    ],
                ],
            )
        meta = source_meta(c, b)
        s.set_column(4, 4, 34)
        s.write_row(
            s.dim_rowmax + 1,
            0,
            [
                "원장 ID",
                "파일",
                "전체 행",
                "SHA256",
                "파일 전체 원수량",
                "파일 전체 공급가",
                "파일 전체 세액",
                "열 연결",
            ],
            title,
        )
        for k, m in meta.items():
            add(
                s,
                [
                    k,
                    m["file"],
                    m["count"],
                    m["sha256"],
                    unit_caption(m["quantities"]),
                    m["net"],
                    m["vat"],
                    json.dumps(m["mapping"], ensure_ascii=False),
                ],
            )
        s.write_row(
            s.dim_rowmax + 1,
            0,
            [
                "원장",
                "원단위",
                "파일 전체 수량",
                "기준일 포함 수량",
                "마감 후 제외 수량",
                "전체 행",
                "포함 행",
                "제외 행",
            ],
            title,
        )
        for k, m in meta.items():
            for q in m["quantities"] or ():
                add(
                    s,
                    [
                        KINDS[k],
                        q["uom"] or "단위 미입력",
                        decimal_cell(q["all"]),
                        decimal_cell(q["included"]),
                        decimal_cell(q["excluded"]),
                        q["count"],
                        q["included_count"],
                        q["count"] - q["included_count"],
                    ],
                    {2, 3, 4},
                )
        add(
            s,
            [
                "원천 대조",
                comp["status"],
                "단일 회사 · 누적 전체",
                "직전 기준일",
                comp["previous_cut"],
            ],
        )
        if comp.get("legacy"):
            add(s, ["이전 형식", "원장 변동 검사 미실시"])
        add(
            s,
            [
                "원장",
                "최초일",
                "최종일",
                "포함",
                "마감 후 제외",
                "추가",
                "변경",
                "삭제",
            ],
        )
        for k, m in meta.items():
            ledger = comp["ledger"].get(k, {})
            add(
                s,
                [
                    KINDS[k],
                    m.get("first_date"),
                    m.get("last_date"),
                    m.get("included"),
                    m.get("excluded"),
                    *[ledger.get(col) for col in ("added", "changed", "removed")],
                ],
            )
        add(s, ["발주 비교", *TREND.values()])
        add(s, ["건수", *[comp["counts"].get(key) for key in TREND]])
        add(s, ["원장 확인 미결", comp["open"], "소멸은 금액 합산 제외"])
        add(
            s,
            [
                "확인 상태",
                "발주 / 행",
                "공급사 / 품목",
                "발견 기준 배치",
                "이전 차액",
                "현재 차액",
                "확인 사유",
                "원장 변동",
            ],
        )
        for x in data + missing:
            if not (g := x.get("gate")):
                continue
            vendor, po, line, sku = x["key"]
            changes = [TREND[d["op"]] + " " + describe(d) for d in g["changes"]] or [
                "—"
            ]
            for i, ch in enumerate(changes):
                if i == 0:
                    add(
                        s,
                        [
                            g["status"],
                            po + " / " + line,
                            vendor + " / " + sku,
                            g["origin"],
                            g["old_delta"],
                            x["delta"],
                            " · ".join(g["reasons"]),
                            ch,
                        ],
                    )
                else:
                    add(
                        s,
                        [
                            "추가 내역",
                            po + " / " + line,
                            vendor + " / " + sku,
                            None,
                            None,
                            None,
                            None,
                            ch,
                        ],
                    )
        add(
            s,
            [
                "정밀도",
                "숫자 변환으로 값이 달라지거나 15자리 정수 한도를 넘는 값은 색을 표시하고 원문 텍스트로 보존합니다.",
            ],
        )
        add(
            s,
            [
                "해석",
                "미청구 수량이 음수이면 청구 초과입니다. 미확정 차액은 빈칸이며 합계에서 제외합니다.",
            ],
        )
        a = sheet(
            "판정",
            "판정 사유 차액 공급사 발주 행 품목코드 품명 발주량 순입고 청구량 단가 기준액 청구액 수량분 가격반올림분 잔량 미청구 상태 담당 기한 참조ID 유사증빙 판정설명 사유설명 근거이동 수량해석 발주변동 정밀도".split(),
        )
        a.set_column(1, 1, 28)
        a.set_column(24, 24, 42)
        a.set_column(26, 26, 26)
        fields = list(dict.fromkeys(sum(FIELDS.values(), [])))
        e = sheet(
            "근거",
            [
                "참조ID",
                "파일",
                "행",
                "포함",
                "환산계수",
                "EA",
                *fields,
                "원문수량",
                "원문단가",
                "정밀도",
            ],
        )
        l = sheet(
            "조치",
            "시각 사용자 동작 참조ID 이전 이후 담당 기한 사유 증빙 버전 상세".split(),
        )
        z = sheet("제외오류", "원인 파일 행 row_id 참조ID 원문필드 한글설명".split())
        for x in data:
            explanation = " · ".join(REASONS.get(k, k) for k in x["reasons"])
            qtycols = {"Q", "R", "B", "P", "remaining", "unbilled"}
            detail = [
                decimal_cell(x.get(i)) if i in qtycols else x.get(i)
                for i in "Q R B P E A quantity price remaining unbilled stage owner due id".split()
            ]
            slow = any(isinstance(detail[n], str) for n in (0, 1, 2, 3, 8, 9))
            u = x.get("unbilled")
            direction = (
                ""
                if u is None
                else (
                    "청구 초과"
                    if Decimal(u) < 0
                    else "미청구"
                    if Decimal(u) > 0
                    else "수량 일치"
                )
            )
            start = e.dim_rowmax + 2
            add(
                a,
                [
                    x["decision"],
                    "|".join(x["reasons"]),
                    x["delta"],
                    *x["key"],
                    x["item"],
                    *detail,
                    "비교 필요" if x["similar"] else "",
                    DECISIONS[x["decision"]],
                    explanation,
                    None,
                    direction,
                    TREND.get(x["trend"], "비교 전"),
                    "원문 텍스트 확인" if slow else "",
                ],
                {8, 9, 10, 11, 16, 17},
            )
            # Excel limits a sheet to 65,530 hyperlinks. The reference ID and destination remain visible beyond that.
            if a.dim_rowmax <= 65530:
                if a.write_url(
                    a.dim_rowmax,
                    25,
                    f"internal:'근거'!A{start}",
                    link,
                    f"근거 {start}행 ↗",
                ):
                    raise ValueError("근거 위치 연결 실패")
            else:
                a.write_string(a.dim_rowmax, 25, f"근거!A{start}")
            for r in x["rows"]:
                vals = [
                    decimal_cell(r.get("ea")),
                    *[
                        int(r[f])
                        if f in ("net", "vat") and f in r
                        else decimal_cell(r.get(f))
                        if f in ("qty", "price")
                        else r.get(f)
                        for f in fields
                    ],
                ]
                precise = {0, 1 + fields.index("qty"), 1 + fields.index("price")}
                slow = any(isinstance(vals[n], str) for n in precise)
                add(
                    e,
                    [
                        x["id"],
                        r["file"],
                        r["n"],
                        "포함" if r["included"] else "제외",
                        r.get("factor"),
                        *vals,
                        r.get("qty"),
                        r.get("price"),
                        "원문 텍스트 확인" if slow else "",
                    ],
                    {5 + n for n in precise},
                )
                if x["decision"] == "HOLD" and r["included"]:
                    add(
                        z,
                        [
                            "|".join(x["reasons"]),
                            r["file"],
                            r["n"],
                            r["row_id"],
                            x["id"],
                            None,
                            explanation,
                        ],
                    )
        for r in json.loads(b["excluded"]):
            add(
                z,
                [
                    "마감 후",
                    r["file"],
                    r["n"],
                    r["row_id"],
                    "",
                    json.dumps(r, ensure_ascii=False),
                    "기준일 후 제외",
                ],
            )
        for ev in c.execute("select * from events where bid=? order by seq", (bid,)):
            d = json.loads(ev["details"])
            add(
                l,
                [
                    ev["t"],
                    ev["user"],
                    ev["action"],
                    ev["item"],
                    *[
                        d.get(i)
                        for i in "before after owner due reason proof version".split()
                    ],
                    ev["details"],
                ],
            )
        for sh in (a, e, l, z):
            sh.autofilter(0, 0, max(sh.dim_rowmax, 1), sh.dim_colmax)
