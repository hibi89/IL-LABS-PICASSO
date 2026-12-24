"""Run the engine against an isolated synthetic instance using the actual search handler."""
import json
import tempfile
from pathlib import Path
from tests.qe_pilot import HTTP, test_roster, FIX, bundle, read
from quality_engine.explore import Rejected
from quality_engine.interactions import collect
from quality_engine.adaptive import adaptive, schedule, signature
from tests.adaptive_compare import aggregate


groups={}
live={}
extended={}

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


    sample=adaptive(execute,seeds,count=20,dimension=6,seed=612)
    live[name]=sample
    extended[name]=adaptive(execute,seeds,count=20,dimension=6,seed=612,budget=len(seeds)+32*20)
    assert extended[name]['trace'][:sample['budget']]==sample['trace']
    print(name,sample['calls'],sample['allocation'],sample['hits'],flush=True)
    groups[name],calls=collect(execute,seeds,count=20,dimension=6,seed=612)
    print('reference',calls,flush=True)
    def replay(i,m):
        b=groups[name][i]
        return b['status'][m],b['alerts'][m],signature(b['values'][m])
    for observed in [sample,extended[name]]:
        replayed=schedule(replay,len(groups[name]),6,observed['budget'],612)
        assert observed['trace']==replayed['trace'] and observed['hits']==replayed['hits']
(out/'seven_extended.json').write_text(json.dumps(extended,ensure_ascii=False)+'\n',encoding='utf8')
(out/'seven_live.json').write_text(json.dumps(live,ensure_ascii=False)+'\n',encoding='utf8')
aggregate(groups,out)
