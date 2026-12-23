"""Check all public CLI fields and a real round-2 database against the current code."""

import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from openpyxl import load_workbook
from test_app import call, create
from test_units import expected, from_meta, workbook_units, changed, cut, files
from store import inspect_db

SEED = """
import sys
from pathlib import Path
from test_app import setup, call, create, put
path=Path(sys.argv[1])
password=setup(path)
b=create(path).test_client()
assert call(b,"login",name="buy",password=password).status_code == 200
for i,source in enumerate(sys.argv[2:],1):
    fs={k:(k+".csv",(Path(source)/(k+".csv")).read_bytes()) for k in ("orders","receipts","invoices")}
    assert put(b,fs).json["id"]==i
    m=call(b,"view",bid=i).json["meta"]["receipts"]
    assert "quantities" not in m and m["qty"]=="584"
print(password)
"""


def check(prior):
    current = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        seeds = []
        for i, (fs, day) in enumerate(
            ((files(), cut), (changed(), cut), (files(), "2026-12-21"))
        ):
            src = tmp / str(i)
            src.mkdir()
            if day == cut:
                seeds.append(str(src))
            for k, (_, raw) in fs.items():
                (src / (k + ".csv")).write_bytes(raw)
            runs = []
            for label, root in (("prior", prior), ("current", current)):
                out = src / (label + ".json")
                subprocess.run(
                    [sys.executable, "-B", "src/accept.py", str(src), day, str(out)],
                    cwd=root,
                    check=True,
                    stdout=subprocess.PIPE,
                )
                runs.append(json.loads(out.read_bytes()))
            assert runs[0].pop("engine_sha") != runs[1].pop("engine_sha")
            assert runs[0] == runs[1] and len(runs[0]["results"]) == 25
            print(
                "PASS CLI",
                day,
                runs[0]["totals"]["net"],
                "all fields except engine_sha",
            )
        dbfile = tmp / "legacy.sqlite"
        password = subprocess.check_output(
            [sys.executable, "-B", "-c", SEED, str(dbfile), *seeds],
            cwd=prior / "tests",
            text=True,
        ).strip()
        old = inspect_db(dbfile)
        c = create(dbfile).test_client()
        assert call(c, "login", name="fin", password=password).status_code == 200
        for bid, fs in ((1, files()), (2, changed())):
            v = call(c, "view", bid=bid).json
            ref = expected(fs, cut)
            assert from_meta(v["meta"]) == ref
            result = call(c, "export", bid=bid, version=v["version"])
            wb = load_workbook(io.BytesIO(result.data))
            assert workbook_units(wb) == ref
        now = inspect_db(dbfile)
        assert all(now[k] == old[k] for k in old if k != "events")
        assert now["events"][0] == old["events"][0] + 2
        print(
            "PASS two original round-2 batches: read + XLSX, eight table digests unchanged, two export events"
        )


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve())
