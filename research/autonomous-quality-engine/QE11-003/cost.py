"""Direct deterministic synthetic cases only. Retain no session or request data."""
import csv
from pathlib import Path
import sys
from time import perf_counter,process_time
from live import peak
from fixtures import fixture
from replay import load
from examples.paired import policy
from quality_engine.adaptive import adaptive
from quality_engine.contracts import digest


def measure(name,out):
    with fixture(name,'.') as groups,Path(out).open('x',encoding='utf8',newline='') as f:
        writer = None
        for group,fn,rows in groups:
            data = load(Path('cache1')/(name+'-'+group+'.json'))
            reference = None
            for rep in range(3):
                for method in (('15-hull','group-auto')[::1 if rep!=1 else -1]):
                    spent,values_seen = [],[]
                    def callback(i,x):
                        time = perf_counter()
                        value = None
                        try:
                            value = fn(i,x)
                            return value
                        finally:
                            spent.append(perf_counter()-time)
                            values_seen.append(value)
                    def choose(observe,designs,d,limit,key):
                        assert [list(b['changes'].items()) for b in designs]==[
                            list(b['changes'].items()) for b in data['designs']]
                        return policy(method,observe,designs,d,limit,812,[])
                    start,cpu = perf_counter(),process_time()
                    result = adaptive(callback,rows,len(data['designs']),6,
                                      data['design_seed'],480,_policy=choose)
                    wall,used = perf_counter()-start,process_time()-cpu
                    trace = result['trace']
                    assert len(set(t[:2] for t in trace))==len(trace)
                    assert len(spent)==result['calls']==480
                    assert all(not s.startswith('error:') for j,m,a,s,f2 in trace)
                    def observed(j,m):
                        return data['observed'][j][m]
                    assert policy(method,observed,data['designs'],6,480-len(rows),812,[])['trace']==trace
                    outputs = sorted((j,m,s,f2,digest(v)) for (j,m,arm,s,f2),v
                                     in zip(trace,values_seen[len(rows):],strict=True))
                    ids = digest([x[:2] for x in outputs])
                    signals = digest([x[:4] for x in outputs])
                    values = digest(outputs)
                    if reference is None:
                        reference = (ids,signals,values)
                    assert (ids,signals)==reference[:2]
                    row = dict(name=name,group=group,rep=rep,method=method,calls=len(spent),
                               train=len(rows),switches=sum(x[0]!=y[0] for x,y in zip(trace,trace[1:])),
                               wall_ms=round(1000*wall,3),cpu_ms=round(1000*used,3),
                               callback_ms=round(1000*sum(spent),3),peak_bytes=peak(),
                               exact_outputs=int(reference[2]==values),
                               inputs=ids,signals=signals,evidence=values)
                    if writer is None:
                        writer = csv.DictWriter(f,fieldnames=list(row),lineterminator='\n')
                        writer.writeheader()
                    writer.writerow(row)
                    f.flush()
                    print(group,rep,method,row['wall_ms'],row['exact_outputs'],flush=True)


if __name__=='__main__':
    measure(*sys.argv[1:])
