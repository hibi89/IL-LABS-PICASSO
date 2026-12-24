"""Recompute all trial contrasts. Does not read caches, products or services."""
import gzip
import json
from pathlib import Path
from statistics import mean
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from order_trial import DATASETS,HISTORY,SEEDS


def joint_checks(folder):
    from examples.domain_study import MODES,SCOPES,BUDGETS,rate,effect
    from examples.admission_study import METHODS,REFERENCES,summary
    from examples.check_studies import table,match
    source = json.loads((folder/'source.json').read_bytes())
    assert source['observed']==DATASETS and source['history']==HISTORY
    assert source['seeds']==[12200,12349] and source['sources']==['md','pilot']
    selected = {}
    cost = calls = total = 0
    for name in DATASETS:
        rows = list(table(folder/(name+'.csv.gz')))
        count = match(folder/(name+'-summary.csv'),summary(rows,SEEDS))
        for r in rows:
            total+=1
            calls+=int(r['paid'])
            cost+=int(r['initial'])
            selected[name,r['scope'],r['mode'],int(r['budget']),r['method'],int(r['rep'])]=rate(r)
        print(name,len(rows),count,flush=True)
        del rows
    print('trials',total,'calls',calls,'initial',cost)
    for scope in SCOPES:
        for mode in (*MODES,'pairMean'):
            modes = MODES[1:] if mode=='pairMean' else (mode,)
            for budget in BUDGETS:
                def score(method,rep):
                    return mean(selected[k,scope,m,budget,method,rep] for m in modes for k in DATASETS)
                by_method = {key:[score(key,i) for i in SEEDS] for key in METHODS}
                for method in METHODS:
                    d = {}
                    own = by_method[method]
                    for reference in REFERENCES:
                        pairs = [a-b for a,b in zip(own,by_method[reference],strict=True)]
                        d['vs_'+reference],d['half95_'+reference] = effect(pairs)
                    yield dict(scope=scope,mode=mode,method=method,budget=budget,n=len(SEEDS),
                               pct=round(mean(own),5),**d)


def pack(root,folder):
    from examples.paired import save
    folder.mkdir(exist_ok=False)
    (folder/'source.json').write_bytes((root/'source.json').read_bytes())
    for k in DATASETS:
        rows = (root/k/'pairs.csv').read_bytes()
        (folder/(k+'.csv.gz')).write_bytes(gzip.compress(rows,compresslevel=9,mtime=0))
        (folder/(k+'-summary.csv')).write_bytes((root/k/'summary.csv').read_bytes())
    save(folder/'combined.csv',joint_checks(folder))


def check(folder):
    from examples.check_studies import match
    print('joint rows',match(folder/'combined.csv',joint_checks(folder)))


if __name__=='__main__':
    if not __debug__ or len(sys.argv) not in (2,4):
        raise SystemExit('supply engine or engine and two measurement folders')
    sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
    if len(sys.argv)==4:
        pack(*(Path(k).resolve() for k in sys.argv[2:]))
    else:
        check(HERE/'results')
