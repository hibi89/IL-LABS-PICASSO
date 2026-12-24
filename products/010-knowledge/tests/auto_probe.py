import csv
from dataclasses import asdict
from itertools import chain
import json
from pathlib import Path
import sys
from tests.qe_pilot import probes, secondary, broad
from tests.qe_reasons import FORMS
from quality_engine.discover import discover, audit

base=json.loads(Path(sys.argv[1]).read_bytes())
prior=json.loads(Path(sys.argv[2]).read_bytes())
data={x['case_id']:x for x in base}
folds={k:i%5 for i,k in enumerate(sorted(data))}
models=[discover([v for k,v in data.items() if folds[k]!=j]) for j in range(5)]
out=Path('review/qe')
(out/'models.json').write_text(json.dumps([[asdict(r) for r in m] for m in models],ensure_ascii=False,indent=1)+'\n',encoding='utf8')
with (out/'auto.csv').open('w',newline='') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow('case fold group fault old paired manual checked alerts auto hybrid structural weak mapping'.split())
    def measure(x,k,fault=False,a=False,u=False,c=False):
        i=x['case_id']
        j=folds[i]
        model=models[j]
        clean=set(audit(model,data[i])['alerts'])
        res=audit(model,x)
        alerts=set(res['alerts'])
        hit=bool(alerts-clean) if fault else bool(alerts)
        w.writerow([i,j,k,int(fault),int(a),int(u),int(c),res['checked'],'|'.join(map(str,sorted(alerts))),int(hit),int(hit or a),
                    *[int(bool(set(res[t]) - (clean if fault else set())))
                      for t in ('structural_alerts','weak_list_alerts','mapping_alerts')]])
    for i,x in data.items():
        measure(x,'clean')
        measure(dict(x,reason=FORMS[i][1]),'alternative')
    for (k,changed,fault),p in zip(chain(probes(base),secondary(base),broad(base)),prior,strict=True):
        assert (k,fault)==(p['name'],p['defect'])
        if fault:
            x,=[x for x in changed if x!=data[x['case_id']]]
            measure(x,k[4:] if k.startswith('Q') else k,True,p['old_detected'],p['final'],p['after'])

from tests.auto_sensitivity import sensitivity
def samples():
    for i,x in data.items():
        yield i,dict(x,reason=FORMS[i][1]),'alternative'
    for k,changed,fault in chain(probes(base),secondary(base),broad(base)):
        if fault:
            z=next(x for x in changed if x!=data[x['case_id']])
            yield z['case_id'],z,'fault'
sensitivity(data,samples(),out)
