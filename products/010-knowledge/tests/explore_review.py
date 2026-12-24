"""Re-execute alerts only. Capture returned decisions without volatile evidence values."""
import json
from pathlib import Path
import tempfile
from tests.qe_pilot import HTTP, test_roster, FIX, bundle, read

folder=Path('review/qe')
trials=json.loads((folder/'explore_search.json').read_bytes())['trials']
rows=read('queries.csv')
with tempfile.TemporaryDirectory() as tmp:
    api=HTTP(Path(tmp)/'local',test_roster(FIX)).setup()
    api.publish(bundle(FIX))
    results=[]
    for n,t in enumerate(trials):
        if not t['alerts']:
            continue
        x=rows[t['seed']]
        y={**x,t['field']:t['value']}
        def digest(row):
            r=api.search(row)
            return {k:r[k] for k in ['status','reason','before_ids','after_ids','label']}
        results.append(dict(index=n,case=x['case_id'],old=digest(x),new=digest(y)))
    (folder/'explore_review.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    for r in results:
        print(r['case'],r['old']==r['new'],r['new'])
    report=json.loads((folder/'explore_search.json').read_bytes())
    results=[]
    for edge in report['boundaries']:
        row=rows[edge['seed']]
        def check(value):
            return api.search({**row,edge['field']:value})[edge['output']]
        a,b=map(check,[edge['from_value'],edge['to_value']])
        assert a!=b
        results.append(dict(case=row['case_id'],**edge,left=a,right=b))
    (folder/'explore_boundaries.json').write_text(json.dumps(results,ensure_ascii=False,indent=1)+'\n',encoding='utf8')
