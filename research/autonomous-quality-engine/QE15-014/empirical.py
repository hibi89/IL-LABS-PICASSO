"""Use frozen, read-only observation tables. Never pass eligibility tables to a planner."""
from functools import lru_cache, partial
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
DATASETS = {
    'desk':'3c3cdc7f6d50ecdacb5db2dc58bc50291db2308772fe70a84e5b2ae3467e17d7',
    'bid':'43306991f822a582d5b5e767009d01cdf4177ec4af35cc1d4bcc65cd7399a22a',
    'onto':'07307d2fdecfe5e388cebc4831ef1b3818c96574be6cc051235e38c5dcc0ccc3'}
HISTORY = 'faf4562a8f0ed42280893be5d9208b8ed1766547cd621bdf2c14eea063f0a559'
SEEDS = range(8100,8250)


@lru_cache(None)
def inputs(root,name):
    from replay import load,training
    table = root/'cache1'/(name+'-'+name+'.json')
    assert sha256(table.read_bytes()).hexdigest()==DATASETS[name]
    assert sha256((root/'wd/shapes.json').read_bytes()).hexdigest()==HISTORY
    data = load(table)
    assert data['name']==name and data['training']==20
    assert sum(v[0]=='rejected' for b in data['observed'] for v in b)=={
        'desk':416,'bid':96,'onto':160}[name]
    history = training(name)
    assert [k for k,v in history]==['md','pilot'] and all(k!=name for k,v in history)
    return data['designs'],data['observed'],[v for k,v in history]


def evaluate(name,root,rep):
    from examples.domain_study import evaluate
    return evaluate(rep,*inputs(root,name))


def main(engine,root,output,names):
    from quality_engine.campaign import engine_id
    from examples.domain_study import measure
    assert Path.cwd()==root and names and set(names)<=DATASETS.keys()
    output.mkdir(exist_ok=False)
    for name in names:
        inputs(root,name)
    result = dict(engine=engine_id(),python=sys.version.split()[0],seeds=[SEEDS.start,SEEDS.stop-1],
                  history=HISTORY,sources=['md','pilot'],observed={k:DATASETS[k] for k in names})
    with (output/'source.json').open('x',encoding='utf8',newline='\n') as f:
        print(json.dumps(result,indent=2),file=f)
    for name in names:
        measure(output/name,SEEDS,partial(evaluate,name,root),workers=3)
        inputs.cache_clear()
        inputs(root,name)
        assert engine_id()==result['engine']


if __name__=='__main__':
    if not __debug__ or len(sys.argv)<4:
        raise SystemExit('use engine, workspace and new output folder')
    engine,root,output = (Path(p).resolve() for p in sys.argv[1:4])
    sys.path[:0] = [str(engine),str(HERE.parent/'QE15-001')]
    main(engine,root,output,sys.argv[4:] or list(DATASETS))
