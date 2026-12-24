"""Check all counts, scope transitions and the separate post-change label bill."""
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
TYPES = ('fixed','return','late','benign','silent')
METHODS = ('recent','single','bound','renewed')


def verify(path):
    log = json.loads(path.read_bytes())
    assert len(log['engine'])==64
    assert log['criterion']=='0eacb458566b62d6d9e4dd2593a81a77ec5e51fa703829255d4148bfb2153123'
    groups = log['groups']
    assert [g['batch'] for g in groups]==list(range(23))
    assert len({g['digest'] for g in groups})==23
    assert [g['at'] for g in groups]==[0,1,2,3]+[4,5,6]*2+[4,5,6,7,8]*2+[4,5,6]
    assert [g['n'] for g in groups]==[600]*4+[240,1200,600]*2+[240,1200,240,1200,600]*2+[240,1200,600]
    assert [g['positive'] for g in groups]==[240,240,0,0,0,0,0,96,480,240,0,0,96,480,240,0,0,0,0,0,0,0,240]
    assert [g['version'] for g in groups]==['R2','R2','R3','R3']+['HQ17']*3+['R2']*3+[
        'HQ17','HQ17','R2','R2','R2','R3','R3','HQ17','HQ17','HQ17','R2','R2','R2']
    assert sum(g['file_pairs'] for g in groups)==1032 and sum(g['n'] for g in groups)==15480
    print('data preparation and observation',sum(g['prep_ns'] for g in groups),
          sum(g['analyze_ns'] for g in groups))
    for g in groups:
        assert g.pop('prep_ns')>0 and g.pop('analyze_ns')>0
        assert g['n']==15*g['file_pairs']==sum(g['results'].values())
    table = {(r['condition'],r['method']):r for r in log['measurements']}
    assert len(log['measurements'])==20 and set(table)=={(a,b) for a in TYPES for b in METHODS}
    for (name,method),r in table.items():
        marked = name in ('late','benign')
        renewed = marked and method=='renewed'
        held = marked and method=='bound'
        expected = groups[(6,9,14,19,22)[TYPES.index(name)]]
        positive = expected['positive']
        assert r['sample']==expected['digest'] and (r['initial']!=r['target'])==marked
        assert r['labels']==(1200 if method=='recent' else 5280 if renewed else 3840)
        assert r['clock']==(8 if renewed else 6) and r['total']==600
        assert r['tp']+r['fn']+r['held_positive']==positive
        assert r['tn']+r['fp']+r['held_negative']==600-positive
        assert r['tp']==(240 if (name=='return' and method!='recent') or
                         (name=='late' and renewed) else 0)
        assert r['fp']==0 and r['hold']==float(held) and r['scored']==(0 if held else 600)
        assert r['fpr']==(None if held else 0) and r['overall_fpr']==0
        assert r['overall_recall']==(r['tp']/positive if positive else None)
        assert (r.pop('refresh_ns')>0)==renewed
        for key in ('select_ns','select_cpu','refresh_cpu','apply_ns','apply_cpu'):
            assert r.pop(key)>=0
        if method in ('bound','renewed'):
            h = r['evidence']
            assert h['differences']==(['release'] if held else [])
            assert h['reason']==('scope_changed' if held else None)
            assert h['current_scope']['release']==r['target']
            assert h['control_scope']==h['probe_scope']
            assert h['probe_at']==r['clock']-2 and h['controls']==r['clock']-1
            assert bool(h['prior'])==renewed
            assert (r['controls']!=table[name,'single']['controls'])==renewed
            if not marked:
                assert r['prediction']==table[name,'single']['prediction']
    return log['criterion'],groups,log['measurements']


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('enable assertions')
    reference = verify(HERE/'results.json')
    for name in sys.argv[1:]:
        assert verify(Path(name))==reference
    print('23 groups, 15480 indicators, 1032 file pairs, 20 comparisons, repeats',len(sys.argv)-1)
