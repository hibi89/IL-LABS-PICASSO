"""Reconcile changes to exactly tied scores against the original two deposits."""
import importlib.util
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent


def checker(number):
    spec = importlib.util.spec_from_file_location('check'+number,HERE.parent/('QE17-'+number)/'verify.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.verify


def clean(row):
    result = dict(row)
    if row['history']:
        h = row['history'].copy()
        for k in ('losses','loss_order'):
            h.pop(k,None)
        result['history'] = h
    return result


def verify(short,long):
    prior = checker('009')
    current = checker('010')
    v1,g1,m1 = prior(HERE.parent/'QE17-009'/'results.json')
    v2,g2,m2 = prior(short)
    assert (v1,g1)==(v2,g2)
    assert list(map(clean,m1))==list(map(clean,m2))
    old,g3,m3 = current(HERE.parent/'QE17-010'/'results.json')
    new,g4,m4 = current(long,exact=True)
    assert (old,g3)==(new,g4)
    changes = set()
    for left,right in zip(m3,m4,strict=True):
        name,method = right['condition'],right['method']
        if clean(left)!=clean(right):
            changes.add((name,method))
        if name=='mixed' and method=='checked':
            assert left['history']['selected']==0 and right['history']['selected']==1
            assert right['history']['losses'][0]==right['history']['losses'][1]
            assert left['hold']==right['hold']==1
        if name=='mixed' and method=='global':
            assert left['held_positive']==right['fn']==120 and left['fn']==0
            assert right['held_positive']==right['held_negative']==0
            assert left['held_negative']==120 and left['tn']==360 and right['tn']==480
    assert changes=={('mixed','checked'),('mixed','global')}
    for r in m2+m4:
        if r['history'] and 'losses' in r['history']:
            assert r['history']['loss_order']=='exact-bin-brier-v1'
    return g2,m2,g4,m4


if __name__=='__main__':
    if not __debug__ or len(sys.argv) not in (1,3):
        raise SystemExit('provide zero or two new result files')
    reference = verify(HERE/'short.json',HERE/'long.json')
    if len(sys.argv)==3:
        assert verify(*(Path(x) for x in sys.argv[1:]))==reference
    print('33 groups, 18600 indicators, 55 comparisons, two mixed-history changes')
