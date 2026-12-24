"""RuleLens R4, synthetic observations only. Run with python -m tests.qe_pilot OUT."""
import csv
import hashlib
import itertools
import json
import sys
import tempfile
import unicodedata
from copy import deepcopy
from pathlib import Path


from src.accept import HTTP, bundle, run, test_roster
from tests.score import grade
from quality_engine.plan import build
from quality_engine.evaluate import evaluate
from quality_engine.contracts import pretty
from quality_engine.report import render

FIX = Path('tests/public')
REV = '14f0d8e3108778757bf044edd59227829dbd37f9'


def read(name):
    with (FIX/name).open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def judge(expected, actual, part='comparison'):
    checks = [{'id':k,'part':part,'cases':[{'input':k,'expect':v}]} for k,v in expected.items()]
    plan = build({'schema':1,'project':'RuleLens010','checks':checks})
    obs = [{'id':job['id'],'value':actual[job['input']]} for job in plan.request()['jobs']]
    return evaluate(plan,dict(schema=1,project=plan.project,plan_id=plan.fingerprint,source='synthetic',
        runs=[dict(revision=REV,observations=obs)]),REV)


def target():
    originals = {x['id']:x for x in read('clauses.csv')}
    return dict(label='이동 · 문구 변경',reuse=['N1'],edges=[['T1','T2']],
                pairs=[['T1','T2','MOVED_EDITED']],values=['14','7'],
                text=[originals[k]['text'] for k in ['T1','T2']],
                highlight=[True,True],split=['X2','X3'],pending=['PENDING'])


def extract(rows):
    data={r['case_id']:r for r in rows}
    q=data['Q06']
    diff=(q['parts'] or [{}])[0].get('diff',{})
    def join(field):
        return [''.join(x for x,_ in side) for side in diff.get(field,[])]
    return dict(label=q['label'],reuse=[x['row']['id'] for x in q.get('reuse',[])],
                edges=[[x['old_id'],x['new_id']] for x in q['links']],
                pairs=[[x['before'],x['after'],x['change']] for x in q['parts']],
                values=join('value'),text=join('text'),
                highlight=[any(x and flag for x,flag in side) for side in diff.get('value',[])],
                split=sorted(e['new_id'] for e in data['Q26']['links']),
                pending=[e['review'] for e in data['Q27']['links']])


def probes(rows):
    yield 'clean',rows,False
    yield 'reverse_order',list(reversed(rows)),False
    def clear_highlight(r):
        for side in r['parts'][0]['diff']['value']:
            for span in side:
                span[1]=False
    mutations=[
        ('status','Q06',lambda r:r.update(status='UNCHANGED')),
        ('certainty','Q06',lambda r:r.update(certainty='NO')),
        ('wrong_source','Q06',lambda r:r['after'][0].update(value='99')),
        ('wrong_id','Q06',lambda r:r.update(after_ids=['N1'])),
        ('label','Q06',lambda r:r.update(label='변경 없음')),
        ('missing_reuse','Q06',lambda r:r.update(reuse=[])),
        ('missing_edge','Q06',lambda r:r.update(links=[])),
        ('wrong_pair','Q06',lambda r:r['parts'][0].update(after='N1')),
        ('wrong_diff_value','Q06',lambda r:r['parts'][0]['diff']['value'][1][0].__setitem__(0,'17')),
        ('missing_highlight','Q06',clear_highlight),
        ('missing_text','Q06',lambda r:r['parts'][0]['diff'].pop('text')),
        ('split_branch_lost','Q26',lambda r:r['links'].pop()),
        ('pending_link_lost','Q27',lambda r:r.update(links=[]))]
    for name,key,fn in mutations:
        copy=deepcopy(rows)
        fn(next(r for r in copy if r['case_id']==key))
        yield name,copy,True



def general(rows):
    # Independent of case number. Evaluate all confirmed one-to-one comparisons.
    expected, actual = {}, {}
    source={x['id']:x for x in read('clauses.csv')}
    answers={x['case_id']:x for x in read('expected.csv')}
    labels={'EDITED':'문구 변경','MOVED_EDITED':'이동 · 문구 변경',
            'MOVED':'이동','UNCHANGED':'변경 없음'}
    for r in rows:
        k=r['case_id']
        a=answers[k]
        if a['status'] not in labels:
            continue
        left,right=source[a['before_ids']],source[a['after_ids']]
        changes={field:[left[field],right[field]] for field in
                 ('title','text','event','scope','fact','value','unit') if left[field]!=right[field]}
        expected[k]=[labels[a['status']],[[left['id'],right['id'],a['status'],changes]]]
        pairs=[]
        for item in r['parts']:
            diff={field:[''.join(x for x,_ in side) for side in sides]
                  for field,sides in item['diff'].items()}
            pairs.append([item['before'],item['after'],item['change'],diff])
        actual[k]=[r['label'],pairs]
    return judge(expected,actual)


def secondary(rows):
    for key in ['Q08','Q12','Q22','Q30']:
        for name,fn in [('status',lambda r:r.update(status='INVALID')),
                        ('label',lambda r:r.update(label='입력 오류')),
                        ('missing_part',lambda r:r.update(parts=[]))]:
            changed=deepcopy(rows)
            fn(next(r for r in changed if r['case_id']==key))
            yield key+'_'+name,changed,True


