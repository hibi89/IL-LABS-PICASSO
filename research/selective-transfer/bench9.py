from worknova_desk.core import Desk, DeskError
from worknova_desk import core
from quality_engine.transfer import prior, transfer
from quality_engine.adaptive import adaptive, schedule, signature
from quality_engine.interactions import collect, point, invoke, witnesses, subsets
from quality_engine.explore import Rejected
from pathlib import Path
from random import Random
from time import perf_counter
from statistics import median
from collections import Counter
import json, hashlib, inspect, textwrap, csv

raw=Path('wd/frozen.json').read_bytes()
assert hashlib.sha256(raw).hexdigest()=='46ce4cfa62f916a4d0d7605ae1e4fa227001e45c3f1230ce02da9d18b25ae35d'
profiles=json.loads(raw)
weights=[{},prior(profiles,6)]
n=20
rows=[dict(q1=i%5+1,p1=101+17*i,q2=1+i%4,p2=503+i*31,q3=i%3+1,p3=71+i*13,tax=bool(i%2)) for i in range(n)]
def adapter(fn):
    def run(i,r):
        items=[dict(description=str(j),quantity=r[f'q{j}'],unit_krw=r[f'p{j}']) for j in range(1,4)]
        try:
            lines,total,tax=fn(items,r['tax'])
        except DeskError:
            raise Rejected
        return dict(subtotal=total,vat=tax,**{f'line{j}':x['line_total_krw'] for j,x in enumerate(lines)})
    return run
run=adapter(Desk._priced_items)
from quality_engine.selective import screen,selective
from bidax.core import validate_notice,evaluate,KST
from datetime import datetime
from multiprocessing import Pool
import sys
source=Path('wd/shapes.json').read_bytes()
assert hashlib.sha256(source).hexdigest()=='faf4562a8f0ed42280893be5d9208b8ed1766547cd621bdf2c14eea063f0a559'
products=json.loads(source)
assert [[r['history'] for r in p] for p in products]==profiles
name=sys.argv[1]
valid='--valid' in sys.argv
label=name+('-valid' if valid else '')
assert name in ('desk','bid')
if name=='bid':
    rows=[dict(region=['서울','부산','전국'][i%3], area=['서울','부산'][i%2],
               code=['A','B','C'][i%3],license=['B','C'][i%2],minimum=100+i,
               maximum=98+i+i%6,expiry=f'2026-12-{20+i%10:02}') for i in range(n)]
    def run(i,r):
        try:
            notice=validate_notice(dict(notice_no='sample',revision='01',title='synthetic',
                  issuer='test',category='goods',deadline='2026-12-27T12:00:00+09:00',
                  source_url='https://www.g2b.go.kr/',regions=[r['region']],license_codes=[r['code']],
                  required_documents=['doc'],budget_min_krw=r['minimum']))
            company=dict(company='demo',regions=[r['area']],license_codes=[r['license']],
                         documents={'doc':r['expiry']},max_budget_krw=r['maximum'])
            return evaluate(notice,company,datetime(2026,12,24,12,tzinfo=KST))
        except ValueError as err:
            raise Rejected from err
live={}
times={v:[] for v in (7,8,9)}
for rep in range(12):
    for k in range(3):
        v=7+(rep+k)%3
        start=perf_counter()
        fn,args={7:(adaptive,()),8:(transfer,(profiles,)),9:(selective,(products,))}[v]
        r=fn(run,rows,*args,count=n,seed=812)
        times[v].append((perf_counter()-start)*1000)
        live[v]=r
cubes,calls=collect(run,rows,count=n,seed=812)
observed=[[(s,f,signature(y)) for s,f,y in zip(b['status'],b['alerts'],b['values'])] for b in cubes]
designs=[dict(changes=b['changes']) for b in cubes]
print(name,'full',calls,Counter(s for b in cubes for s in b['status']),sum(bool(f) for b in cubes for f in b['alerts']))
for v,r in live.items():
    print(v,r['calls'],median(times[v]),Counter(x[3] for x in r['trace']),len(r['hits']),r.get('decision'))
Path(f'wd/{label}-live.json').write_text(json.dumps({v:dict(times_ms=times[v],allocation=r['allocation'],trace=r['trace'],decision=r.get('decision')) for v,r in live.items()}))
def trial(rep):
    seed=812+n*rep
    rng=Random(807001+rep)
    bugs=[]
    for i in range(n):
        width,on=((3,3),(3,2),(4,2),(6,3))[(rep+i)%4]
        for _ in range(10000):
            axes=rng.sample(range(6),width)
            mask,target=sum(1<<j for j in axes),sum(1<<j for j in axes[:on])
            if not valid or any(m&mask==target and observed[i][m][0]=='ok' for m in range(64)):
                bugs.append((mask,target))
                break
        else:
            # No feasible assignment of this stratum for the block.
            bugs.append((0,1))
    def real(i,m):
        return observed[i][m]
    def fault(i,m):
        mask,target=bugs[i]
        return ('error:Simulated',['error:Simulated'],()) if m&mask==target and (not valid or real(i,m)[0]=='ok') else real(i,m)
    out=[]
    for v in (7,8,9):
        def policy(cb):
            if v==9:
                return screen(cb,designs,6,n*32,seed,products)
            return schedule(cb,n,6,n*32,seed,bias=weights[v-7])
        if not rep:
            assert policy(real)['trace'][:23*n]==live[v]['trace']
        sim=policy(fault)
        decision=sim.get('decision',{})
        for cap in (8,16,23,32):
            got={i for i,m,a,s,f in sim['trace'][:n*cap] if s=='error:Simulated'}
            out.append([rep,cap,v,len(got),int(decision.get('applied',False)),decision.get('pilot_calls',0),*[sum((rep+i)%4==k for i in got) for k in range(4)],sum(m!=0 for m,t in bugs)])
    return out
if __name__=='__main__':
    with Pool(4) as pool:
        result=pool.map(trial,range(150))
    out=sum(result,[])
    with open(f'wd/{label}-rounds.csv','w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('repeat cap stage simulated applied pilot positive3 mixed3 mixed4 exact6 feasible'.split())
        w.writerows(out)
    for cap in (8,16,23,32):
        for v in (7,8,9):
            print(cap,v,[sum(x) for x in zip(*(r[3:] for r in out if r[1:3]==[cap,v]))])
