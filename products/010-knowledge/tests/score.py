"""Score saved first outputs, independently of the running engine and input order."""
import argparse
import csv
import json
from pathlib import Path
from hashlib import sha256


def table(p):
    with Path(p).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def grade(folder, results):
    folder, results = Path(folder), Path(results)
    raw = results.read_bytes()
    manifest = json.loads((results.parent / "manifest.json").read_bytes())
    assert manifest["output_sha256"] == sha256(raw).hexdigest()
    for name, value in manifest["inputs"].items():
        assert sha256((folder / name).read_bytes()).hexdigest() == value, name
    recorded = json.loads(raw)
    expected = {a["case_id"]: a for a in table(folder / "expected.csv")}
    queries = {a["case_id"]: a for a in table(folder / "queries.csv")}
    originals = table(folder / "clauses.csv")
    links = table(folder / "links.csv")
    assert {r["case_id"] for r in recorded} == expected.keys() == queries.keys()
    assert len(recorded) == len(expected)
    summary = []
    for result in recorded:
        key = result["case_id"]
        supplied, criteria = queries[key], expected[key]
        assert result["status"] == criteria["status"], key
        assert result["certainty"] == criteria["certainty"], key
        assert result["reason"] and result["label"]
        for side in ("before", "after"):
            ids = result[side + "_ids"]
            assert set(ids) == set(filter(None, criteria[side + "_ids"].split("|"))), key
            assert ids == [v["id"] for v in result[side]], key
            for row in result[side]:
                assert row["file"] == "clauses.csv" and row["record"] >= 2
                origin = originals[row["record"] - 2]
                for field, value in origin.items():
                    assert row[field] == (value if field in ("text", "number", "title", "locator", "owner") else value.strip())
                for field in ("query", "mode", "known", "scope", "event", "d1", "d2"):
                    assert result["conditions"][field] == supplied[field].strip()
                assert result["approval"]["author"] != result["approval"]["reviewer"]
                assert row["state"] == "APPROVED" and row["published"] <= supplied["known"]
                day = supplied["d1" if side == "before" else "d2"]
                assert row["start"] <= day and (not row["end"] or day < row["end"])
                assert row["scope"] in ("ALL", supplied["scope"]) and row["event"] == supplied["event"]
        for edge in result["links"]:
            assert edge["file"] == "links.csv"
            assert all(edge[k] == v.strip() for k, v in links[edge["record"]-2].items())
        if result["status"] in ("DELETED", "ADDED"):
            assert any(e.get("notice") and e["review"] == "CONFIRMED" for e in result["links"])
        summary.append({"case": key, "status": result["status"], "before": result["before_ids"],
                        "after": result["after_ids"], "certainty": result["certainty"]})
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("results", type=Path)
    opt = parser.parse_args()
    print("PASS", len(grade(opt.input, opt.results)))