def consistency(rows):
    labels={'ADDED':'신설','DELETED':'폐지','REVIEW':'확인 필요','CONFLICT':'상충',
            'INVALID':'입력 오류','NONE':'근거 부족','FOUND':'근거 확인','SOURCE':'원문 탐색',
            'EDITED':'문구 변경','MOVED_EDITED':'이동 · 문구 변경','MOVED':'이동','UNCHANGED':'변경 없음'}
    expected={x['case_id']:[labels[x['status']],True] for x in read('expected.csv')}
    observed={r['case_id']:[r['label'],all(len(r[s])==len(set(r[s])) for s in
              ['before_ids','after_ids'])] for r in rows}
    return judge(expected,observed,'consistency')


def broad(rows):
    for i,r in enumerate(rows):
        k=r['case_id']
        yield k+'_rotate',rows[i:]+rows[:i],False
        for field,val in [('label','다른 판정'),('certainty','NO' if r['certainty']=='YES' else 'YES'),
                          ('reason','관련 없는 사유')]:
            copy=deepcopy(rows)
            copy[i][field]=val
            yield k+'_'+field,copy,True
        side='before' if r['before'] else 'after'
        if r[side]:
            copy=deepcopy(rows)
            copy[i][side].append(copy[i][side][0])
            copy[i][side+'_ids'].append(copy[i][side+'_ids'][0])
            yield k+'_duplicate',copy,True

def benchmark(out):
    from tests.qe_reasons import reasons
    with tempfile.TemporaryDirectory() as temp:
        folder=Path(temp)/'accept'
        run(FIX,folder)
        file=folder/'results.json'
        base=len(grade(FIX,file))
        data=json.loads(file.read_bytes())
        meta=json.loads((folder/'manifest.json').read_bytes())
        results=[]
        probe=Path(temp)/'isolated'
        probe.mkdir()
        for name,rows,broken in itertools.chain(probes(data),secondary(data),broad(data)):
            # Each modified response is treated as freshly produced before serialization.
            raw=json.dumps(rows,ensure_ascii=False).encode()
            (probe/'results.json').write_bytes(raw)
            (probe/'manifest.json').write_text(json.dumps(dict(meta,
                output_sha256=hashlib.sha256(raw).hexdigest())),encoding='utf-8')
            old=False
            try:
                grade(FIX,probe/'results.json')
            except AssertionError:
                old=True
            report=judge(target(),extract(rows))
            extra=report['verdict']=='HOLD'
            general_report=general(rows)
            combined_v2=old or extra or general_report['verdict']=='HOLD'
            check=consistency(rows)
            final=combined_v2 or check['verdict']=='HOLD'
            why=reasons(rows)
            results.append(dict(after=final or why["verdict"]=="HOLD",reason_cases=why["next_cases"],
                                final=final, consistency_cases=check['next_cases'],name=name,defect=broken,old_detected=old,extra_detected=extra,
                                combined_v2=combined_v2, general_cases=general_report['next_cases'],
                                combined=old or extra,details=report['next_cases']))
        (out/'comparison.json').write_text(pretty(results),encoding='utf-8')
        print('Public',base,'Probes',len(results),'Old',sum(x['old_detected'] for x in results),
              'Before',sum(x['final'] for x in results),'After',sum(x['after'] for x in results), flush=True)
        assert not any(x['after'] for x in results if not x['defect'])


def live(out):
    original=next(q for q in read('queries.csv') if q['case_id']=='Q06')
    with tempfile.TemporaryDirectory() as temp:
        api=HTTP(Path(temp)/'local',test_roster(FIX)).setup()
        api.publish(bundle(FIX))
        values={}
        expected={}
        jobs={}
        for i,(actor,days,alias,form,space) in enumerate(itertools.product(
                ['staff','fin'],[('2026-11-30','2026-12-01'),('2026-11-29','2026-12-02'),
                                  ('2026-11-01','2026-12-20')],
                ['국내 출장','출장비','출장 경비'],['NFC','NFD'],[False,True])):
            key=f'v{i:03}'
            query=unicodedata.normalize(form,alias)
            if space:
                query='  '+query.replace(' ','   ')+'  '
            args=dict(original,actor=actor,query=query,d1=days[0],d2=days[1])
            jobs[key]=args
            r=api.search(args)
            values[key]=[r['status'],r['certainty'],r['before_ids'],r['after_ids'],
                         [x['value'] for x in r['before']+r['after']],
                         [x['row']['id'] for x in r.get('reuse',[])]]
            expected[key]=['MOVED_EDITED','YES',['T1'],['T2'],['14','7'],['N1']]
        # One invariant, multiple transformations. Never inflate the requirement count.
        spec={'schema':1,'project':'RuleLens010','checks':[{'id':'travel','part':'rules',
            'cases':[dict(input=jobs[k],expect=expected[k]) for k in jobs]}]}
        plan=build(spec)
        obs=[dict(id=j['id'],value=values[k]) for k,j in zip(jobs,plan.jobs)]
        evidence=dict(schema=1,project=plan.project,plan_id=plan.fingerprint,source='synthetic',
                      runs=[dict(revision=REV,observations=obs)])
        report=evaluate(plan,evidence,REV)
        for name,obj in [('spec',spec),('observations',evidence),('report',report)]:
            (out/(name+'.json')).write_text(pretty(obj),encoding='utf-8')
        (out/'report.html').write_text(render(report),encoding='utf-8')
        print('Live HTTP',report['history'][0]['counts'],flush=True)
        return report['verdict']


if __name__=='__main__':
    if not __debug__:
        sys.exit('assertions required')
    out=Path(sys.argv[1])
    out.mkdir(parents=True,exist_ok=False)
    benchmark(out)
    sys.exit(0 if live(out)=='PASS' else 1)
