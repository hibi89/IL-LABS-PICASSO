"""Run the engine against an isolated synthetic instance using the actual search handler."""
import json
import tempfile
from pathlib import Path
from tests.qe_pilot import HTTP, test_roster, FIX, bundle, read
from quality_engine.explore import Rejected
from quality_engine.interactions import collect,search

from tests.interaction_report import check,compare
groups={}
live={}
out=Path('review/qe')
queries=read('queries.csv')
seeds=[{k:v for k,v in x.items() if k not in ('actor','case_id')} for x in queries]
with tempfile.TemporaryDirectory() as tmp:
    api=HTTP(Path(tmp)/'local',test_roster(FIX)).setup()
    api.publish(bundle(FIX))
    def execute(i,request):
        args={**queries[i],**request}
        api.as_user(args['actor'])
        status,data=api.post('search',args)
        if 400<=status<500:
            raise Rejected
        if status!=200:
            raise RuntimeError(status)
        return data
    name='search'
    live[name]={}
    for method in ('pairwise','rotation','layered'):
        sample=search(execute,seeds,method=method,budget=23 if method=='layered' else 16,count=20,dimension=6,seed=612)
        live[name][method]=dict(calls=sample['calls'],
            hits=[dict(block=j,**h) for j,r in enumerate(sample['blocks']) for h in r['hits']],
            interactions=sum(len(r['interactions']) for r in sample['blocks']))
    report,calls=collect(execute,seeds,count=20,dimension=6,seed=612)
    print(name,calls,flush=True)
    groups[name]=(report,check(execute,seeds,report))
(out/'six_live.json').write_text(json.dumps(live,indent=1)+'\n')
compare(out,groups)
