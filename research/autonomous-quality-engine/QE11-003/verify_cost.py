"""Verify direct measurements without access to product inputs or source code."""
import csv
from pathlib import Path
from statistics import median

calls = total = 0
for file in sorted((Path(__file__).parent/'actual').glob('*.csv')):
    with file.open(encoding='utf8',newline='') as stream:
        items = list(csv.DictReader(stream))
    for group in sorted({r['group'] for r in items}):
        rows = [r for r in items if r['group']==group]
        total += 1
        assert len(rows)==6
        assert len({(r['rep'],r['method']) for r in rows})==6
        assert all(r['calls']=='480' and r['exact_outputs']=='1' for r in rows)
        assert len({(r['inputs'],r['signals'],r['evidence']) for r in rows})==1
        def measure(arm,key):
            values = [float(r[key]) for r in rows if r['method']==arm]
            assert len(values)==3
            return median(values)
        a,b = [measure(arm,'wall_ms') for arm in ('15-hull','group-auto')]
        print(group,a,b,round(100*(1-b/a),3))
        calls += sum(int(r['calls']) for r in rows)
assert total==7 and calls==20160
print(total,calls)
