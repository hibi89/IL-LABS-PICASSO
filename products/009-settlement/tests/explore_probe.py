"""Feed one ledger row and the cutoff through the real local reconciliation path."""
import csv
import io
import json
from pathlib import Path
import test_rules as tr
from quality_engine.explore import explore, Rejected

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
    report=explore(execute,seeds,240)
    (out/('explore_'+ledger+'.json')).write_text(json.dumps(report,ensure_ascii=False)+'\n',encoding='utf8')
    print(ledger,report['calls'],flush=True)
