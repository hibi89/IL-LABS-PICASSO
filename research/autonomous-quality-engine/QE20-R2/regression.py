"""Second compatibility pass. Same approved groups as QE20-R1. Run each approved data family in a fresh process."""
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter, process_time

from quality_engine.adaptive import signature
from quality_engine.campaign import engine_id
from quality_engine.contracts import digest
from quality_engine.interactions import collect
from fixtures import fixture
from replay import training
from live import peak
from examples.paired import policy

HERE = Path(__file__).resolve().parent
OLD = HERE.parent/'QE15-001'
ENGINE = '728e5dea2bb71f93e733a4966fd54f58716b65b1cc129bff9e449a7e1ad4c37b'
FAMILIES = ('md', 'md-now', 'pilot', 'pilot-now', 'desk', 'bid', 'onto')
TARGETS = {name: Path('source')/name for name in FAMILIES}
TARGETS.update(desk=Path('wd/worknova_desk'), bid=Path('wd/bidax'), onto=Path('source/onto-src'))


def tree(folder):
    content = {p.relative_to(folder).as_posix():sha256(p.read_bytes()).hexdigest()
               for p in folder.rglob('*') if p.is_file() and '__pycache__' not in p.parts}
    assert content
    return (digest(content),len(content))


def regress(name):
    assert name in FAMILIES and engine_id() == ENGINE
    snapshot = tree(TARGETS[name])
    arch = [json.loads(s) for s in (OLD/'reference.jsonl').read_bytes().splitlines()]
    with (OLD/'live'/(name+'.csv')).open(encoding='utf8',newline='') as stream:
        live = list(csv.DictReader(stream))
    output = []
    with fixture(name,'.') as groups:
        for group,fn,rows in groups:
            record, = [x for x in arch if (x['name'],x['group'])==(name,group)]
            t,c = perf_counter(),process_time()
            blocks,calls = collect(fn,rows,count=record['blocks'],seed=record['seed'])
            elapsed,cpu = perf_counter()-t,process_time()-c
            designs = [dict(index=b['index'],changes=b['changes']) for b in blocks]
            identity = digest([rows,[[b['index'],list(b['changes'].items())] for b in blocks]])
            assert identity == record['identity'] and calls == record['calls']
            assert [list(b['changes']) for b in blocks] == record['axes']
            observed = [[(s,f,signature(y)) for s,f,y in zip(b['status'],b['alerts'],b['values'])]
                        for b in blocks]
            def read(j,m):
                return observed[j][m]
            sources = training(name)
            assert all(k!=name.split('-')[0] for k,_ in sources)
            checks = []
            for method in ('7','8','9','10','11','15'):
                for budget in (180,340,480,660):
                    old, = [r for r in live if r['group']==group and r['method']==method
                            and int(r['budget'])==budget]
                    assert old['history']=='+'.join(k for k,_ in sources)
                    actual = policy(method,read,designs,6,budget-len(rows),812,[p for k,p in sources])
                    trace = actual['trace']
                    assert len(trace)+len(rows)==budget and len({(r[0],r[1]) for r in trace})==len(trace)
                    checks.append(dict(method=method,budget=budget,trace=digest(trace),
                                       match=digest(trace)==old['trace']))
            output.append(dict(name=name,group=group,engine=ENGINE,calls=calls,
                               source=snapshot[0],files=snapshot[1],identity=identity,evidence=digest(blocks),
                               full_match=record['evidence']==digest(blocks),
                               outcomes=dict(Counter(s for b in blocks for s in b['status'])),
                               flagged=sum(bool(f) for b in blocks for f in b['alerts']),
                               traces=checks,seconds=elapsed,cpu=cpu,peak_bytes=peak()))
    assert tree(TARGETS[name])==snapshot
    return output


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('use assertions')
    data = regress(sys.argv[1])
    with Path(sys.argv[2]).open('x',encoding='utf8') as f:
        json.dump(data,f,indent=2)
    for x in data:
        print(x['name'],x['group'],x['calls'],x['outcomes'],x['flagged'],x['full_match'],
              sum(t['match'] for t in x['traces']),flush=True)
