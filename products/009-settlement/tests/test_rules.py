import unittest, sys, csv, io, re
from pathlib import Path

base = Path(__file__).resolve().parent
sys.path.insert(0, str(base.parent / "src"))
from engine import FIELDS, reconcile, D

cut = "2026-12-20"


def files():
    return {
        s: (s + ".csv", (base / "public" / (s + ".csv")).read_bytes()) for s in FIELDS
    }


def edit(kind, id, **kw):
    fs = files()
    reader = csv.DictReader(io.StringIO(fs[kind][1].decode("utf-8-sig")))
    out = io.StringIO()
    w = csv.DictWriter(out, reader.fieldnames)
    w.writeheader()
    for r in reader:
        if r["row_id"] == id:
            r.update(kw)
        w.writerow(r)
    fs[kind] = (kind + ".csv", out.getvalue().encode())
    return fs


def result(f, day=cut):
    return reconcile(f, day)["results"]


def find(f, id):
    return next(x for x in result(f) if any(r["row_id"] == id for r in x["rows"]))


class Rules(unittest.TestCase):
    def compare(self, fs):
        with (base / "public/expected.csv").open(encoding="utf-8-sig") as h:
            expected = list(csv.DictReader(h))
        actual = reconcile(fs, cut)
        self.assertEqual(
            actual["total"],
            dict(
                total=25,
                positive=129201,
                negative=-18400,
                net=110801,
                absolute=147601,
                unknown=8,
            ),
        )
        left = actual["results"][:]
        for e in expected:
            evidence = lambda x: [
                {r["row_id"] for r in x["rows"] if r["source"] == s} for s in FIELDS
            ]
            ref = [
                set(filter(None, e[s + "_rows"].split("|")))
                for s in ("order", "receipt", "invoice")
            ]
            matches = [x for x in left if evidence(x) == ref]
            self.assertEqual(len(matches), 1, e)
            x = matches[0]
            left.remove(x)
            self.assertEqual(
                (x["decision"], set(x["reasons"]), x["delta"]),
                (
                    e["decision"],
                    set(filter(None, e["reasons"].split("|"))),
                    int(e["delta_krw"]) if e["delta_krw"] else None,
                ),
                e,
            )
            if x["delta"] is not None:
                self.assertEqual(
                    [D(t) for t in re.findall(r"-?\d+(?:\.\d+)?", e["formula"])],
                    [x["A"], D(x["R"]), D(x["P"]), x["delta"]],
                )
                self.assertEqual(x["delta"], x["quantity"] + x["price"])
        self.assertFalse(left)

    def test_public(self):
        self.compare(files())

    def test_reversed(self):
        def reverse(b):
            head, *rows = b.splitlines()
            return b"\n".join([head] + rows[::-1])

        self.compare({s: (n, reverse(b)) for s, (n, b) in files().items()})

    def test_change(self):
        self.assertEqual(reconcile(files(), "2026-12-21")["total"]["net"], 105601)
        for f, reason in [
            (edit("receipts", "R1013", ref=""), "INVALID_ADJUSTMENT"),
            (edit("invoices", "I1016", net="31"), "NET_ERROR"),
        ]:
            self.assertTrue(any(reason in x["reasons"] for x in result(f)))
        for kw, reason in [
            (dict(seq="01"), "DUP_INVOICE"),
            (dict(line=""), "AMBIGUOUS"),
        ]:
            fs = edit("invoices", "I1007", **kw)
            for id in ("O1005", "O1006"):
                self.assertIn(reason, find(fs, id)["reasons"])
            self.assertEqual(find(fs, "O1023")["decision"], "MATCH")
        for kw in [dict(date="2026-02-30"), dict(qty="1e3"), dict(row_id="O1002")]:
            with self.assertRaises(ValueError):
                result(edit("orders", "O1003", **kw))

    def test_new(self):
        f = edit("invoices", "I1001", qty="95", net="2280000", vat="228000")
        x = find(f, "I1001")
        self.assertEqual((x["decision"], x["remaining"]), ("PARTIAL", "5"))
        self.assertIn(
            "INVALID_ADJUSTMENT",
            find(edit("receipts", "R1003", qty="-61"), "R1003")["reasons"],
        )
        self.assertEqual(
            find(edit("orders", "O1001", sku="new"), "O1001")["decision"], "HOLD"
        )


if __name__ == "__main__":
    unittest.main()
