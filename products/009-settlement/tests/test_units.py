"""Regression for MD009-09. The independent oracle reads the raw public CSVs."""

import csv
import io
import json
import tempfile
import unittest
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

from openpyxl import load_workbook
from test_acceptance import rewrite
from test_app import call, create, put, setup, upload
from test_rules import files, cut
from store import db


def changed():
    def revise(rows):
        for r in rows:
            if r[0] in {"R1001", "R1014"}:
                r[6] = {"R1001": "59", "R1014": "4"}[r[0]]
        return rows

    return rewrite(files(), "receipts", revise)


def expected(fs, day):
    out = {}
    for k, (_, raw) in fs.items():
        groups = defaultdict(lambda: [Decimal(0), Decimal(0), Decimal(0)])
        for r in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
            v = Decimal(r["qty"])
            g = groups[r["uom"]]
            g[0] += v
            g[1 if r["date"] <= day else 2] += v
        out[k] = dict(groups)
    return out


def from_meta(meta):
    return {
        k: {
            r["uom"]: [Decimal(r[s]) for s in ("all", "included", "excluded")]
            for r in m["quantities"]
        }
        for k, m in meta.items()
    }


def workbook_units(wb):
    rows = list(wb["요약"].values)
    first = next(
        i
        for i, r in enumerate(rows)
        if r[:5]
        == ("원장", "원단위", "파일 전체 수량", "기준일 포함 수량", "마감 후 제외 수량")
    )
    out = {k: {} for k in ("orders", "receipts", "invoices")}
    for r in rows[first + 1 :]:
        k = {"발주": "orders", "입고": "receipts", "청구": "invoices"}.get(r[0])
        if not k:
            break
        assert r[1] not in out[k]
        out[k][r[1]] = [Decimal(str(n)) for n in r[2:5]]
    return out


