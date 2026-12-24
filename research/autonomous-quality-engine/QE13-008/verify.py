"""Verify normalized results with or without the application. Run the proof separately."""
from collections import Counter
import csv
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from proof import cases,sha,TOKEN

PIN = '60c754d4f5e528bc6c9c4db798b0e7872bd637e7056bfbfce0f455bc055e5230'


def digest(obj):
    return sha(cases.serialize(obj))


def table(path):
    with path.open(encoding='utf8',newline='') as f:
        return list(csv.DictReader(f))


def validate(folder):
    source = json.loads((HERE/'cases.json').read_text(encoding='utf8'))
    assert source==cases.ledger() and digest(source)==TOKEN
    result = json.loads((folder/'summary.json').read_text(encoding='utf8'))
    rows = table(folder/'observations.csv')
    timing = table(folder/'timing.csv')
    assert len(rows)==result['measured']==432 and len(timing)==result['file_pairs']==29
    assert result['evidence']==dict(ledger=TOKEN,package=cases.PACKAGE,document=cases.DOCUMENT,
        instructions=cases.CASES,manifest_id='2ede4199ed564821d60693f31624e71cce1dd233c81ec8d27fa1bef9488035b8',
        arithmetic=dict(PASS=284,HOLD=128,UNASSESSED=20))
    totals = Counter()
    for row,record in zip(rows,source['display']+source['ratio'],strict=True):
        row['id'] = int(row['id'])
        assert all(row[k]==record[k] for k in ('id','family','location','trial'))
        assert row['expected']==record['expect']
        assert row['expected'] in ('미판정',row['observed'])
        totals[row['expected']+' / '+row['observed']] += 1
    assert result['counts']==totals and not result['mismatches']
    assert digest(rows)==PIN==result['observations']
    assert len({(r['family'],r['group']) for r in timing})==29
    for row in timing:
        name = row['family']
        i = 15*int(row['group'])
        group = source[name][i:i+15]
        actual = [r for r in rows if r['family']==name][i:i+15]
        assert 0<len(actual)==len(group)==int(row['count'])
        assert digest(group)==row['source'] and digest(actual)==row['observations']
        assert all(int(row[k])>0 for k in ('setup_ns','check_ns','peak_bytes'))
        assert all(int(row[k])>=0 for k in ('setup_cpu','check_cpu'))
    print(result['engine'],len(rows),len(timing),dict(totals))


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('enable assertions')
    validate(Path(sys.argv[1]) if len(sys.argv)>1 else HERE/'results')
