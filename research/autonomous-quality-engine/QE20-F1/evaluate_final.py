from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter, process_time

from quality_engine.interactions import collect,point
from quality_engine.adaptive import signature, adaptive
from quality_engine.experience import select,load
from quality_engine.contracts import digest
from examples.paired import policy,trial,CORE,save,summarize
from replay import training
from live import peak
from held import run,ROWS,ROOT

CAPS = (180,336,340,480,660)
FOLDER = Path('holdout')
METHODS = CORE+('15-hull',)


def oracle(i,x,y):
    # Evaluator-only reference from the fixed textual delivery contract.
    first = ('F0X' if x['first_id'] else 'F0Y')+' STATUS NEEDS_VALIDATION EVIDENCE '
    second = ('F1X' if x['second_id'] else 'F1Y')+' STATUS NEEDS_VALIDATION EVIDENCE '
    first += 'sample-%d-0-%s' % (i,'AB'[x['first_ref']])
    second += 'sample-%d-1-%s' % (i,'AB'[x['second_ref']])
    if x['first_extra']:
        first += ',extra-%d-0' % i
    if x['second_extra']:
        second += ',extra-%d-1' % i
    return y['lines']==[
        'PROOFQA AX P85 SYNTHETIC REPORT','CONTRACT: proofqa.p85.audit.v1',
        'SUBJECT_SHA256: '+sha256(('demo%d'%i).encode()).hexdigest(),
        'CASE_SOURCE: SYNTHETIC_ONLY','RUN_STATUS: incomplete',
        'COVERAGE: planned=14 completed=8 not_covered=6',
        'FINDINGS: total=2 confirmed=0 needs_validation=2 rejected=0 not_covered=0',
        'FINDING '+first,'FINDING '+second,
        'VERIFIER: code_contract_only; fresh_agent=NOT_RUN','SECURITY_CERTIFICATION: FALSE',
        'CUSTOMER_ACCEPTED: FALSE','RELEASE: HOLD']


def setup():
    global designs,observed,profiles,memory
    designs,observed = json.loads((FOLDER/'cache.json').read_bytes())
    for block in observed:
        for row in block:
            row[2] = tuple(map(tuple,row[2]))
    profiles = [p for k,p in training('held')]
    memory = select(load('memory1/frozen.json'),'held',1,designs)


def base(j,m):
    return observed[j][m]


def one(r):
    rows = []
    for mode in ('mixed','double','same','exact'):
        methods = METHODS if mode=='mixed' else ('7','15','15-hull')
        rows.extend(trial(r,designs,base,profiles,20,methods,mode,CAPS))
        rows.extend(trial(r,designs,base,memory,20,('18',),mode,CAPS))
    return rows


def live():
    for r in range(3):
        for budget in CAPS:
            arms = METHODS+('18',)
            for method in arms[r:]+arms[:r]:
                data = memory if method=='18' else profiles
                def plan(observe,blocks,d,limit,seed):
                    assert blocks==designs
                    return policy(method,observe,blocks,d,limit,seed,data)
                t,c = perf_counter(),process_time()
                result = adaptive(run,ROWS,20,6,812,budget,_policy=plan)
                ms,cpu = 1000*(perf_counter()-t),1000*(process_time()-c)
                replay = policy(method,base,designs,6,budget-20,812,data)
                assert result['trace']==replay['trace']
                yield dict(rep=r,method=method,budget=budget,ms=round(ms,3),cpu_ms=round(cpu,3),
                           peak_bytes=peak(),training=20,trace=digest(result['trace']),
                           warnings=sum(bool(t[4]) for t in result['trace']))


def main():
    FOLDER.mkdir(exist_ok=False)
    t,c = perf_counter(),process_time()
    blocks,calls = collect(run,ROWS,count=20,seed=812)
    wall,cpu = perf_counter()-t, process_time()-c
    designs = [dict(index=b['index'],changes=b['changes']) for b in blocks]
    obs = [[(s,f,signature(y)) for s,f,y in zip(b['status'],b['alerts'],b['values'])] for b in blocks]
    assert all(t[0]=='ok' for b in obs for t in b)
    accuracy = [oracle(b['index'],point(ROWS[b['index']],b['changes'],m),y)
                for b in blocks for m,y in enumerate(b['values'])]
    (FOLDER/'cache.json').write_text(json.dumps((designs,obs)),encoding='utf8')
    setup()
    facts = dict(calls=calls,wall=wall,cpu=cpu,peak_bytes=peak(),tested=len(accuracy),
                 exact=sum(accuracy),alerts=sum(bool(t[1]) for b in obs for t in b),
                 axes=[list(b['changes']) for b in blocks],history=memory,
                 source=sha256((ROOT/'proofqa_p85.py').read_bytes()).hexdigest(),evidence=digest(blocks))
    (FOLDER/'summary.json').write_text(json.dumps(facts,indent=2),encoding='utf8')
    print('oracle',facts['exact'],'alerts',facts['alerts'],flush=True)
    save(FOLDER/'live.csv',live())
    with ProcessPoolExecutor(2,initializer=setup) as pool:
        rows = [x for chunk in pool.map(one,range(150)) for x in chunk]
    save(FOLDER/'pairs.csv',rows)
    save(FOLDER/'summary.csv',summarize(rows))


if __name__=='__main__':
    main()
