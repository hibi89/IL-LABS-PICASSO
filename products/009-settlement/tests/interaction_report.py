"""Compare fixed-budget designs without reusing private output in the public engine."""
from quality_engine.interactions import benchmark,witnesses,minimal_signals,point,subsets,invoke
from pathlib import Path
import json
import csv

def check(run,rows,blocks):
    evidence=[]
    for b in blocks:
        i=b['index']
        replay=set()
        features=witnesses(b)
        flags=minimal_signals(b)
        for w in features+flags:
            replay.update(subsets(w['mask']))
        for m,signals in enumerate(b['alerts']):
            if signals:
                replay.add(m)
        for m in sorted(replay):
            s,y=invoke(run,i,point(rows[i],b['changes'],m))
            if s!=b['status'][m] or y!=b['values'][m]:
                raise ValueError('different outcome on repeat')
        evidence.append(dict(index=i,changes=list(b['changes'].items()),interactions=features,
                   alerts={m:v for m,v in enumerate(b['alerts']) if v},minimal=flags,
                   repeated=sorted(replay)))
    return evidence


def compare(out,groups):
    blocks=[b for name in sorted(groups) for b in groups[name][0]]
    details={name:g[1] for name,g in groups.items()}
    stats=benchmark(blocks,repeats=30,seed=612)
    (out/'six_witnesses.json').write_text(json.dumps(details,ensure_ascii=False,indent=1)+'\n',encoding='utf8')
    with (out/'six_efficiency.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,list(stats[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(stats)
    with (out/'six_points.csv').open('w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(['group','block','mask','status','alerts'])
        for name,(data,_) in sorted(groups.items()):
            for j,b in enumerate(data):
                for m,status in enumerate(b['status']):
                    writer.writerow([name,j,m,status,'|'.join(b['alerts'][m])])
