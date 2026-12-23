from test_rules import files, edit, cut
from app import create
from store import init, backup, restore, db, account, inspect_db
from pathlib import Path
from openpyxl import load_workbook
from unittest.mock import patch
import tempfile, io, unittest, secrets, sqlite3


def setup(path):
    pw = secrets.token_hex(12)
    init(path, pw)
    with db(path, True) as c:
        for name, role in [
            ("buy", "buyer"),
            ("other", "buyer"),
            ("stock", "warehouse"),
            ("fin", "finance"),
        ]:
            account(c, name, role, pw, "admin")
    return pw


def call(client, op, **kw):
    return client.post("/api/" + op, headers={"X-Desk": "1"}, json=kw)


def upload(client, fs, day=cut, op="preview", **extra):
    return client.post(
        "/api/" + op,
        headers={"X-Desk": "1"},
        data=dict(
            cut=day, **extra, **{k: (io.BytesIO(b), n) for k, (n, b) in fs.items()}
        ),
    )


def put(client, fs, day=cut):
    p = upload(client, fs, day).json
    return upload(
        client,
        fs,
        day,
        "import",
        signature=p["signature"],
        confirmed="yes",
        previous=p["previous"],
    )


class Workflow(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.path = Path(t.name) / "db.sqlite"
        self.pw = setup(self.path)
        self.app = create(self.path)
        self.b, self.f, self.w, self.a = [
            self.login(n) for n in ("buy", "fin", "stock", "admin")
        ]

    def login(self, n):
        c = self.app.test_client()
        assert call(c, "login", name=n, password=self.pw).status_code == 200
        return c

    def test_flow(self):
        b, f, w = self.b, self.f, self.w
        self.assertEqual(put(b, files()).json["id"], 1)
        self.assertTrue(put(b, files()).json["duplicate"])
        v = call(b, "view", bid=1).json

        def field(id):
            return next(
                x["id"] for x in v["rows"] if any(r["row_id"] == id for r in x["rows"])
            )

        def do(client, act, rev, id="O1001"):
            return call(
                client,
                "review",
                bid=1,
                id=field(id),
                action=act,
                revision=rev,
                reason="확인",
                proof="RT1",
                due="2026-12-30",
                owner="stock",
            ).status_code

        self.assertEqual(call(w, "view", bid=1).status_code, 403)
        self.assertEqual(do(b, "배정", 0), 200)
        self.assertEqual(do(self.login("other"), "배정", 0), 409)
        x = call(w, "view", bid=1).json["rows"]
        self.assertEqual(len(x), 1)
        self.assertNotIn("price", str(x))
        self.assertEqual(do(w, "회신", 1), 200)
        self.assertEqual(do(b, "검토 요청", 2), 200)
        self.assertEqual(do(b, "종결", 3), 403)
        self.assertEqual(do(f, "반려", 3), 200)
        self.assertEqual(do(b, "검토 요청", 4), 200)
        with db(self.path, True) as c:
            c.execute("update users set role='finance' where name='buy'")
        self.assertEqual(do(b, "종결", 5), 403)
        with db(self.path, True) as c:
            c.execute("update users set role='buyer' where name='buy'")
        self.assertEqual(do(f, "종결", 5), 200)
        for id in ("O1002", "O1014"):
            for rev, (who, act) in enumerate(
                [(b, "배정"), (w, "회신"), (b, "검토 요청"), (f, "종결")]
            ):
                self.assertEqual(do(who, act, rev, id), 400 if rev == 3 else 200)
        self.assertEqual(call(w, "export", bid=1).status_code, 403)
        self.assertEqual(
            call(f, "export", bid=1, version=v["version"]).status_code, 409
        )
        snap = backup(self.path)
        self.assertEqual(
            put(
                b, edit("invoices", "I1001", qty="95", net="2280000", vat="228000")
            ).json["id"],
            2,
        )
        new = call(f, "view", bid=2).json
        self.assertEqual(new["previous"][field("O1001")], [120000, "종결", "REVIEW"])
        self.assertEqual(
            next(r for r in new["rows"] if r["id"] == field("O1001"))["stage"], "이월"
        )
        with self.assertRaises(ValueError):
            restore(self.path, snap[0], "invalid")
        restore(self.path, *snap[:2])
        self.assertEqual(inspect_db(self.path)["items"], snap[2]["items"])
        self.assertEqual(
            len(
                call(self.login("fin"), "events", bid=1, id=field("O1001")).json[
                    "events"
                ]
            ),
            6,
        )

    def test_export(self):
        put(self.b, edit("orders", "O1001", item='=1+1,"원문"'))
        version = call(self.f, "view", bid=1).json["version"]

        def output():
            return call(self.f, "export", bid=1, version=version)

        with patch("app.report", side_effect=OSError("full")):
            self.assertEqual(output().status_code, 503)
        wb = load_workbook(io.BytesIO(output().data))
        self.assertEqual(wb.sheetnames, ["요약", "판정", "근거", "조치", "제외오류"])
        rows = list(wb["판정"].values)[1:]
        self.assertEqual(len(rows), 25)
        self.assertEqual(sum((r[2] or 0) for r in rows), 110801)
        self.assertEqual(sum(r[2] is None for r in rows), 8)
        self.assertTrue(any(r[5] == "001" and r[7] == '=1+1,"원문"' for r in rows))
        self.assertTrue(any(r[2] == -4000 for r in rows))
        # MD009-06 adds generated internal destinations in one column only.
        # User strings, formulas and all external links remain disallowed.
        jumps = 0
        for sheet in wb:
            for row in sheet:
                for cell in row:
                    self.assertNotEqual(cell.data_type, "f")
                    if cell.hyperlink:
                        jumps += 1
                        self.assertEqual((sheet.title, cell.column), ("판정", 26))
                        self.assertIsNone(cell.hyperlink.target)
                        self.assertRegex(cell.hyperlink.location, r"^'근거'!A[0-9]+$")
                        dest = int(cell.hyperlink.location.split("!A")[1])
                        self.assertEqual(wb["근거"].cell(dest, 1).value, row[21].value)
        self.assertEqual(jumps, 25)

    def test_rollback(self):
        put(self.b, files())
        old = inspect_db(self.path)
        self.assertEqual(
            upload(self.b, edit("receipts", "R1001", date="2026-02-30")).status_code,
            400,
        )
        with patch("app.log", side_effect=sqlite3.OperationalError("disk full")):
            self.assertEqual(put(self.b, files(), "2026-12-21").status_code, 503)
        self.assertEqual(old, inspect_db(self.path))
        self.assertEqual(call(self.a, "policy", box=12, reason="합성").status_code, 200)
        self.assertEqual(call(self.b, "activate", id=2).status_code, 403)
        self.assertEqual(call(self.f, "activate", id=2).status_code, 200)
        self.assertEqual(put(self.b, files()).json["id"], 2)
