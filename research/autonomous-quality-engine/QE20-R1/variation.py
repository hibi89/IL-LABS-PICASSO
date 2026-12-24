"""Explain differences between two *new* local sessions. Keep historical mismatches."""
from collections import Counter
import json
from pathlib import Path
import sys
from time import perf_counter, process_time

from fixtures import fixture
from quality_engine.campaign import engine_id
from quality_engine.contracts import digest
from quality_engine.interactions import collect
from regression import ENGINE,TARGETS,tree

FIELDS = {'/approval/at','/approval/id','/approval/org','/proof'}


def difference(a,b,path=''):
    if type(a)!=type(b):
        return {path}
    if isinstance(a,dict):
        if set(a)!=set(b):
            return {path}
        return set().union(*(difference(a[k],b[k],path+'/'+k) for k in a))
    if isinstance(a,list):
        if len(a)!=len(b):
            return {path}
        return set().union(*(difference(x,y,path+'[]') for x,y in zip(a,b)))
    return set() if digest(a)==digest(b) else {path}


def current(name):
    with fixture(name,'.') as ((group,fn,rows),):
        t,c = perf_counter(),process_time()
        blocks,calls = collect(fn,rows,count=20,seed=612)
        wall,cpu = perf_counter()-t,process_time()-c
        assert group=='search' and calls==1320
        return blocks,dict(calls=calls,seconds=wall,cpu=cpu,evidence=digest(blocks))


def main(name,path):
    assert engine_id()==ENGINE and name in ('pilot','pilot-now')
    snapshot = tree(TARGETS[name])
    a,one = current(name)
    b,two = current(name)
    assert tree(TARGETS[name])==snapshot
    counts = Counter()
    differing = outside = 0
    for x,y in zip(a,b,strict=True):
        assert {k:x[k] for k in x if k!='values'}=={k:y[k] for k in y if k!='values'}
        for u,v in zip(x['values'],y['values'],strict=True):
            fields = difference(u,v)
            differing += int(bool(fields))
            outside += int(bool(fields-FIELDS))
            counts.update(fields & FIELDS)
    result = dict(name=name,engine=ENGINE,source=snapshot[0],unchanged=True,
                  first=one,second=two,rows=1280,different=differing,
                  known=dict(counts),other=outside)
    with path.open('x',encoding='utf8') as f:
        json.dump(result,f,indent=2,sort_keys=True)
    print(name,differing,counts,outside,flush=True)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('use assertions')
    main(sys.argv[1],Path(sys.argv[2]))
