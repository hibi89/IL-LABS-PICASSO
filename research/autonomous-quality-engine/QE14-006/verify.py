"""Recompute the two independent projections using only anonymized recorded points."""
from pathlib import Path
from statistics import median
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from basis import expected,proof
import material

N = (2,20,1000)
STAGES = ('baseline','before','after','current','reread')
EXPECT = ('init setup-baseline restore-baseline read-baseline compare-baseline '
          'restore-before read-before restore-after read-after compare-after '
          'restore-current read-current compare-current read-baseline compare-baseline').split()


def verify(folder,n):
    from quality_engine.contracts import digest
    from quality_engine.publication import _view
    r = json.loads((folder/f'run-{n}.json').read_bytes())
    assert r['n']==n and r['totals']==proof(n) and r['package']==material.PINS['team']['package']
    assert r['source']=={k:v for k,v in material.PINS['team'].items() if k!='package'}
    assert [x['event'] for x in r['events']]==EXPECT
    assert [e['exit'] for e in r['events']]==[71 if x=='restore-before' else 72 if x=='restore-after'
                                               else 0 for x in EXPECT]
    assert all(e['wall_ns']>0 and e['child_cpu_ns']>=0 and e['child_peak']>0 for e in r['events'])
    assert len(r['trace'])==5 and [x['stage'] for x in r['trace']]==list(STAGES)
    ids = {}
    live = expected(n,True,None)
    ids['source'] = digest(_view(live)[0])
    for slot,point in r['points'].items():
        view = dict(expected(n,slot=='latest',None),point=point)
        ids[slot] = digest(_view(view)[0])
    assert len(set(ids.values()))==3
    for trial,stage in zip(r['trace'],STAGES):
        res = trial['readback']
        edge = stage if stage in ('before','after') else 'normal'
        assert trial['quarantined']==int(stage!='baseline')
        assert trial['comparison'] is (None if stage=='before' else stage=='current')
        assert res['status']=='PASS' and not res['retry'] and not res['incomplete'] and not res['failures']
        assert res['release']=='NOT_AUTHORIZED' and res['independent']=='NOT_RUN'
        assert res['published']==(stage!='before') and res['quarantine']==(stage=='before')
        assert res['plan']['boundary']==edge
        for k in ('source','copy'):
            details = res[k]
            if k=='copy' and stage=='before':
                assert details is None
                continue
            which = 'source' if k=='source' else 'latest' if stage=='current' else 'old'
            assert details['match'] and details['complete'] and details['same_point']
            assert details['observed']==details['expected']==n+1
            assert details['expected_id']==details['observed_id']==ids[which]
            assert not any(details[x] for x in ('duplicates','missing','extra','metadata','changed',
                                                'field_counts','differences','truncated'))
        if stage=='baseline':
            checks = {x:['FAIL',2,{digest(x):2}] for x in ('approved','result','history')}
            checks.update({'point':['FAIL',0,{}],'incomplete':['HOLD',0,{}],'missing-boundary':['HOLD',0,{}]})
            assert trial['controls']==checks
        else:
            assert trial['controls'] is None
    assert r['trace'][0]['readback']==r['trace'][-1]['readback']
    print(n,r['totals'],round(r['wall_ns']/1e9,3),round(r['cpu_ns']/1e9,3),
          round(sum(x['child_cpu_ns'] for x in r['events'])/1e9,3),
          r['peak'],max(x['child_peak'] for x in r['events']),
          round(median(x['review_ns'] for x in r['trace'])/1e6,3),flush=True)
    return r['engine']


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
    path = Path(sys.argv[2]) if len(sys.argv)>2 else HERE/'results'
    pins = {verify(path,n) for n in N}
    assert len(pins)==1
    print('engine',pins.pop())
