"""Private data preparation. Run from the isolated workspace root only."""
from collections import Counter
import json
from time import perf_counter, process_time
import sys
from pathlib import Path
from fixtures import fixture
from quality_engine.interactions import collect
from quality_engine.adaptive import signature
from quality_engine.contracts import digest


def prepare(name, dest):
    with fixture(name, '.') as groups:
        for group, run, rows in groups:
            seed = 612 if name.startswith(('md','pilot')) else 812
            count = 12 if name.startswith('md') else 20
            path = Path(dest)/(name+'-'+group+'.json')
            start = perf_counter()
            cpu = process_time()
            cubes, calls = collect(run,rows,count=count,seed=seed)
            data = dict(name=name, group=group, design_seed=seed, training=len(rows),
                        designs=[dict(index=b['index'],changes=b['changes']) for b in cubes],
                        observed=[[(s,f,signature(y)) for s,f,y in zip(b['status'],b['alerts'],b['values'])]
                                  for b in cubes])
            with path.open('x',encoding='utf8') as stream:
                json.dump(data,stream,ensure_ascii=False)
            stats = dict(name=name,group=group,blocks=len(cubes),seed=seed,calls=calls,
                         seconds=perf_counter()-start,cpu=process_time()-cpu,
                         outcomes=dict(Counter(s for b in cubes for s in b['status'])),
                         flagged=sum(bool(f) for b in cubes for f in b['alerts']),
                         identity=digest([rows,[[b['index'],list(b['changes'].items())] for b in cubes]]),
                         evidence=digest(cubes),axes=[list(b['changes']) for b in cubes])
            print(json.dumps(stats,ensure_ascii=False),flush=True)


if __name__ == '__main__':
    prepare(*sys.argv[1:])
