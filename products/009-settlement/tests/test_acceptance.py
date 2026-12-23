"""Public ledger regressions. Each scenario starts with a new local database."""

import csv
import io
import json
import tempfile
import unittest
from pathlib import Path

from openpyxl import load_workbook

from test_app import call, create, put, setup, upload
from test_rules import files, edit


def rewrite(fs, kind, change):
    out = dict(fs)
    name, data = fs[kind]
    head, *rows = csv.reader(io.StringIO(data.decode("utf-8-sig")))
    buf = io.StringIO(newline="")
    csv.writer(buf).writerows([head, *change(rows)])
    out[kind] = name, buf.getvalue().encode()
    return out


def without_return():
    return rewrite(files(), "receipts", lambda rows: [r for r in rows if r[8] != "RT1"])


def purchase(view, po="PO-1042"):
    return next(x for x in view["rows"] if x["key"][1] == po)


class Acceptance(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "desk.sqlite"
        self.pw = setup(self.path)
        self.app = create(self.path)
        self.buy = self.login("buy")
        self.fin = self.login("fin")

    def login(self, who):
        client = self.app.test_client()
        self.assertEqual(
            call(client, "login", name=who, password=self.pw).status_code, 200
        )
        return client

    def view(self, bid):
        return call(self.buy, "view", bid=bid).get_json()

    def book(self, bid):
        res = call(self.fin, "export", bid=bid, version=self.view(bid)["version"])
        self.assertEqual(res.status_code, 200)
        return load_workbook(io.BytesIO(res.data))

    def test_01_all_after_cutoff(self):
        fs = files()
        early = "2026-11-01"
        preview = upload(self.buy, fs, early).get_json()
        self.assertEqual(preview["total"]["total"], 0)
        response = put(self.buy, fs, early)
        print("MD009-01 import status", response.status_code)
        if response.status_code == 200:
            print(
                "MD009-01 exported A1",
                self.book(response.json["id"])["요약"]["A1"].value,
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(call(self.buy, "state").json["latest"], 0)
        for m in preview["meta"].values():
            self.assertGreater(m["first_date"], early)
            self.assertGreaterEqual(m["last_date"], m["first_date"])
            self.assertEqual((m["included"], m["excluded"]), (0, m["count"]))

    def test_01_headers_and_partial(self):
        empty = {
            k: (name, b.splitlines()[0] + b"\n") for k, (name, b) in files().items()
        }
        self.assertEqual(upload(self.buy, empty).status_code, 400)
        self.assertEqual(put(self.buy, files()).status_code, 200)
        v = self.view(1)
        self.assertEqual(v["total"]["net"], 110801)
        self.assertGreater(len(v["excluded"]), 0)
        for m in v["meta"].values():
            self.assertEqual(m["included"] + m["excluded"], m["count"])
        self.assertIn("원천 대조 미확인", str(list(self.book(1)["요약"].values)))

    def test_02_return_cannot_silently_vanish(self):
        self.assertEqual(put(self.buy, files()).status_code, 200)
        self.assertEqual(put(self.buy, without_return()).status_code, 200)
        v = self.view(2)
        x = purchase(v)
        print(
            "MD009-02 after removal",
            x["stage"],
            x["decision"],
            x["delta"],
            v["total"]["net"],
        )
        self.assertEqual(
            (x["decision"], x["delta"], v["total"]["net"]), ("MATCH", 0, -9199)
        )
        self.assertEqual(x["stage"], "원장 확인")
        self.assertIn("RT1", json.dumps(x["gate"], ensure_ascii=False))
        self.assertIn("RT1", str(list(self.book(2)["요약"].values)))
        self.assertEqual(v["comparison"]["ledger"]["receipts"]["removed"], 1)
        self.assertEqual(v["comparison"]["open"], 1)
        self.assertEqual(v["comparison"]["counts"]["changed"], 1)

    def test_02_reorder_and_business_fields(self):
        put(self.buy, files())
        f = files()
        for kind in f:
            f = rewrite(f, kind, lambda rows: rows[::-1])
        put(self.buy, f)
        v = self.view(2)
        self.assertEqual(
            v["comparison"]["counts"], dict(same=25, added=0, changed=0, removed=0)
        )
        self.assertEqual(v["comparison"]["open"], 0)
        self.assertFalse(
            any(any(c.values()) for c in v["comparison"]["ledger"].values())
        )
        put(self.buy, edit("invoices", "I1001", qty="95", net="2280000", vat="228000"))
        v = self.view(3)
        self.assertEqual(
            v["comparison"]["ledger"]["invoices"], dict(added=0, removed=0, changed=1)
        )
        self.assertEqual(purchase(v)["trend"], "changed")
        # Same key retained but a previously missing payment/receipt is now a match.
        f = edit("invoices", "I1006", price="3500", net="70000", vat="7000")
        put(self.buy, f)
        x = next(r for r in self.view(4)["rows"] if r["key"][1:3] == ["PO-2013", "001"])
        self.assertEqual(x["decision"], "MATCH")
        self.assertIn("미결 → 일치", x["gate"]["reasons"])
        self.assertEqual(x["stage"], "원장 확인")

    def test_02_lost_order_survives_next_batch(self):
        put(self.buy, files())
        fs = files()
        for k in fs:
            fs = rewrite(fs, k, lambda rows: [r for r in rows if r[2] != "PO-1042"])
        put(self.buy, fs)
        v = self.view(2)
        self.assertEqual(v["comparison"]["counts"]["removed"], 1)
        self.assertEqual(v["comparison"]["ledger"]["receipts"]["removed"], 3)
        self.assertEqual(v["total"]["total"], 24)
        self.assertEqual(len(v["missing"]), 1)
        self.assertEqual(v["missing"][0]["key"][1], "PO-1042")
        self.assertEqual(v["missing"][0]["gate"]["old_delta"], 120000)
        self.assertIn("PO-1042", str(list(self.book(2)["요약"].values)))
        # New extraction of the same scope and cutoff, with reversed row order.
        again = rewrite(fs, "orders", lambda rr: rr[::-1])
        self.assertEqual(put(self.buy, again).json["id"], 3)
        self.assertEqual(self.view(3)["comparison"]["open"], 1)
        self.assertEqual(self.view(3)["missing"][0]["gate"]["origin"], 1)
        self.assertEqual(self.view(3)["missing"][0]["stage"], "원장 확인")
        # Reintroducing original content must not silently switch to an older approved copy.
        restored = put(self.buy, files())
        self.assertEqual(restored.json["id"], 4)
        self.assertEqual(self.view(4)["comparison"]["counts"]["added"], 1)
        self.assertEqual(self.view(4)["comparison"]["open"], 1)
        self.assertTrue(put(self.buy, files()).json["duplicate"])
        # Advancing the date adds GR-717 and resolves another previously open discrepancy.
        self.assertEqual(put(self.buy, files(), "2026-12-21").json["id"], 5)
        v = self.view(5)
        self.assertEqual(v["comparison"]["open"], 2)
        self.assertEqual(
            {x["key"][1] for x in v["rows"] if x.get("gate")}, {"PO-1042", "PO-2018"}
        )
        self.assertEqual(v["comparison"]["ledger"]["receipts"]["added"], 1)
        self.assertEqual(v["total"]["net"], 105601)

    def test_02_requires_separate_proof_and_confirmation(self):
        from store import db, account

        put(self.buy, files())
        put(self.buy, without_return())
        x = purchase(self.view(2))

        def decide(client, act, rev, proof="확인서"):
            return call(
                client,
                "control",
                bid=2,
                id=x["id"],
                revision=rev,
                action=act,
                proof=proof,
                reason="반품 취소 확인",
            ).status_code

        self.assertEqual(decide(self.fin, "확인", 0), 403)
        self.assertEqual(decide(self.buy, "요청", 0, ""), 400)
        self.assertEqual(decide(self.buy, "요청", 0), 200)
        self.assertEqual(decide(self.fin, "확인", 0), 409)
        self.assertEqual(decide(self.buy, "확인", 1), 403)
        self.assertEqual(decide(self.login("stock"), "확인", 1), 403)
        self.assertEqual(decide(self.fin, "확인", 1, ""), 400)
        self.assertEqual(decide(self.fin, "반려", 1), 200)
        self.assertEqual(decide(self.buy, "요청", 2), 200)
        self.assertEqual(
            call(
                self.buy,
                "review",
                bid=2,
                id=x["id"],
                revision=0,
                reason="확인",
                action="종결",
            ).status_code,
            400,
        )
        with db(self.path, True) as c:
            account(c, "buy", "finance", self.pw, "admin")
        self.assertEqual(decide(self.login("buy"), "확인", 3), 403)
        with db(self.path, True) as c:
            account(c, "buy", "buyer", self.pw, "admin")
        self.buy = self.login("buy")
        self.assertEqual(decide(self.fin, "확인", 3), 200)
        v = self.view(2)
        self.assertEqual((v["comparison"]["open"], purchase(v)["stage"]), (0, "일치"))
        self.assertEqual(
            len(call(self.fin, "events", bid=2, id=x["id"]).json["events"]), 4
        )
        self.assertEqual(self.view(1)["total"]["net"], 110801)

    def test_04_korean_mapping(self):
        f = files()
        f["orders"] = (
            "발주.csv",
            f["orders"][1].replace(b",po,", ",발주번호,".encode(), 1),
        )
        info = upload(self.buy, f, op="columns").json
        self.assertEqual(info["schemas"]["orders"]["suggested"]["po"], "발주번호")
        self.assertIn("PO-1042", info["schemas"]["orders"]["example"])
        mapping = json.dumps({"orders": {"po": "발주번호"}})
        p = upload(self.buy, f, mapping=mapping, profile="월말 양식").json
        self.assertEqual(p["total"]["net"], 110801)
        self.assertEqual(
            upload(
                self.buy,
                f,
                op="import",
                confirmed="yes",
                previous="0",
                mapping=mapping,
                signature=p["signature"],
                profile="월말 양식",
            ).status_code,
            200,
        )
        saved = upload(self.buy, f, op="columns").json
        self.assertEqual(saved["profiles"][0]["mapping"]["orders"]["po"], "발주번호")
        self.assertEqual(saved["previous"], saved["profiles"][0]["mapping"])
        self.assertEqual(upload(self.buy, files()).json["changed"], ["orders"])
        self.assertEqual(
            upload(self.buy, files(), profile="월말 양식").status_code, 400
        )
        for wrong in (
            {"po": "line"},
            {"po": "vendor", "vendor": "발주번호"},
            {"po": "발주번호", "line": "발주번호"},
        ):
            self.assertEqual(
                upload(self.buy, f, mapping=json.dumps({"orders": wrong})).status_code,
                400,
            )
        self.assertEqual(upload(self.fin, f, op="columns").status_code, 403)
        f["orders"] = (
            "중복.csv",
            f["orders"][1].replace(b",line,", ",발주번호,".encode(), 1),
        )
        self.assertEqual(upload(self.buy, f, op="columns").status_code, 400)

    def test_06_number_and_text_boundaries(self):
        from report import decimal_cell

        self.assertEqual(decimal_cell("999999999999999.1234"), "999999999999999.1234")
        self.assertIsInstance(decimal_cell("123.4567"), float)
        f = edit("orders", "O1001", qty="0.001", price="999999999999999.1234")
        # Exercise numeric precision in a held, unposted row, with a formula-like item.
        f = rewrite(
            f,
            "orders",
            lambda rr: [
                r if r[0] != "O1001" else r[:8] + ["=SUM(1,2)", r[9], "invalid"]
                for r in rr
            ],
        )
        put(self.buy, f)
        wb = self.book(1)
        rows = list(wb["근거"].values)[1:]
        r = next(row for row in rows if row[6] == "O1001")
        self.assertEqual((r[12], r[15]), (0.001, "999999999999999.1234"))
        self.assertIn("텍스트", r[-1])
        self.assertEqual(r[9], "001")
        self.assertEqual(r[14], "=SUM(1,2)")
        self.assertTrue(
            all(wb[s].auto_filter.ref for s in ("판정", "근거", "조치", "제외오류"))
        )
        xrows = list(wb["판정"].values)[1:]
        self.assertTrue(any(r[2] == 0 for r in xrows))
        self.assertTrue(any(r[2] is None for r in xrows))
        self.assertTrue(any(r[2] is not None and r[2] < 0 for r in xrows))
        self.assertTrue(
            any(r[0] == "REVIEW" and r[23] == "검토" and r[24] for r in xrows)
        )
        self.assertTrue(
            all(
                isinstance(r[i], (int, float))
                for r in xrows
                if r[2] is not None
                for i in (8, 9, 10, 11)
            )
        )
        self.assertEqual(sum(r[2] or 0 for r in xrows), self.view(1)["total"]["net"])

    def test_07_clean_restore(self):
        from store import backup, authenticated_restore, db, inspect_db
        import shutil

        put(self.buy, files())
        put(self.buy, without_return())
        x = purchase(self.view(2))
        self.assertEqual(
            call(
                self.buy,
                "control",
                bid=2,
                id=x["id"],
                revision=0,
                action="요청",
                reason="사유",
                proof="취소전표",
            ).status_code,
            200,
        )
        src, sha, hashes = backup(self.path)
        with tempfile.TemporaryDirectory() as clean:
            target = Path(clean) / "desk.sqlite"
            copied = Path(clean) / src.name
            shutil.copyfile(src, copied)
            with self.assertRaises(PermissionError):
                authenticated_restore(target, copied, sha, "wrong")
            with self.assertRaises(ValueError):
                authenticated_restore(target, copied, "wrong", self.pw)
            self.assertFalse(target.exists())
            self.assertIsNone(authenticated_restore(target, copied, sha, self.pw))
            after = inspect_db(target)
            self.assertEqual(hashes["events"][0] + 1, after["events"][0])
            for table in set(hashes) - {"events"}:
                self.assertEqual(hashes[table], after[table])
            with db(target) as t, db(self.path) as old:
                before = [
                    tuple(r) for r in old.execute("select * from events order by seq")
                ]
                events = [
                    tuple(r) for r in t.execute("select * from events order by seq")
                ]
                self.assertEqual(before, events[:-1])
                self.assertEqual(events[-1][3], "오프라인 복원")
            recovered = create(target)
            for name, role in [
                ("fin", "finance"),
                ("stock", "warehouse"),
                ("buy", "buyer"),
            ]:
                client = recovered.test_client()
                self.assertEqual(
                    call(client, "login", name=name, password=self.pw).json["role"],
                    role,
                )
                result = call(client, "view", bid=2)
                if name == "stock":
                    self.assertEqual(result.status_code, 403)
                else:
                    self.assertEqual(result.json["total"], self.view(2)["total"])
                    self.assertEqual(purchase(result.json)["stage"], "확인 요청")
            print(
                "MD009-07 DB restore",
                {k: v[0] for k, v in hashes.items()},
                "before and after +1 restore event",
            )

    def test_02_nonempty_vanishing_order_and_export_controls(self):
        # The order header disappears but the receipts and invoice still exist.
        put(self.buy, files())
        fs = rewrite(
            files(), "orders", lambda rows: [r for r in rows if r[2] != "PO-1042"]
        )
        put(self.buy, fs)
        v = self.view(2)
        x = purchase(v)
        self.assertEqual(
            (x["stage"], x["decision"], x["delta"]), ("원장 확인", "HOLD", None)
        )
        self.assertEqual(v["comparison"]["ledger"]["orders"]["removed"], 1)
        self.assertEqual(self.book(2)["요약"]["I2"].value, "원장 확인 미결 1건")
        self.assertEqual(
            call(
                self.buy,
                "control",
                bid=2,
                id=x["id"],
                revision=0,
                action="요청",
                reason="구매 검증",
                proof="DOC",
            ).status_code,
            200,
        )
        self.assertEqual(
            call(self.fin, "export", bid=2, version=v["version"]).status_code, 409
        )
        self.assertEqual(
            call(
                self.fin,
                "control",
                bid=2,
                id=x["id"],
                revision=1,
                action="확인",
                reason="원장 검증",
                proof="REF",
            ).status_code,
            200,
        )
        new = purchase(self.view(2))
        self.assertEqual(
            (new["stage"], new["decision"], new["delta"]), ("미검토", "HOLD", None)
        )
        self.assertEqual(self.book(2)["요약"]["I2"].value, "원장 확인 미결 0건")

    def test_04_all_korean_headers_and_valid_custom(self):
        from columns import LABELS
        from engine import FIELDS

        fs = files()
        for kind, (name, data) in fs.items():
            korean = [LABELS[f] for f in FIELDS[kind]]
            fs[kind] = (
                name,
                ",".join(korean).encode() + b"\n" + data.split(b"\n", 1)[1],
            )
        info = upload(self.buy, fs, op="columns").json
        links = {k: info["schemas"][k]["suggested"] for k in fs}
        self.assertEqual(
            upload(self.buy, fs, mapping=json.dumps(links)).json["total"]["net"], 110801
        )
        fs["orders"] = (
            "custom.csv",
            fs["orders"][1].replace("발주번호".encode(), "내부주문서키".encode(), 1),
        )
        self.assertEqual(
            upload(self.buy, fs, mapping=json.dumps(links)).status_code, 400
        )
        links["orders"]["po"] = "내부주문서키"
        self.assertEqual(
            upload(self.buy, fs, mapping=json.dumps(links)).json["total"]["net"], 110801
        )
        links["orders"]["po"], links["orders"]["vendor"] = "공급사", "내부주문서키"
        self.assertEqual(
            upload(self.buy, fs, mapping=json.dumps(links)).status_code, 400
        )