class SourceUnits(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.path = Path(t.name) / "source.sqlite"
        self.pw = setup(self.path)
        self.app = create(self.path)
        self.b = self.app.test_client()
        self.f = self.app.test_client()
        for cl, name in [(self.b, "buy"), (self.f, "fin")]:
            self.assertEqual(
                call(cl, "login", name=name, password=self.pw).status_code, 200
            )

    def output(self, bid):
        v = call(self.f, "view", bid=bid).json
        response = call(self.f, "export", bid=bid, version=v["version"])
        self.assertEqual(response.status_code, 200, response.get_json(silent=True))
        return v, load_workbook(io.BytesIO(response.data))

    def check_sources(self, fs, day=cut):
        p = upload(self.b, fs, day).json
        oracle = expected(fs, day)
        for m in p["meta"].values():
            self.assertIsNone(
                m.get("qty"), "Scalar source quantity must not combine units"
            )
        self.assertEqual(from_meta(p["meta"]), oracle)
        bid = put(self.b, fs, day).json["id"]
        v, book = self.output(bid)
        self.assertEqual(from_meta(v["meta"]), oracle)
        self.assertEqual(workbook_units(book), oracle)
        self.assertEqual(len(book.sheetnames), 5)
        return v, book

    def test_mixed_basic_and_offsetting_changes(self):
        for fs, net, ea, box in [
            (files(), 110801, 577, 7),
            (changed(), 133551, 576, 8),
        ]:
            with self.subTest(net=net):
                v, book = self.check_sources(fs)
                self.assertEqual(v["total"]["net"], net)
                self.assertEqual(
                    workbook_units(book)["receipts"],
                    {"EA": [ea, ea - 4, 4], "BOX": [box, box, 0]},
                )
                self.assertEqual(workbook_units(book)["orders"], {"EA": [706, 706, 0]})
                self.assertEqual(
                    workbook_units(book)["invoices"], {"EA": [655, 655, 0]}
                )
                row = next(r for r in book["요약"].values if r[0] == "receipts")
                self.assertIn(f"{ea} EA", row[4])
                self.assertIn(f"{box} BOX", row[4])
                self.assertNotIn("584", row[4])
                self.assertEqual(book["판정"].max_row, 26)
                held = next(r for r in v["rows"] if r["key"][1] == "PO-2017")
                self.assertIn("UNIT_UNKNOWN", held["reasons"])
                self.assertEqual(held["decision"], "HOLD")
                self.assertIsNone(held["delta"])
                self.assertEqual(
                    sum(r[2] or 0 for r in list(book["판정"].values)[1:]), net
                )

    def test_cutoff_returns_unknown_and_literal_units(self):
        v, w = self.check_sources(files(), "2026-12-21")
        self.assertEqual(v["total"]["net"], 105601)
        self.assertEqual(workbook_units(w)["receipts"]["EA"], [577, 577, 0])

        def vary(rows):
            for r in rows:
                if r[0] == "R1003":
                    r[6], r[7] = "-5.125", "=XX"
                if r[0] == "R1017":
                    r[6], r[7] = "4.007", "PACK"
            return rows

        v, w = self.check_sources(rewrite(files(), "receipts", vary))
        self.assertEqual(
            workbook_units(w)["receipts"]["=XX"],
            [Decimal("-5.125"), Decimal("-5.125"), 0],
        )
        self.assertEqual(
            workbook_units(w)["receipts"]["PACK"],
            [Decimal("4.007"), 0, Decimal("4.007")],
        )
        self.assertFalse(any(c.data_type == "f" for row in w["요약"] for c in row))
        p = upload(self.b, files(), "2026-11-01").json
        self.assertTrue(p["empty"])
        self.assertEqual(from_meta(p["meta"]), expected(files(), "2026-11-01"))

    def test_all_ledgers_and_non_canonical_units(self):
        # Use the column keys rather than assuming only receipts can mix units.
        fs = files()
        for kind in fs:

            def alter(rows):
                rows[0][7] = "ea"
                rows[1][7] = "팔레트"
                rows[-1][5] = "2026-12-30"
                rows[-1][7] = "팔레트"
                return rows

            fs = rewrite(fs, kind, alter)
        v, _ = self.check_sources(fs)
        for m in v["meta"].values():
            by_unit = {row["uom"]: row for row in m["quantities"]}
            self.assertIn("EA", by_unit)
            self.assertIn("ea", by_unit)
            self.assertEqual(by_unit["팔레트"]["count"], 2)
            self.assertEqual(by_unit["팔레트"]["included_count"], 1)
            self.assertEqual(sum(q["count"] for q in by_unit.values()), m["count"])
            self.assertEqual(
                sum(q["included_count"] for q in by_unit.values()), m["included"]
            )

    def test_fractional_zero_and_high_precision_after_close(self):
        def edge(rows):
            for r, qty, unit in zip(
                rows,
                [
                    "999999999999999.999",
                    "999999999999999.998",
                    "-0.125",
                    "0.125",
                    "-0.000",
                ],
                ["BIG", "BIG", "DELTA", "DELTA", "ZERO"],
            ):
                r[5], r[6], r[7] = "2026-12-24", qty, unit
            return rows

        v, book = self.check_sources(rewrite(files(), "receipts", edge))
        by_unit = {row["uom"]: row for row in v["meta"]["receipts"]["quantities"]}
        self.assertEqual(by_unit["BIG"]["excluded"], "1999999999999999.997")
        self.assertEqual(by_unit["DELTA"]["all"], "0")
        self.assertEqual(by_unit["ZERO"]["all"], "0")
        r = next(row for row in book["요약"].values if row[1] == "BIG")
        self.assertEqual(
            (r[2], r[3], r[4]), ("1999999999999999.997", 0, "1999999999999999.997")
        )

    def test_legacy_restoration_does_not_rewrite_original_metadata(self):
        bid = put(self.b, files()).json["id"]
        with db(self.path, True) as c:
            raw = json.loads(
                c.execute("select meta from batches where id=?", (bid,)).fetchone()[0]
            )
            for k, m in raw.items():
                m.pop("quantities")
                m["qty"] = "584" if k == "receipts" else "0"
            original = json.dumps(raw)
            c.execute("update batches set meta=? where id=?", (original, bid))
        v, book = self.output(bid)
        self.assertEqual(workbook_units(book), expected(files(), cut))
        self.assertEqual(from_meta(v["meta"]), expected(files(), cut))
        self.assertNotIn("qty", v["meta"]["receipts"])
        with db(self.path, True) as c:
            self.assertEqual(
                c.execute("select meta from batches where id=?", (bid,)).fetchone()[0],
                original,
            )
            c.execute(
                "update originals set data=? where kind='receipts'", (b"mismatch",)
            )
        self.f = create(self.path).test_client()
        call(self.f, "login", name="fin", password=self.pw)
        v, book = self.output(bid)
        self.assertIsNone(v["meta"]["receipts"]["quantities"])
        self.assertEqual(
            next(r for r in book["요약"].values if r[0] == "receipts")[4],
            "단위 집계 미확인",
        )
