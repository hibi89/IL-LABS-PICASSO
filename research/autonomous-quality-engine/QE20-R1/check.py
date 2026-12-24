"""Verify the deposited compatibility summaries without loading trusted product code."""
from collections import Counter
import csv
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
RAW = BASE/'measurements'
OLD = BASE.parent/'QE15-001'
ENGINE = 'bada3ac8a7526be7631b0d22bea23f8472d8196ce31868155da572671d22c9ca'


def read(p):
    return json.loads(p.read_bytes())


def old_products():
    archived = [json.loads(s) for s in (OLD/'reference.jsonl').read_bytes().splitlines()]
    outcomes = Counter()
    matches = calls = flags = traces = 0
    for old in archived:
        name,group = old['name'],old['group']
        row, = (t for t in read(RAW/(name+'.json')) if t['group']==group)
        assert row['name']==name and row['engine']==ENGINE
        for key in ('identity','calls','outcomes','flagged'):
            assert row[key]==old[key]
        assert row['full_match']==(row['evidence']==old['evidence'])==(not name.startswith('pilot'))
        matches += row['full_match']
        calls += row['calls']
        flags += row['flagged']
        outcomes.update(row['outcomes'])
        with (OLD/'live'/(name+'.csv')).open(encoding='utf8',newline='') as f:
            saved = {(t['method'],int(t['budget'])):t['trace'] for t in csv.DictReader(f) if t['group']==group}
        assert len(row['traces'])==24
        assert {(t['method'],t['budget']) for t in row['traces']}=={
            (m,b) for m in ('7','8','9','10','11','15') for b in (180,340,480,660)}
        for t in row['traces']:
            assert t['match'] and saved[t['method'],t['budget']]==t['trace']
            traces += 1
    assert len(archived)==11 and matches==9 and traces==264 and calls==11306 and flags==10
    assert outcomes=={'ok':10336,'rejected':672}
    print('11 development groups, 11306 direct calls, 264 equal replays, 2 historical raw differences')
    for name in ('pilot','pilot-now'):
        drift = read(RAW/(name+'-fields.json'))
        assert drift['engine']==ENGINE and drift['name']==name and drift['unchanged']
        assert drift['source']==read(RAW/(name+'.json'))[0]['source']
        assert drift['first']['calls']==drift['second']['calls']==1320
        assert drift['first']['evidence']!=drift['second']['evidence']
        assert drift['rows']==1280 and drift['different']==167 and not drift['other']
        assert drift['known']=={k:167 for k in ('/approval/at','/approval/id','/approval/org','/proof')}
    print('Two fresh sessions per snapshot. 167 rows each differ only at four metadata paths')


def finals():
    total = runs = controls = added = 0
    for name in ('F1','F2','F3'):
        folder = BASE.parent/('QE20-'+name)
        data = read(RAW/(name+'.json'))
        old = read(folder/'summary.json')
        assert data['engine']==ENGINE and data['unchanged'] and data['full_match']
        assert data['calls']==old['calls']==1300 and data['tested']==old['exact']==1280
        assert data['source']==old['source']
        prior = {'mutation':read(folder/'repair.json')} if name=='F1' else read(folder/'campaigns.json')
        results = data['outcomes']
        assert set(results)==set(prior)|{k+'-all' for k,v in prior.items() if v['repair']}
        for k,t in results.items():
            base = k.removesuffix('-all')
            v = prior[base]
            assert t['verified']=='VERIFIED' and t['counts']==v['counts'] and t['status']==v['status']
            assert t['minima']==[[x.get('rule_id'),x['changes'],x['minimality']]
                                  for x in [v['minimum']]+v.get('additional_minima',[]) if x]
            assert t['phases']==v['costs']['phases']
            assert t['calls']==sum(t['phases'].values())+t['added']
            assert t['checks']==t['phases'].get('verification',0)+t['added']
            assert len(t['plan'])==len(t['evidence'])==64
            if k==base:
                assert t['calls']==v['costs']['calls'] and t['stops']==[32]
                controls += t['calls']
            else:
                assert all(t[col]==results[base][col] for col in ('order','observed','suite'))
                if base=='partial':
                    assert t['extra']=='NOT_RUN' and not t['added'] and t['stops']==[32]
                else:
                    assert t['extra']=='VERIFIED_OBSERVATIONS' and t['added']==256
                    assert t['stops']==[32,v['costs']['calls']+13]
            if 'order' in v:
                assert t['order']==v['order'] and t['observed']==v['observations']
            if v['repair']:
                assert t['fixed']==v['repair']['status'] and t['linked']
                assert t['suite']==v['repair']['suite_id']
            added += t['added']
            total += t['calls']
            runs += 1
    assert (runs,total,controls,added)==(12,1815,656,768)
    print('3840 source combinations, 12 campaigns, 1815 calls including 768 extra checks')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('use assertions')
    old_products()
    finals()
