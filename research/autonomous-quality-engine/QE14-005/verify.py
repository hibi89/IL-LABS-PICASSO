"""Recheck reported histories and mutations without the product or its vault."""
from pathlib import Path
from collections import Counter
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from race import verdict, CASES, ORDERS, material


def verify(path):
    report = json.loads(path.read_text(encoding='utf8'))
    assert len(report['engine'])==64 and report['scope']==material.PINS['team']
    rows = report['trials']
    assert len(rows)==36 and {(r['rep'],r['case'],r['order']) for r in rows}=={
        (i,c,k) for i in range(3) for c in CASES for k in ORDERS}
    observations = Counter()
    for row in rows:
        case,order = row['case'],row['order']
        assert len(row['events'])==2
        new = verdict(case,row['events'],row['live'])
        assert all(row[k]==v for k,v in new.items())
        assert row['result']['status']=='PASS' and row['restore_match']
        assert row['restored_id']==row['restored_observation']
        assert row['equal']==(case=='duplicate')
        assert len(row['negatives'])==(2 if row['equal'] else 3)
        assert set(row['negatives'].values())=={'FAIL'}
        assert row['setup']==(4 if case=='after' else 2)
        assert row['processes']==11 and len(row['phase_ns'])==9 and min(row['phase_ns'])>0
        first = min(row['locks'],key=row['locks'].get)
        if order!='free':
            assert order==first and row['result']['overlaps']==1
        for event in row['events']:
            assert event['start'] <= row['locks'][event['id']] <= event['end']
            assert (event['response']['status']==200)==(event['id']==first or row['equal'])
        observations['overlaps']+=row['result']['overlaps']
        observations['controls']+=len(row['negatives'])
        observations['histories']+=1
    print(path.name,dict(observations))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)<2:
        raise SystemExit('pass engine root')
    sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
    verify(HERE/'results.json')
    for extra in sys.argv[2:]:
        verify(Path(extra))
