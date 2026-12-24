"""Replay a new set of fault locations without importing or changing a product."""
from functools import partial
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'QE15-014'))
from empirical import DATASETS, HISTORY, inputs

SEEDS = range(12200,12350)


def case(name,root,rep):
    from examples.admission_study import evaluate
    return evaluate(rep,*inputs(root,name))


def run(engine,root,output):
    from examples.admission_study import summary
    from examples.domain_study import measure
    from quality_engine.campaign import engine_id
    assert Path.cwd()==root
    output.mkdir(exist_ok=False)
    for name in DATASETS:
        inputs(root,name)
    metadata = dict(engine=engine_id(),python=sys.version.split()[0],seeds=[SEEDS.start,SEEDS.stop-1],
                    history=HISTORY,sources=['md','pilot'],observed=DATASETS)
    with (output/'source.json').open('x',encoding='utf8',newline='\n') as f:
        print(json.dumps(metadata,indent=2),file=f)
    for name in DATASETS:
        measure(output/name,SEEDS,partial(case,name,root),workers=3,aggregate=summary)
        inputs.cache_clear()
        inputs(root,name)
        assert engine_id()==metadata['engine']


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit('run from observation root with engine, root and new folder')
    e,r,f = (Path(p).resolve() for p in sys.argv[1:])
    sys.path[:0] = [str(e),str(HERE.parent/'QE15-001')]
    run(e,r,f)
