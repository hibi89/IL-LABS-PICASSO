import csv
import json
from itertools import chain
from pathlib import Path
import sys
from tests.qe_pilot import probes, secondary, broad
from tests.qe_reasons import FORMS
from quality_engine.logic import LogicModel, intervene, check_link

base=json.loads(Path(sys.argv[1]).read_bytes())
prior=json.loads(Path(sys.argv[2]).read_bytes())
data={x['case_id']:x for x in base}
folds={k:i%5 for i,k in enumerate(sorted(data))}
models=[LogicModel([v for k,v in data.items() if folds[k]!=j]) for j in range(5)]
out=Path('review/qe')
with (out/'logic.csv').open('w',newline='') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow('case group fault grader paired before after old_alert new_alert signals'.split())
    def measure(x,k,fault=False,a='',u=''):
        i=x['case_id']
        model=models[folds[i]]
        clean=model.inspect(data[i])
        res=model.inspect(x)
        def changes(key):
            return set(res[key])-(set(clean[key]) if fault else set())
        w.writerow([i,k,int(fault),a,u,int(bool(changes('stage3'))),int(bool(changes('alerts'))),
                    int(bool(res['stage3'])),int(bool(res['alerts'])),'|'.join(sorted(changes('alerts')))])
    for i,x in data.items():
        measure(x,'clean')
        measure(dict(x,reason=x['reason'].rstrip('.')),'no_period')
        measure(dict(x,reason=FORMS[i][1]),'alternative')
        for group,value in [('swap',next(y['reason'] for y in base if y['status']!=x['status'])),
                            ('negation',x['reason']+' 단, 위 판단은 틀렸습니다.'),
                            ('unrelated','따뜻한 봄날에는 정원에서 꽃을 감상할 수 있습니다.')]:
            measure(dict(x,reason=value),group,True)
        alt=next((y for y in base if y['status']==x['status'] and y['reason']!=x['reason']),None)
        if alt:
            measure(dict(x,reason=alt['reason']),'same_status',True)
    for key,x in data.items():
        measure(dict(x,reason=x['reason']+' 담당자가 요청을 승인했습니다. 담당자가 요청을 승인하지 않았습니다.'),'polarity',True)
        measure(dict(x,reason=x['reason']+' 담당자가 2026-01-03에 자료를 접수했기 때문에 직원이 2026-01-02에 자료를 확인했습니다.'),'late_cause',True)
    for (k,changed,fault),p in zip(chain(probes(base),secondary(base),broad(base)),prior,strict=True):
        assert (k,fault)==(p['name'],p['defect'])
        if fault:
            x,=[x for x in changed if x!=data[x['case_id']]]
            measure(x,'core_'+(k[4:] if k.startswith('Q') else k),True,int(p['old_detected']),int(p['final']))
    # Exhaust all distinct source phrasings. A transplant can still be valid;
    # this is a stress test, not a gold label for factual correctness.
    for i,x in data.items():
        seen=set()
        for y in base:
            if y['reason']==x['reason'] or y['reason'] in seen:
                continue
            seen.add(y['reason'])
            kind='matrix_same' if x['status']==y['status'] else 'matrix_other'
            measure(dict(x,reason=y['reason']),kind+'_'+y['case_id'],True)
    # Additional normal and adverse paraphrases, never passed into training.
    for key,normal,adverse in [
            ('Q01','열람 권한 안에서 유효한 승인 자료를 찾았습니다.','현재 열람 범위에서 적용되는 승인 근거가 없습니다.'),
            ('Q05','주어진 조건에 맞는 자료를 찾지 못했습니다.','선택한 조건에서 확인 가능한 근거가 있습니다.'),
            ('Q06','번호가 달라졌고 조문의 내용도 수정됐습니다.','번호만 바뀌고 본문은 그대로입니다.'),
            ('Q08','조문은 그대로이고 번호만 달라졌습니다.','번호는 같고 내용이 바뀌었습니다.'),
            ('Q15','일치하는 값에 대한 승인 내역을 전부 보여 줍니다.','같은 값의 승인 근거 중 하나만 표시합니다.'),
            ('Q30','내용과 번호 모두 그대로입니다. 두 자료를 살펴보세요.','번호와 내용이 다릅니다. 선택한 양쪽 근거를 확인하세요.')]:
        measure(dict(data[key],reason=normal),'extra_normal')
        measure(dict(data[key],reason=adverse),'extra_adverse',True)

with (out/'logic.csv').open() as f:
    header,*records=list(csv.reader(f))
for file,part in [('logic.csv',[r for r in records if not r[1].startswith('matrix')]),
                  ('logic_pairs.csv',[r for r in records if r[1].startswith('matrix')])]:
    with (out/file).open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerows([header,*part])

import tempfile
from tests.qe_pilot import HTTP, test_roster, FIX, bundle, read
with tempfile.TemporaryDirectory() as tmp:
    api=HTTP(Path(tmp)/'local',test_roster(FIX)).setup()
    api.publish(bundle(FIX))
    source=read('queries.csv')[0]
    trials=[]
    for day in ['2026-11-29','2026-12-01','2027-01-01']:
        trial=intervene(api.search,source,dict(source,d1=day))
        trial.update(baseline=source['d1'],variant=day,checks={k:check_link(trial,'d1',k)
                     for k in ['status','reason','before_ids']})
        trials.append(trial)
    (out/'intervention.json').write_text(json.dumps(trials,indent=2)+'\n')

# Record coverage separately from correctness. A sentence may omit any slot.
from quality_engine.logic import analyze, paired_claims
examples={r['reason']:r for r in base}
frames=[]
for reason,r in examples.items():
    info=analyze(reason)
    frames.append(dict(case=r['case_id'],**info,checks=paired_claims(r,reason)))
(out/'events.json').write_text(json.dumps(frames,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
