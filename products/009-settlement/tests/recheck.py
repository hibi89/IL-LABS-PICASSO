"""Public synthetic timing. Can also run next to round one's tests/scale.py with --baseline."""

import argparse
import json
import statistics
import tempfile
import time
from pathlib import Path

from scale import build
from test_app import setup, call, put, create


def run(baseline):
    with tempfile.TemporaryDirectory() as t:
        path = Path(t) / "desk.sqlite"
        pw = setup(path)
        app = create(path)
        b, w, f = [app.test_client() for _ in range(3)]
        for client, name in [(b, "buy"), (w, "stock"), (f, "fin")]:
            assert call(client, "login", name=name, password=pw).status_code == 200
        fs = build(1000)
        assert put(b, fs).status_code == 200
        old = call(b, "view", bid=1).json
        assert old["total"]["net"] == 200
        chosen = next(x for x in old["rows"] if x["key"][1] == "po0")
        for i, (who, act) in enumerate(
            [(b, "배정"), (w, "회신"), (b, "검토 요청"), (f, "종결")]
        ):
            result = call(
                who,
                "review",
                bid=1,
                id=chosen["id"],
                revision=i,
                reason="공개 재검토 사례",
                proof="CHECK-01",
                action=act,
                owner="stock",
                due="2026-12-31",
            )
            assert result.status_code == 200, result.json
        old = call(b, "view", bid=1).json
        name, raw = fs["invoices"]
        before = b",d1-0,01,,100,100,10"
        assert raw.count(before) == 1
        fs["invoices"] = (name, raw.replace(before, b",d1-0,01,,101,101,10"))
        start = time.perf_counter()
        assert put(b, fs).status_code == 200
        mid = time.perf_counter()
        v = call(b, "view", bid=2).json
        if baseline:
            orig = {x["id"]: x for x in old["rows"]}
            # An external key comparison only for the single known numeric edit.
            changed = [x for x in v["rows"] if x["delta"] != orig[x["id"]]["delta"]]
        else:
            changed = [x for x in v["rows"] if x["trend"] == "changed"]
        end = time.perf_counter()
        assert [x["key"][1] for x in changed] == ["po1"]
        assert len(v["rows"]) == 1000 and v["total"]["net"] == 201
        a = next(x for x in v["rows"] if x["id"] == chosen["id"])
        assert a["stage"] == "미검토", a["stage"]
        if not baseline:
            assert v["comparison"]["counts"] == dict(
                same=999, changed=1, added=0, removed=0
            )
            assert v["comparison"]["ledger"]["invoices"]["changed"] == 1
            assert a["trend"] == "same"
            history = call(b, "events", bid=2, id=chosen["id"]).json
            assert [e["action"] for e in history["previous"]] == [
                "종결",
                "검토 요청",
                "회신",
                "배정",
            ], [e["action"] for e in history["previous"]]
            assert all(
                json.loads(e["details"])["proof"] == "CHECK-01"
                for e in history["previous"]
            )
        return [round(mid - start, 4), round(end - mid, 4), round(end - start, 4)]


if __name__ == "__main__":
    opts = argparse.ArgumentParser()
    opts.add_argument("--baseline", action="store_true")
    opts.add_argument("--runs", type=int, default=3)
    args = opts.parse_args()
    times = [run(args.baseline) for i in range(args.runs)]
    print(
        json.dumps(
            dict(
                version="original+external delta scan"
                if args.baseline
                else "candidate",
                orders=1000,
                changed_keys=["po1"],
                approval_inherited=False,
                preview_save_and_view_scan_seconds=times,
                median_seconds=statistics.median(row[2] for row in times),
            )
        )
    )
