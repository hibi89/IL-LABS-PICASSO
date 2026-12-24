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
live={}
times={7:[],8:[]}
for rep in range(10):
    for v in ([7,8] if rep%2==0 else [8,7]):
        start=perf_counter()
        r=(adaptive(run,rows,count=n,seed=812) if v==7 else transfer(run,rows,profiles,count=n,seed=812))
        times[v].append((perf_counter()-start)*1000)
        live[v]=r
cubes,calls=collect(run,rows,count=n,seed=812)
observed=[[(s,f,signature(y)) for s,f,y in zip(b['status'],b['alerts'],b['values'])] for b in cubes]
refs=[{w['mask'] for w in witnesses(b)} for b in cubes]
print('full',calls,Counter(s for b in cubes for s in b['status']),sum(map(len,refs)),sum(bool(f) for b in cubes for f in b['alerts']))
for v,r in live.items():
    print(v,r['calls'],median(times[v]),r['allocation'],Counter(x[3] for x in r['trace']),len(r['hits']))
# One edit per copy in memory. Differential oracle restricted to the experiment.
source=textwrap.dedent(inspect.getsource(Desk._priced_items)).split('def _priced_items')[1]
edits=[('qty * unit','qty '+op+' unit') for op in ['+','-','//']]+[('subtotal +=','subtotal -='),('if taxable','if not taxable'),('> 10**12','>= 10**12'),('> 10**12','> 10**5')]+[('+ 5)',f'+ {x})') for x in (0,3,4,6,7,10)]+[('// 10 ',f'// {x} ') for x in (9,11)]
kills={}
for a,b in edits:
    assert source.count(a)==1
    ns=vars(core).copy()
    exec('def _priced_items'+source.replace(a,b),ns)
    fn=adapter(ns['_priced_items'])
    if any(invoke(fn,j,row)!=invoke(run,j,row) for j,row in enumerate(rows)):
        kills[b]='baseline'
        continue
    kills[b]={(j,m) for j,c in enumerate(cubes) for m in range(64)
              if invoke(fn,c['index'],point(rows[c['index']],c['changes'],m))!=(c['status'][m],c['values'][m])}
print('mutants',[(k,len(v) if isinstance(v,set) else v) for k,v in kills.items()])
out=[]
for rep in range(150):
    seed=812+n*rep
    rng=Random(807001+rep)
    bugs=[]
    for i in range(n):
        width,on=((3,3),(3,2),(4,2),(6,3))[(rep+i)%4]
        axes=rng.sample(range(6),width)
        bugs.append((sum(1<<j for j in axes),sum(1<<j for j in axes[:on])))
    def real(i,m):
        return observed[i][m]
    def fault(i,m):
        mask,target=bugs[i]
        return ('error:Simulated',['error:Simulated'],()) if m&mask==target else real(i,m)
    for v,bias in enumerate(weights,7):
        clean,sim=[schedule(cb,n,6,n*32,seed,bias=bias)['trace'] for cb in (real,fault)]
        if not rep:
            assert clean[:23*n]==live[v]['trace']
        for cap in [8,16,23,32]:
            tested={(i,m) for i,m,*_ in clean[:n*cap]}
            got={i for i,m,a,s,f in sim[:n*cap] if s=='error:Simulated'}
            verified=sum(all((j,u) in tested for u in subsets(m)) for j,ms in enumerate(refs) for m in ms)
            diff=sum(bool(tested&k) for k in kills.values() if isinstance(k,set))
            out.append([rep,cap,v,len(got),verified,diff,*[sum((rep+i)%4==k for i in got) for k in range(4)]])
with open('wd/rounds.csv','w') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow('repeat cap stage simulated interactions extra_mutants positive3 mixed3 mixed4 exact6'.split())
    w.writerows(out)
for cap in [8,16,23,32]:
    for v in [7,8]:
        print(cap,v,[sum(x) for x in zip(*(r[3:] for r in out if r[1:3]==[cap,v]))])
Path('wd/live.json').write_text(json.dumps({v:dict(times_ms=times[v],allocation=r['allocation'],trace=r['trace']) for v,r in live.items()}))
