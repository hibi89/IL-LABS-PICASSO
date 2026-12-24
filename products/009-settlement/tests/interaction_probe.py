"""Feed one ledger row and the cutoff through the real local reconciliation path."""
import csv
import io
import json
from pathlib import Path
import test_rules as tr
from quality_engine.explore import Rejected
from quality_engine.interactions import collect,search

from interaction_report import check,compare
groups={}
live={}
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
    live[name]={}
    for method in ('pairwise','rotation','layered'):
        sample=search(execute,seeds,method=method,budget=23 if method=='layered' else 16,count=12,dimension=6,seed=612)
        live[name][method]=dict(calls=sample['calls'],
            hits=[dict(block=j,**h) for j,r in enumerate(sample['blocks']) for h in r['hits']],
            interactions=sum(len(r['interactions']) for r in sample['blocks']))
    report,calls=collect(execute,seeds,count=12,dimension=6,seed=612)
    print(name,calls,flush=True)
    groups[name]=(report,check(execute,seeds,report))
(out/'six_live.json').write_text(json.dumps(live,indent=1)+'\n')
compare(out,groups)
