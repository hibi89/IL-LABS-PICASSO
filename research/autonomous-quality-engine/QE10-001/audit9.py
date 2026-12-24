"""Compare serial reproductions with the archived results, without copying raw input."""
from pathlib import Path
import csv
from statistics import median
import json
import sys


def compare(base, original):
    out = {}
    for name in ('desk','bid','desk-valid','bid-valid'):
        path = name+'-rounds.csv'
        def rows(folder):
            with (folder/path).open(newline='') as stream:
                return list(csv.DictReader(stream))
        before = rows(original)
        after = rows(base)
        assert len(before) == len(after) == 1800
        assert all(int(b['feasible'])==20 for b in after)
        delta = [(b['repeat'],b['cap'],b['stage'],k,a[k],b[k])
                 for a,b in zip(before,after) for k in a if b[k] != a[k]]
        data = json.loads((base/(name+'-live.json')).read_bytes())
        out[name] = dict(archived_cell_diff=delta,
            live_ms={v:median(x['times_ms']) for v,x in data.items()},
            counts={str(cap):[sum(int(row['simulated']) for row in after
                if int(row['cap'])==cap and int(row['stage'])==v) for v in (7,8,9)]
                    for cap in (8,16,23,32)})
    return out


if __name__=='__main__':
    print(json.dumps(compare(Path(sys.argv[1]),Path(__file__).resolve().parents[2]/'selective-transfer'),
                     ensure_ascii=False,indent=2))
