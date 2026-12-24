"""Paired post-hoc experiments. All CSVs are aggregates, no credentials or raw values."""
from concurrent.futures import ProcessPoolExecutor
import csv
from functools import lru_cache
import json
from pathlib import Path
import sys

from examples.paired import CORE, save, summarize, trial


@lru_cache(None)
def load(path):
    data = json.loads(Path(path).read_bytes())
    for block in data['observed']:
        for row in block:
            row[2] = tuple(map(tuple,row[2]))
    return data


def training(name):
    profiles = json.loads(Path('wd/shapes.json').read_bytes())
    return [(key,p) for key,p in zip(('md','pilot'),profiles) if name.split('-')[0]!=key]


def evaluate(pair):
    path, rep = pair
    data = load(path)
    sources = training(data['name'])
    modes = ['mixed']
    if any(row[0]=='rejected' for b in data['observed'] for row in b):
        modes.append('valid')
    def real(j,m):
        return data['observed'][j][m]
    out = []
    for mode in modes:
        for row in trial(rep,data['designs'],real,[p for key,p in sources],data['training'],
                         CORE,mode):
            out.append(dict(dataset=Path(path).stem,train='+'.join(k for k,p in sources),**row))
    return out


def main(cache, dest, workers):
    dest = Path(dest)
    dest.mkdir(exist_ok=False)
    paths = sorted(Path(cache).glob('*.json'))
    # Reassess current products even when their execution outputs agree with the baseline.
    with ProcessPoolExecutor(workers) as pool:
        for path in paths:
            data = []
            for r,chunk in enumerate(pool.map(evaluate,[(str(path),r) for r in range(150)])):
                data.extend(chunk)
                if r%25==24:
                    print(path.stem,r+1,flush=True)
            save(dest/(path.stem+'-pairs.csv'),data)
            save(dest/(path.stem+'-summary.csv'),summarize(data))


if __name__=='__main__':
    main(sys.argv[1],sys.argv[2],int(sys.argv[3]))
