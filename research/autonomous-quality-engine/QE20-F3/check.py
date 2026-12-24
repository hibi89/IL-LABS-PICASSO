"""Verify the deposited measurements without loading either target or planner."""
from collections import defaultdict
from csv import DictReader
import gzip
import json
from pathlib import Path
import statistics as st
import sys

HOME = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent
CAPS = (180,336,340,480,660)
MAIN = ('random','pairwise','rotation','7','8','9','10','11','projection','15','15-hull','15-cyclic','nearD','15-serial','18')
EXTRA = ('7','15-hull','15-cyclic','nearD','15-serial','18')
MODES = ('mixed','double','same','exact','sparsePair')
REPS = set(range(1650,1800))


def csv(name):
    p = HOME/(name+'.csv')
    if p.exists():
        stream = p.open('rt',encoding='utf8',newline='')
    else:
        stream = gzip.open(p.with_suffix('.csv.gz'),'rt',encoding='utf8',newline='')
    with stream:
        return list(DictReader(stream))


def read(name):
    return json.loads((HOME/(name+'.json')).read_bytes())


def compare(a,b):
    assert a.keys()==b.keys()
    diff = [100*int(x['found'])/int(x['total'])-100*int(b[i]['found'])/int(b[i]['total'])
            for i,x in a.items()]
    return round(st.mean(diff),3),round(1.96*st.stdev(diff)/len(diff)**.5,3)


def verify_campaigns(facts):
    source = csv('oracle')
    assert len(source)==len({(t['block'],t['mask']) for t in source})==1280
    assert all(t['observed']==t['expected'] and t['flag']=='0' and not t['violations'] for t in source)
    assert {int(t['block']) for t in source}==set(range(20))
    assert {int(t['mask']) for t in source}==set(range(64))
    proof = read('campaigns')
    assert set(proof)=={'original','blind','binary','partial','full'}
    assert len({x['order'] for x in proof.values()})==1
    assert len({x['observations'] for k,x in proof.items() if k!='original'})==1
    for name,p in proof.items():
        for checkpoint in ('pause','verified'):
            assert p[checkpoint]['consistency']=='VERIFIED' and p[checkpoint]['plan_id']==p['plan_id']
        assert p['pause']['calls']==32 and p['unchanged'] and p['not_run']==p['flags']==0
        assert p['verified']['evidence_id']==p['evidence_id'] and p['verified']['state']==p['status']
        assert p['verified']['calls']==p['costs']['calls']==sum(p['costs']['phases'].values())
        if name=='original':
            assert p['counts']=={'PASS':64} and p['status']=='OBSERVED_PASS'
            continue
        assert p['status']=='HOLD'
        if name=='blind':
            assert p['counts']=={'UNASSESSED':64} and p['minimum'] is None
            continue
        assert p['counts']=={'PASS':40,'FAIL':24} and p['minimum']['reason']=='reproduced'
        if name=='binary':
            assert p['minimum']['changes']==['inclusive'] and not p['additional_minima']
            continue
        minima = [p['minimum']]+p['additional_minima']
        assert p['rule_counts']=={'boundary':16,'lettercase':16} and p['both']==8
        assert {r['rule_id']:r['changes'] for r in minima}=={'boundary':['inclusive'],'lettercase':['upper']}
        assert all(r['minimality']=='smallest_within_changes' and r['reason']=='reproduced' for r in minima)
        repair = p['repair']
        assert repair['status']==('VERIFIED_CANDIDATE' if name=='full' else 'HOLD')
        assert (repair['after']==facts['source'])==(name=='full')
        assert repair['unchanged'] and repair['integrity'] and not repair['merged']
        assert repair['link']['verified'] and repair['link']['rule_id']=='boundary'
        assert repair['calls']==p['checks']==28 and p['costs']['calls']==106
        assert repair['impact']['status']=='PARTIAL' and len(repair['observations'])==4
        for k,run in enumerate(repair['observations']):
            bad = ['equal','case','joint'] if k%2==0 else (['case','joint'] if name=='partial' else [])
            assert len(run)==7 and [r['id'] for r in run if r['status']!='PASS']==bad
    assert proof['partial']['repair']['suite_id']==proof['full']['repair']['suite_id']
    print('5 campaigns, original and blind controls, two minima, partial HOLD, full verified')


