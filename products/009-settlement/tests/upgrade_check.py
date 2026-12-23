"""Test a copy of the original product against a new DB, then migrate in place.

Pass a clean export of the first implementation's products/009-settlement directory.
Synthetic data only. No installed customer folder is opened.
"""

import subprocess
import sys
import tempfile
from pathlib import Path

from test_app import call, create, put
from test_acceptance import files, without_return, purchase
from store import inspect_db

SEED = """
from pathlib import Path
import sys
from test_app import setup, call, put, create
from test_rules import files
path=Path(sys.argv[1])
pw=setup(path)
client=create(path).test_client()
assert call(client,"login",name="buy",password=pw).status_code==200
# Make the same raw file bytes available to both implementations. A Git
# archive can be LF while a Windows checkout of the same CSV is CRLF.
fs=files()
for k,(name,raw) in fs.items():
    common=(Path(sys.argv[2])/name).read_bytes()
    assert common.replace(b"\\r\\n",b"\\n")==raw.replace(b"\\r\\n",b"\\n")
    fs[k]=(name,common)
for day in ["2026-11-01","2026-12-20"]:
    assert put(client,fs,day).status_code==200
print(pw)
"""


def test(old):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "test.sqlite"
        pw = subprocess.check_output(
            [
                sys.executable,
                "-B",
                "-c",
                SEED,
                str(path),
                str(Path(__file__).resolve().parent / "public"),
            ],
            cwd=old / "tests",
            text=True,
        ).strip()
        baseline = inspect_db(path)
        assert len(baseline) == 6
        app = create(path)
        after = inspect_db(path)
        assert all(val == after[k] for k, val in baseline.items())
        assert set(after) - set(baseline) == {"layouts", "guards", "comparisons"}
        b, f = app.test_client(), app.test_client()
        for client, user in [(b, "buy"), (f, "fin")]:
            assert call(client, "login", name=user, password=pw).status_code == 200
        empty = call(f, "view", bid=1).json
        assert empty["total"]["total"] == 0
        assert call(f, "export", bid=1, version=empty["version"]).status_code == 400
        v = call(f, "view", bid=2).json
        assert v["comparison"]["legacy"] and v["total"]["net"] == 110801
        from test_units import expected, from_meta, cut

        assert from_meta(v["meta"]) == expected(files(), cut)
        assert call(f, "export", bid=2, version=v["version"]).status_code == 200
        assert put(b, files()).json["duplicate"]
        assert put(b, without_return()).json["id"] == 3
        v = call(f, "view", bid=3).json
        assert v["total"]["net"] == -9199 and purchase(v)["stage"] == "원장 확인"
        print(
            "PASS previous six tables unchanged at startup, legacy zero blocked, 25 results retained, RT1 detected"
        )


if __name__ == "__main__":
    test(Path(sys.argv[1]).resolve())
