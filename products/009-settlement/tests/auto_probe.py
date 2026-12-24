from qe_transfer import tr, gold, key, rows, evidence, variants, run
from quality_engine.discover import discover, audit
import csv
from dataclasses import asdict
import json

results = list(run())
prior = {(k,i):(a,b,u,c) for k,i,a,b,u,c,*_ in results}
names = {key(evidence(e)): e['case_id'] for e in gold}
data = {names[key(rows(x))]: x for x in tr.reconcile(tr.files(),tr.cut)['results']}
folds = {k:i%5 for i,k in enumerate(sorted(data))}
models = [discover([v for k,v in data.items() if folds[k]!=j]) for j in range(5)]
out = tr.base.parent / 'review/qe'
(out/'models.json').write_text(json.dumps([[asdict(r) for r in m] for m in models],indent=1)+'\n')
with (out/'auto.csv').open('w',newline='') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow('case fold group fault old paired manual checked alerts auto hybrid structural weak mapping'.split())
    for i,x in sorted(data.items()):
        j=folds[i]
        model=models[j]
        clean=set(audit(model,x)['alerts'])
        for k,d in [('clean',{}),*variants(x)]:
            fault=not k.startswith('control') and k!='clean'
            a,b,u,c=prior.get((k,i),(0,0,0,0))
            if fault:
                assert (k,i) in prior
            res=audit(model,dict(x,**d))
            alerts=set(res['alerts'])
            hit=bool(alerts-clean) if fault else bool(alerts)
            w.writerow([i,j,k,int(fault),a,u,c,res['checked'],'|'.join(map(str,sorted(alerts))),int(hit),int(hit or a),
                    *[int(bool(set(res[t]) - (clean if fault else set())))
                      for t in ('structural_alerts','weak_list_alerts','mapping_alerts')]])

# Separate data path: vary the first invoice via the product itself.
# Exclude that entire case from training, including its original output.
reference = discover([v for i,v in data.items() if i != 'P01'])
with (out/'extra.csv').open('w',newline='') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow(['qty','normal_alerts','remaining_change','offset_change'])
    for qty in range(75,100):
        fs=tr.edit('invoices','I1001',qty=str(qty),net=str(qty*24000),vat=str(qty*2400))
        x=tr.find(fs,'I1001')
        assert int(x['B'])==qty
        first=set(audit(reference,x)['alerts'])
        def flagged(**changes):
            return int(bool(set(audit(reference,dict(x,**changes))['alerts'])-first))
        w.writerow([qty,len(first),flagged(remaining=str(int(x['remaining'])+2)),
                    flagged(quantity=x['quantity']-7,price=x['price']+7)])

from auto_sensitivity import sensitivity
sensitivity(data, ((i,dict(x,**d),'fault') for i,x in data.items()
                   for k,d in variants(x) if not k.startswith('control')),out)
