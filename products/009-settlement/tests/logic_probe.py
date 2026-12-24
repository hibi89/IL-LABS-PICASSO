from qe_transfer import tr, gold, key, rows, evidence, variants, run
from quality_engine.logic import LogicModel, intervene, check_link
import csv


results = list(run())
prior = {(k,i):(a,b,u,c) for k,i,a,b,u,c,*_ in results}
names = {key(evidence(e)): e['case_id'] for e in gold}
data = {names[key(rows(x))]: x for x in tr.reconcile(tr.files(),tr.cut)['results']}
folds = {k:i%5 for i,k in enumerate(sorted(data))}

models = [LogicModel([v for k,v in data.items() if folds[k]!=j]) for j in range(5)]
out = tr.base.parent / 'review/qe'
with (out/'logic.csv').open('w',newline='') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow('case group fault grader paired before after hybrid prose_columns'.split())
    for i,x in sorted(data.items()):
        model=models[folds[i]]
        clean=model.inspect(x)
        for k,d in [('clean',{}),*variants(x)]:
            fault=not k.startswith('control') and k!='clean'
            a,b,u,c=prior[k,i] if fault else (0,0,0,0)
            res=model.inspect(dict(x,**d))
            def hit(key):
                return int(bool(set(res[key])-(set(clean[key]) if fault else set())))
            w.writerow([i,k,int(fault),a,u,hit('stage3'),hit('alerts'),int(a or hit('alerts')),len(model.languages)])

import json

def execute(opts):
    fs=tr.edit('receipts','R1001',qty=opts['qty'])
    return tr.find(fs,'I1001')

trials=[]
for qty in ['55','61','65']:
    trial=intervene(execute,{'qty':'60'},{'qty':qty})
    trial.update(baseline='60',variant=qty,checks={k:check_link(trial,'qty',k) for k in ['decision','delta','P']})
    trials.append(trial)
(out/'intervention.json').write_text(json.dumps(trials,indent=2)+'\n')
