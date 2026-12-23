"""Sealed input-only runner for synthetic MD-1 acceptance. Never load expected.csv."""

import sys, json
from pathlib import Path
from engine import reconcile, digest, FIELDS


def run(folder, cut, output):
    fs = {k: (k + ".csv", (folder / (k + ".csv")).read_bytes()) for k in FIELDS}
    r = reconcile(fs, cut)
    data = dict(
        policy="MD-1",
        cut=cut,
        engine_sha=digest(Path(__file__).with_name("engine.py").read_bytes()),
        files={k: m["sha256"] for k, m in r["meta"].items()},
        totals=r["total"],
        results=[],
    )
    for x in r["results"]:
        row = {
            k: x.get(k)
            for k in (
                "key",
                "decision",
                "reasons",
                "A",
                "E",
                "Q",
                "P",
                "B",
                "R",
                "quantity",
                "price",
                "remaining",
                "unbilled",
                "similar",
            )
        }
        row["delta_krw"] = x["delta"]
        for name, k in zip(["order_rows", "receipt_rows", "invoice_rows"], FIELDS):
            row[name] = sorted(a["row_id"] for a in x["rows"] if a["source"] == k)
        data["results"].append(row)
    data["excluded"] = [(a["source"], a["row_id"]) for a in r["excluded"]]
    raw = json.dumps(data, ensure_ascii=False, indent=2).encode()
    with output.open("xb") as f:
        f.write(raw)
    print("output SHA256", digest(raw))


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit("accept.py INPUT_DIR YYYY-MM-DD NEW_RESULT.json")
    run(Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]))
