"""Cross-family transfer, never optimize on the final target."""
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path
import sys
from examples.paired import trial,save,summarize
from quality_engine.allocation import allocate
from quality_engine.experience import remember,select
from quality_engine.experience import save as snapshot, load as restore
from quality_engine.contracts import digest
from replay import load

TRAINING = ('md-orders','pilot-search')


def learn(cache):
    result = []
    for item in TRAINING:
        data = load(cache/(item+'.json'))
        def observe(j,m):
            return data['observed'][j][m]
        n = len(data['designs'])
        history = allocate(observe,n,6,23*n,612)
        result.append(remember(data['name'],digest(data),0,data['designs'],
                               history['trace'],history['costs'],
                               summaries=[data['observed'][j][m][2] for j,m,*_ in history['trace']]))
    return result


@lru_cache(None)
def profiles(folder):
    return restore(folder/'frozen.json')


def evaluate(job):
    folder,path,r = job
    data = load(path)
    family = data['name'].split('-')[0]
    sources = profiles(folder)
    result = select(sources,family,1,data['designs'])
    assert all(row['family']!=digest(family) for row in result['sources'])
    def base(j,m):
        return data['observed'][j][m]
    return [dict(families=len(result['sources']),**v) for v in trial(
        r,data['designs'],base,result,data['training'],('11','18'),'mixed')]


def main(cache,folder,names):
    folder.mkdir(exist_ok=False)
    snapshot(folder/'frozen.json',learn(cache))
    with ProcessPoolExecutor(2) as pool:
        for name in names:
            path = cache/(name+'.json')
            rows = [x for batch in pool.map(evaluate,[(folder,path,i) for i in range(300,450)]) for x in batch]
            save(folder/(name+'-pairs.csv'),rows)
            save(folder/(name+'-summary.csv'),summarize(rows,'11'))
            data = load(path)
            info = select(profiles(folder),data['name'].split('-')[0],1,data['designs'])
            print(name, len(info['sources']), max(map(abs,info['bias'].values()),default=0),flush=True)


if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3:])
