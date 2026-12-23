import tempfile, subprocess, sys, unittest
from pathlib import Path
from test_app import setup, create, call, put, files, inspect_db, upload
from test_rules import base


class Safety(unittest.TestCase):
    def test_crash(self):
        with tempfile.TemporaryDirectory() as t:
            path = Path(t) / "desk.sqlite"
            pw = setup(path)
            client = create(path).test_client()
            call(client, "login", name="buy", password=pw)
            self.assertEqual(put(client, files()).status_code, 200)
            before = inspect_db(path)
            script = """from test_app import *
import os,sys
c=create(Path(sys.argv[1])).test_client()
assert call(c,'login',name='buy',password=input()).status_code==200
with patch('app.log',side_effect=lambda *a,**k:os._exit(88)):
 put(c,files(),'2026-12-21')
"""
            p = subprocess.run(
                [sys.executable, "-c", script, str(path)],
                cwd=base,
                input=pw + "\n",
                text=True,
                timeout=60,
            )
            self.assertEqual(p.returncode, 88)
            self.assertEqual(before, inspect_db(path))
            self.assertEqual(put(client, files(), "2026-12-21").json["id"], 2)

    def test_mapping(self):
        with tempfile.TemporaryDirectory() as t:
            path = Path(t) / "desk.sqlite"
            pw = setup(path)
            c = create(path).test_client()
            call(c, "login", name="buy", password=pw)
            fs = files()
            fs["orders"] = (
                "발주.csv",
                fs["orders"][1].replace(b"row_id", "행번호".encode(), 1),
            )
            self.assertEqual(upload(c, fs).status_code, 400)
            self.assertEqual(
                upload(c, fs, mapping='{"orders":{"row_id":"행번호"}}').json["total"][
                    "net"
                ],
                110801,
            )
            self.assertEqual(
                c.post(
                    "/api/state",
                    headers={"X-Desk": "1", "Origin": "https://example.com"},
                ).status_code,
                403,
            )
            self.assertEqual(c.post("/api/state").status_code, 403)
            self.assertEqual(
                call(c, "account", name="buy", role="finance").status_code, 403
            )
            self.assertEqual(
                upload(c, files(), op="import", signature="bad").status_code, 400
            )
            self.assertEqual(call(c, "state").json["latest"], 0)