def main():
    facts = read('summary')
    assert facts['tested']==facts['exact']==1280 and facts['calls']==1300 and not facts['alerts']
    assert facts['history']=={'sources':[],'bias':{}}
    verify_campaigns(facts)
    direct = csv('live')
    assert len(direct)==len({(r['method'],r['budget'],r['rep']) for r in direct})==225
    assert sum(int(r['calls']) for r in direct)==3*len(MAIN)*sum(CAPS)
    assert all(r['calls']==r['budget'] and r['matched']=='1' and r['warnings']=='0' for r in direct)
    for arm in MAIN:
        for b in CAPS:
            live = [r for r in direct if r['method']==arm and int(r['budget'])==b]
            assert {int(r['rep']) for r in live}=={0,1,2} and len({r['trace'] for r in live})==1
            if arm in ('7','15-hull','15-cyclic','nearD','15-serial') and b in (336,480,660):
                print('direct',arm,b,*[round(st.median(float(r[k]) for r in live),3) for k in
                      ('ms','cpu_ms','callback_ms','init_ms')])
    print('direct total',sum(int(r['calls']) for r in direct),
          'peaks',max(int(r['peak_bytes']) for r in direct))
    raw = csv('pairs')
    results = defaultdict(dict)
    for r in raw:
        key = (r['mode'],r['method'],int(r['budget']))
        rep = int(r['rep'])
        assert rep not in results[key] and r['d']=='6' and r['feasible']==r['total']
        assert int(r['total'])==(40 if r['mode'] in ('same','double') else 8 if r['mode']=='sparsePair' else 20)
        assert sum(int(r[k]) for k in ('positive3','mixed3','mixed4','exact'))==int(r['found'])
        assert 0<=int(r['found'])<=int(r['total'])
        for k,pct in [('at80',80),('at95',95),('first',1)]:
            assert bool(r[k])==(int(r['found'])*100>=pct*int(r['total']))
            if r[k]:
                assert 20<int(r[k])<=key[-1]
        results[key][rep] = r
    cells = csv('summary')
    assert len(raw)==29250 and len(cells)==len(results)==195
    assert len({(r['mode'],r['method'],r['budget']) for r in cells})==195
    for r in cells:
        mode,arm,b = r['mode'],r['method'],int(r['budget'])
        assert mode in MODES and arm in (MAIN if mode=='mixed' else EXTRA) and b in CAPS
        group = results[mode,arm,b]
        assert group.keys()==REPS
        for k in ('found','total','feasible'):
            assert sum(int(t[k]) for t in group.values())==int(r[k])
        assert float(r['pct'])==round(100*int(r['found'])/int(r['total']),3)
        assert compare(group,results[mode,'7',b])==(float(r['delta']),float(r['half95']))
        for pct in (80,95):
            assert sum(bool(t['at'+str(pct)]) for t in group.values())==int(r['reached'+str(pct)])
        if b in (336,480,660) and arm in ('7','15-hull','15-cyclic','nearD','15-serial'):
            print(mode,b,arm,r['pct'],r['delta'],r['half95'],r['reached95'],compare(group,results[mode,'15-hull',b]),
                  compare(group,results[mode,'7',480]) if b==336 else '')
    for b in CAPS:
        assert all(all(r[k]==results['mixed','11',b][rep][k] for k in r if k not in
                   ('method','cpu_ms','replay_ms')) for rep,r in results['mixed','18',b].items())
    print('OK, 29250 rows, 195 cells, 225 direct runs. Held-out status is independent of release.')


if __name__=='__main__':
    main()
