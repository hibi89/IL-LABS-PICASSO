"""Feed one ledger row and the cutoff through the real local reconciliation path."""
import csv
import io
import json
from pathlib import Path
import test_rules as tr
from quality_engine.explore import Rejected
from quality_engine.interactions import collect
from quality_engine.adaptive import adaptive, schedule, signature
from adaptive_compare import aggregate


groups={}
live={}
extended={}

out=tr.base.parent/'review/qe'
files=tr.files()
for ledger,(name,content) in files.items():
    records=list(csv.DictReader(io.StringIO(content.decode('utf-8-sig'))))
    seeds=[dict({k:v for k,v in r.items() if k!='row_id'},cut=tr.cut) for r in records]
    def execute(i,request):
        cut=request.pop('cut')
        stream=io.StringIO()
        writer=csv.DictWriter(stream,fieldnames=records[0].keys())
        writer.writeheader()
        ident=records[i]['row_id']
        writer.writerows(r if j!=i else dict(request,row_id=ident) for j,r in enumerate(records))
        fs={**files,ledger:(name,stream.getvalue().encode())}
        try:
            data=tr.reconcile(fs,cut)
        except ValueError as err:
            if '날짜' in str(err) or '십진수' in str(err) or '정밀도' in str(err):
                raise Rejected from err
            raise
        match=next((x for x in data['results'] if any(v['source']==ledger and v['row_id']==ident
                    for v in x['rows'])),{})
        return dict(match,total=data['total'])
    name=ledger


    sample=adaptive(execute,seeds,count=12,dimension=6,seed=612)
    live[name]=sample
    extended[name]=adaptive(execute,seeds,count=12,dimension=6,seed=612,budget=len(seeds)+32*12)
    assert extended[name]['trace'][:sample['budget']]==sample['trace']
    print(name,sample['calls'],sample['allocation'],sample['hits'],flush=True)
    groups[name],calls=collect(execute,seeds,count=12,dimension=6,seed=612)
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
