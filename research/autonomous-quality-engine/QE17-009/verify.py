"""Validate complete group membership and rates. No product or document is needed."""
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
TYPES = ('fixed','return','aligned','mixed','late')


def verify(path):
    record = json.loads(path.read_bytes())
    assert len(record['engine'])==64
    g = record['groups']
    assert len(g)==len({x['digest'] for x in g})==14
    assert [x['epoch'] for x in g]==list(range(14))
    assert [x['n'] for x in g]==[600]*4+[120,600]*5
    assert [x['positive'] for x in g]==[240,240,0,0,0,0,48,240,0,0,24,120,0,240]
    assert [x['version'] for x in g]==['R2','R2','R3','R3','HQ17','HQ17',
                                       'R2','R2','R2','R2','R2','R2','HQ17','R2']
    assert sum(x['file_pairs'] for x in g)==400 and sum(x['n'] for x in g)==6000
    for x in g:
        assert x.pop('prep_ns')>0 and x.pop('analyze_ns')>0
        assert sum(x['results'].values())==x['n']==15*x['file_pairs']
    m = record['measurements']
    assert len(m)==25 and {(x['condition'],x['method']) for x in m}=={
        (k,j) for k in TYPES for j in ('old','recent','score','loss','checked')}
    for row in m:
        k,j = row['condition'],row['method']
        positive = g[5+2*TYPES.index(k)]['positive']
        assert row['total']==600
        assert row['tp']+row['fn']+row['held_positive']==positive
        assert row['tn']+row['fp']+row['held_negative']==600-positive
        assert row['labels']==(1200 if j in ('old','recent') else 2520)
        assert row.pop('apply_ns')>0 and row.pop('apply_cpu')>=0
        assert row.pop('select_ns')>=0 and row.pop('select_cpu')>=0
        old = j=='old' or (k=='return' and j in ('loss','checked'))
        hold = k=='mixed' and j=='checked'
        assert row['selected']==int(not old)
        assert row['hold']==float(hold) and row['scored']==(0 if hold else 600)
        assert row['tp']==(positive if old else 0)
        assert row['fp']==(240-positive if old else 0)
        assert row['fpr']==(None if hold else row['fp']/(600-positive))
        assert row['overall_recall']==(None if not positive else row['tp']/positive)
        if j not in ('old','recent'):
            h = row['history']
            assert h['distances']==[0.,0.] and h['common']==h['labeled']==120
            assert h['probe_at']==4 and h['as_of']==5 and h['selected']==row['selected']
            assert h['reason']==('contradictory_probe' if hold else None)
    return record['versions'],g,m


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('enable assertions')
    reference=verify(HERE/'results.json')
    for f in sys.argv[1:]:
        assert verify(Path(f))==reference
    print('400 pairs, 6000 indicators, 25 comparisons, repeats',len(sys.argv)-1)
