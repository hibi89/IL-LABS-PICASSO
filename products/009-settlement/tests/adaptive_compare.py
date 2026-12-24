from quality_engine.adaptive import schedule,signature,_orders,_patterns
from quality_engine.interactions import order,subsets,witnesses
from collections import Counter,defaultdict
from random import Random
from pathlib import Path
import json,csv

def aggregate(groups,out,repeats=30):
    stats=defaultdict(Counter)
    rounds=[]
    for group,cubes in sorted(groups.items()):
        n=len(cubes)
        refs=[{w['mask'] for w in witnesses(b)} for b in cubes]
        observations=[[(s,f,signature(y)) for s,f,y in zip(b['status'],b['alerts'],b['values'])] for b in cubes]
        flagged={i for i,b in enumerate(cubes) if any(b['alerts'])}
        assert all(s=='ok' for b in cubes for s in b['status'])
        def real(i,m):
            return observations[i][m]
        for rep in range(repeats):
            seed=5612+rep*n
            rng=Random(407001+rep)
            bugs=[]
            for i in range(n):
                # Balanced strata. One independent simulated exception per block.
                width,on=((3,3),(3,2),(4,2),(6,3))[(rep+i)%4]
                axes=rng.sample(range(6),width)
                bugs.append((sum(1<<j for j in axes),sum(1<<j for j in axes[:on])))
            def injected(i,m):
                mask,target=bugs[i]
                if m&mask==target:
                    return 'error:Simulated',('error:Simulated',),()
                return real(i,m)
            for method in ('pairwise','rotation','unrotated','layered','random','blind','adaptive'):
                if method=='adaptive':
                    clean=schedule(real,n,6,n*32,seed)['trace']
                    perturbed=schedule(injected,n,6,n*32,seed)['trace']
                elif method=='blind':
                    clean=perturbed=schedule(lambda i,m: ('ok',(),()),n,6,n*32,seed)['trace']
                else:
                    programs=[(_orders(6,seed+j)[method] if method!='random'
                               else order(6,method,seed+j,32)) for j in range(n)]
                    clean=perturbed=[(j,programs[j][k]) for k in range(32) for j in range(n)]
                chosen=[set() for _ in cubes]
                seen=[0]*n
                found=set()
                natural=set()
                start=0
                for budget in (8,16,23,32):
                    score=stats[budget,method]
                    for row in clean[start:n*budget]:
                        i,m=row[:2]
                        chosen[i].add(m)
                        seen[i]|=_patterns(6)[m]
                        if real(i,m)[1]:
                            natural.add(i)
                        if method=='adaptive':
                            score['arm_'+row[2]]+=1
                    for row in perturbed[start:n*budget]:
                        i,m=row[:2]
                        if injected(i,m)[0]=='error:Simulated':
                            found.add(i)
                    start=n*budget
                    rounds.append([group,rep,budget,method,len(found),n])
                    score['cases']+=n
                    score['detected']+=len(found)
                    score['signals']+=len(natural)
                    score['flagged']+=len(flagged)
                    for i,entry in enumerate(refs):
                        score['refs']+=len(entry)
                        score['verified']+=sum(set(subsets(m))<=chosen[i] for m in entry)
                        score['patterns']+=seen[i].bit_count()
                        name=['positive3','mixed3','mixed4','exact6'][(rep+i)%4]
                        score[name]+=i in found
                        score['total_'+name]+=1
    with (out/'seven_rounds.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['group','repeat','budget','method','found','total'])
        w.writerows(rounds)
    with (out/'seven_efficiency.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('budget method injected_found injected_total detection_pct positive3_pct mixed3_pct mixed4_pct exact6_pct interactions_pct warning_blocks_pct triples_pct'.split())
        for (budget,method),s in sorted(stats.items()):
            pct=lambda a,b:round(100*a/b,2) if b else None
            w.writerow([budget,method,s['detected'],s['cases'],pct(s['detected'],s['cases']),
                        *[pct(s[k],s['total_'+k]) for k in ['positive3','mixed3','mixed4','exact6']],
                        pct(s['verified'],s['refs']),pct(s['signals'],s['flagged']),pct(s['patterns'],160*s['cases'])])
