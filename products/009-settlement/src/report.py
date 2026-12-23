import json
from collections import defaultdict
from xlsxwriter import Workbook
from engine import summary, FIELDS
from store import load_items


def report(c, b, path):
    bid = b["id"]
    data = list(load_items(c, bid))
    pending = sum(x["stage"] not in ("종결", "일치", "이월") for x in data)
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

        def sheet(name, heads):
            s = w.add_worksheet(name)
            s.freeze_panes(1, 2)
            s.set_column(0, len(heads) - 1, 19)
            s.set_row(0, 26)
            s.write_row(0, 0, heads, title)
            return s

        def add(s, values):
            n = s.dim_rowmax + 1
            for j, v in enumerate(values):
                if v is None:
                    s.write_blank(n, j, None, money)
                elif type(v) == int:
                    s.write_number(n, j, v, money)
                else:
                    s.write_string(n, j, str(v))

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
        for key in ("id", "cut", "policy", "user", "t", "previous", "signature"):
            add(s, [key, b[key]])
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
        for k, m in json.loads(b["meta"]).items():
            add(
                s,
                [
                    k,
                    m["file"],
                    m["count"],
                    m["sha256"],
                    m["qty"],
                    m["net"],
                    m["vat"],
                    json.dumps(m["mapping"], ensure_ascii=False),
                ],
            )
        a = sheet(
            "판정",
            "판정 사유 차액 공급사 발주 행 품목코드 품명 발주량 순입고 청구량 단가 기준액 청구액 수량분 가격반올림분 잔량 미청구 상태 담당 기한 참조ID 유사증빙".split(),
        )
        fields = list(dict.fromkeys(sum(FIELDS.values(), [])))
        e = sheet("근거", ["참조ID", "파일", "행", "포함", "환산계수", "EA", *fields])
        l = sheet(
            "조치",
            "시각 사용자 동작 참조ID 이전 이후 담당 기한 사유 증빙 버전 상세".split(),
        )
        z = sheet("제외오류", "원인 파일 행 row_id 참조ID 원문필드".split())
        for x in data:
            add(
                a,
                [
                    x["decision"],
                    "|".join(x["reasons"]),
                    x["delta"],
                    *x["key"],
                    x["item"],
                    *[
                        x.get(i)
                        for i in "Q R B P E A quantity price remaining unbilled stage owner due id".split()
                    ],
                    "비교 필요" if x["similar"] else "",
                ],
            )
            for r in x["rows"]:
                add(
                    e,
                    [
                        x["id"],
                        r["file"],
                        r["n"],
                        "포함" if r["included"] else "제외",
                        r.get("factor"),
                        r.get("ea"),
                        *[
                            int(r[f]) if f in ("net", "vat") and f in r else r.get(f)
                            for f in fields
                        ],
                    ],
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
