"""Run the engine against an isolated synthetic instance using the actual search handler."""
import json
import tempfile
from pathlib import Path
from tests.qe_pilot import HTTP, test_roster, FIX, bundle, read
from quality_engine.explore import explore, Rejected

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
    report=explore(execute,seeds,240)
    (out/'explore_search.json').write_text(json.dumps(report,ensure_ascii=False)+'\n',encoding='utf8')
    print('search',report['calls'])
