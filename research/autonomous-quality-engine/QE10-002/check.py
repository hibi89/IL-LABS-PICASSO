"""Recompute scores, choices and between-version differences. No product loaded."""
from fractions import Fraction
from math import fsum, isfinite
from pathlib import Path
import csv
import gzip
import json
import sys

HERE = Path(__file__).resolve().parent
CAPS = (8,16,23,32)
FIELDS = ('simulated', 'applied', 'pilot', 'positive3', 'mixed3', 'mixed4', 'exact6')
METHODS = ('native','left','fsum','exact')


def arm(a, version):
    fail, base = a['errors'], a['novel']
    parts = a['coverage']
    assert len(parts) == 10 and 0 <= fail <= 40 and 0 <= base <= 40
    assert all(d == (20 if i%2 == 0 else 15) and d <= n <= 40*d
               for i,(n,d) in enumerate(parts))
    assert len(a['plan']) == 64
    f = [x/y for x,y in parts]
    left = 0.
    for v in f:
        left += v
    precise = fsum(f)
    exact = sum((Fraction(x,y) for x,y in parts), Fraction(0))/2 + base
    scores = dict(left=base+.5*left, fsum=base+.5*precise, exact=exact)
    scores['native'] = scores['left' if version=='311' else 'fsum']
    assert a['values'] == {k:str(v) for k,v in scores.items()}
    return {k:(fail,v) for k,v in scores.items()}


def read(version):
    results = json.loads(gzip.decompress((HERE/('sum'+version+'.json.gz')).read_bytes()))
    assert results['python'] == {'311':'3.11.9','313':'3.13.17'}[version]
    assert results['calls'] == 1300 and results['source'] == (
        'c2b0613c3d420b41a6b1d33d122cbe45e250f4a86f2c6a3a57c3e27959c95d04')
    assert results['engine']=='728e5dea2bb71f93e733a4966fd54f58716b65b1cc129bff9e449a7e1ad4c37b'
    assert len(results['rows'])==300
    assert all(isfinite(results[k]) and results[k]>0 for k in ('wall','cpu','peak'))
    return results


def original(valid):
    label = 'desk-valid' if valid else 'desk'
    p = HERE.parents[1]/'selective-transfer'/(label+'-rounds.csv')
    with p.open(encoding='utf8',newline='') as stream:
        rows = [r for r in csv.DictReader(stream) if r['stage']=='9']
    assert len(rows)==600
    return {(int(r['repeat']),int(r['cap'])):[int(r[k]) for k in FIELDS] for r in rows}


def verify(data, version, reference=False):
    rows = {}
    recorded = json.loads((HERE.parent/'QE10-001'/('win'+version+'.json')).read_bytes())
    replay = 0
    for idx,r in enumerate(data['rows']):
        valid,rep = r['valid'],r['rep']
        assert type(valid) is bool and int(valid)*150+rep == idx and 0<=rep<150
        rows[valid,rep] = r
        u,v = [arm(a,version) for a in r['arms']]
        assert r['choices'] == {k:v[k]>u[k] for k in METHODS}
        picked = r['choices']['native']
        expected = {k for k in METHODS[1:] if r['choices'][k]!=picked or rep in (0,149)}
        assert set(r['alternatives']) == expected
        replay += len(expected)
        for key,experiment in [('native',r['original']),*r['alternatives'].items()]:
            assert len(experiment['counts'])==4 and len(experiment['trace'])==64
            if r['choices'][key]==picked:
                assert experiment==r['original']
            hits = 0
            for row in experiment['counts']:
                assert len(row)==7 and row[1]==int(r['choices'][key]) and 1<=row[2]<=80
                assert hits <= row[0] == sum(row[3:]) <= 20
                hits = row[0]
    assert replay == data['extra'] and len(rows)==300
    for valid in (False,True):
        name = 'desk-valid' if valid else 'desk'
        prior = recorded[name]
        for pos,cap in enumerate(CAPS):
            assert sum(rows[valid,i]['original']['counts'][pos][0] for i in range(150)) == (
                prior['counts'][str(cap)][2])
        if reference:
            ref = original(valid)
            changes = {(int(rep),int(cap),FIELDS.index(k)):int(b)
                       for rep,cap,stage,k,a,b in prior['archived_cell_diff']}
            for (rep,cap,i),v in changes.items():
                ref[rep,cap][i] = v
            for (rep,cap),expected in ref.items():
                assert rows[valid,rep]['original']['counts'][CAPS.index(cap)]==expected
    return rows


def main(reference=False):
    a,b = read('311'), read('313')
    assert all(a[k]==b[k] for k in ('observation','design','source','engine','calls'))
    left,right = verify(a,'311',reference), verify(b,'313',reference)
    old = json.loads((HERE.parent/'QE10-001/win311.json').read_bytes())
    flipped = []
    total = 0
    for valid in (False,True):
        label = 'desk-valid' if valid else 'desk'
        delta = []
        for rep in range(150):
            l,r = left[valid,rep],right[valid,rep]
            for x,y in zip(l['arms'],r['arms']):
                assert all(x[k]==y[k] for k in ('errors','novel','coverage','plan'))
                assert all(x['values'][k]==y['values'][k] for k in METHODS[1:])
            if l['choices']['native']==r['choices']['native']:
                assert l['original']==r['original']
            else:
                assert l['alternatives']['fsum']==l['alternatives']['exact']==r['original']
                assert r['alternatives']['left']==l['original']
                assert l['arms'][0]['errors']==l['arms'][1]['errors']
                assert l['arms'][0]['values']['exact']==l['arms'][1]['values']['exact']
                flipped.append([valid,rep,l['arms'][0]['values']['exact']])
            for i,cap in enumerate(CAPS):
                for name,u,v in zip(FIELDS,r['original']['counts'][i],l['original']['counts'][i]):
                    if u!=v:
                        delta.append([str(rep),str(cap),'9',name,str(u),str(v)])
        assert delta == old[label]['archived_cell_diff']
        total += len(delta)
    assert total==20 and [f[:2] for f in flipped]==[[False,85],[True,120]]
    print('Two observed ties:',flipped)
    print('All 300 decision pairs and 20 changed cells match. Distinct decisions:',len(flipped))


if __name__=='__main__':
    if not __debug__ or sys.argv[1:] not in ([], ['--reference']):
        raise ValueError('python -I -B check.py [--reference]')
    main(bool(sys.argv[1:]))
