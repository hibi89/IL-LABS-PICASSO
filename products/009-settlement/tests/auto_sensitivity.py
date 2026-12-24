"""Split sensitivity only. Reuses the same fixtures and variants."""
from quality_engine.discover import discover, audit
from random import Random
from collections import defaultdict
import csv

def sensitivity(data, probes, out):
    samples=defaultdict(list)
    for i,x,kind in probes:
        samples[i].append((x,kind))
    with (out/'sensitivity.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['seed','new_alert','normal','alternative'])
        for seed in range(10):
            ids=sorted(data)
            Random(seed).shuffle(ids)
            counts=defaultdict(int)
            for j in range(5):
                test=set(ids[j::5])
                model=discover([data[i] for i in ids if i not in test])
                for i in test:
                    before=set(audit(model,data[i])['alerts'])
                    counts['normal']+=bool(before)
                    for x,kind in samples[i]:
                        found=set(audit(model,x)['alerts'])
                        counts[kind]+=bool(found-before if kind=='fault' else found)
            w.writerow([seed,counts['fault'],counts['normal'],counts['alternative']])
