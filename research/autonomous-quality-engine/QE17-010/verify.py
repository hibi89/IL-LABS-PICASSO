"""Reconcile six fixed arms and the separate decision and hold denominators."""
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
TYPES = ('fixed','return','aligned','mixed','late')
COSTS = dict(recent4=1200,checked=2640,global_=3840,forced=3840,local=3840,fresh=1440)
COSTS['global'] = COSTS.pop('global_')


def verify(path,*,exact=False):
    log = json.loads(path.read_bytes())
    assert len(log['engine'])==64
    groups = log['groups']
    assert len(groups)==len({g['digest'] for g in groups})==19
    assert [g['at'] for g in groups] == list(range(4))+[4,5,6]*5
    assert [g['epoch'] for g in groups]==list(range(-34,-15))
    assert [g['n'] for g in groups]==[600]*4+[240,1200,600]*5
    assert [g['positive'] for g in groups]==[240,240,0,0,0,0,0,96,480,240,0,0,0,48,240,120,0,0,240]
    assert [g['version'] for g in groups]==['R2','R2','R3','R3']+['HQ17']*3+['R2']*9+['HQ17']*2+['R2']
    assert sum(g['file_pairs'] for g in groups)==840 and sum(g['n'] for g in groups)==12600
    for g in groups:
        assert g.pop('prep_ns')>0 and g.pop('analyze_ns')>0
        assert g['n']==15*g['file_pairs']==sum(g['results'].values())
    rows = log['measurements']
    table = {(r['condition'],r['method']):r for r in rows}
    assert len(rows)==30 and set(table)=={(a,b) for a in TYPES for b in COSTS}
    for (name,method),r in table.items():
        assert r['total']==600 and r['labels']==COSTS[method] and r['drift']==0
        assert r.pop('apply_ns')>0 and r.pop('apply_cpu')>=0
        assert r.pop('select_ns')>=0 and r.pop('select_cpu')>=0
        if method in ('local','forced','fresh','global'):
            assert r['controls']==table[name,'local']['controls']
        positive = groups[6+3*TYPES.index(name)]['positive']
        assert r['tp']+r['fn']+r['held_positive']==positive
        assert r['tn']+r['fp']+r['held_negative']==600-positive
        assert r['fp']==r['control_flags']==0
        assert r['tp']==(240 if name=='return' and method!='recent4' else 0)
        all_held = name=='mixed' and method=='checked'
        some = name=='mixed' and (method in ('local','fresh') or (method=='global' and not exact))
        assert r['held_positive']==(120 if all_held or some else 0)
        assert r['held_negative']==(480 if all_held else 120 if some else 0)
        assert r['hold']==(r['held_positive']+r['held_negative'])/600
        assert r['fpr']==(None if all_held else 0) and r['overall_fpr']==0
        assert r['overall_recall']==(r['tp']/positive if positive else None)
        assert r['scored']==(0 if all_held else 360 if some and method=='local' else 600)
        h = r['history']
        if method in ('local','forced','checked'):
            assert h['probe_at']==4 and h['common']==h['labeled']==240 and h['as_of']==6
            assert h['reason']==('contradictory_probe' if all_held else None)
            if method=='checked':
                if name=='mixed':
                    assert abs(h['losses'][0]-h['losses'][1])<1e-14
                    assert h['selected']==int(exact)
                continue
            assert h['controls']==5 and h['uniform']==(method=='local')
            assert h['selected_bins']==[1,None if some else int(name!='return')]
        else:
            assert h is None
    return log['versions'],groups,rows


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('enable assertions')
    reference = verify(HERE/'results.json')
    for name in sys.argv[1:]:
        assert verify(Path(name))==reference
    print('840 file pairs, 12600 indicators, 30 comparisons, repeats',len(sys.argv)-1)
