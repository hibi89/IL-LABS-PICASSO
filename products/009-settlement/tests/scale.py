"""Synthetic benchmark, five independent HTTP sessions against the local WSGI app."""

from test_app import setup, call, put
from app import create
from engine import FIELDS
from concurrent.futures import ThreadPoolExecutor
import time, tempfile, psutil, json, platform
from pathlib import Path


def build(n):
    out = {}
    for k, fields in FIELDS.items():
        lines = [",".join(fields)]
        for i in range(n):
            for j in range(1 if k == "orders" else 2):
                line = f"r{i}-{j},v{i % 80},po{i},001,S{i},2026-12-01,"
                if k == "orders":
                    line += "2,EA,부품,100,T10"
                else:
                    line += f"1,EA,d{i}-{j},01,"
                    if k == "invoices":
                        line += ",101,101,10" if not i % 10 else ",100,100,10"
                lines.append(line)
        out[k] = (k + ".csv", "\n".join(lines).encode())
    return out


def run(n):
    with tempfile.TemporaryDirectory() as td:
        db = Path(td) / "db"
        pw = setup(db)
        app = create(db)
        cs = [app.test_client() for _ in range(5)]
        for i, c in enumerate(cs):
            assert (
                call(
                    c,
                    "login",
                    name=["buy", "fin", "other", "buy", "fin"][i],
                    password=pw,
                ).status_code
                == 200
            )
        fs = build(n)
        t = time.perf_counter()
        assert put(cs[0], fs).status_code == 200
        t1 = time.perf_counter()

        def read(c):
            v = call(c, "view", bid=1).json
            assert v["total"]["net"] == n // 5 and len(v["rows"]) == n
            return next(x["id"] for x in v["rows"] if x["decision"] == "REVIEW")

        with ThreadPoolExecutor(5) as pool:
            ids = list(pool.map(read, cs))
        t2 = time.perf_counter()
        assert (
            call(
                cs[0],
                "review",
                bid=1,
                id=ids[0],
                revision=0,
                action="배정",
                reason="확인",
                owner="stock",
                due="2026-12-31",
            ).status_code
            == 200
        )
        t3 = time.perf_counter()
        v = call(cs[1], "view", bid=1).json
        t4 = time.perf_counter()
        assert len([x for x in v["rows"] if x["decision"] == "REVIEW"]) == n // 10
        t5 = time.perf_counter()
        res = call(cs[1], "export", bid=1, version=v["version"])
        assert res.status_code == 200
        mem = psutil.Process().memory_info()
        print(
            json.dumps(
                dict(
                    orders=n,
                    platform=platform.platform(),
                    preview_import=t1 - t,
                    read5=t2 - t1,
                    assign=t3 - t2,
                    python_filter=t5 - t4,
                    export=time.perf_counter() - t5,
                    bytes=len(res.data),
                    peakMB=getattr(mem, "peak_wset", mem.rss) // 1048576,
                )
            ),
            flush=True,
        )


if __name__ == "__main__":
    for n in [1000, 10000]:
        run(n)
