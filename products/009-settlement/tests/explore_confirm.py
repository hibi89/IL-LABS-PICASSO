"""Independently replay adjacent values after exploration."""
import json
import csv
import io
import test_rules as tr

folder=tr.base.parent/'review/qe'
results=[]
for ledger in tr.files():
    report=json.loads((folder/f'explore_{ledger}.json').read_bytes())
    source=list(csv.DictReader(io.StringIO(tr.files()[ledger][1].decode('utf-8-sig'))))
    for edge in report['boundaries']:
        seed=source[edge['seed']]['row_id']
        def check(value):
            field=edge['field']
            fs=tr.files() if field=='cut' else tr.edit(ledger,seed,**{field:value})
            data=tr.reconcile(fs,value if field=='cut' else tr.cut)
            x=next((r for r in data['results'] if any(v['source']==ledger and v['row_id']==seed for v in r['rows'])),{})
            return x.get(edge['output'])
        a,b=map(check,[edge['from_value'],edge['to_value']])
        assert a!=b
        results.append(dict(ledger=ledger,row=seed,**edge,left=a,right=b))
(folder/'explore_boundaries.json').write_text(json.dumps(results,indent=1)+'\n')
