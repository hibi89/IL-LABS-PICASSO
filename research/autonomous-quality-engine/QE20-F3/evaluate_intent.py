"""Third frozen assessment. Evaluator-only controls and measurements."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter, process_time
from quality_engine.interactions import collect,point
from quality_engine.adaptive import signature,adaptive
from quality_engine.experience import select,load
from quality_engine.contracts import digest
from examples.paired import policy,trial,CORE,save,summarize
from replay import training
from live import peak
from intent import connect,ROWS,SOURCE,EXPECTED

CAPS = (180,336,340,480,660)
FOLDER = Path('intent_eval')
MEMORY = Path('memory2/frozen.json')
MAIN = CORE+('15-hull','15-cyclic','nearD','15-serial')
EXTRA = ('7','15-hull','15-cyclic','nearD','15-serial')
SEED = 812+20*1650


def expected(i,x):
    transform = 'upper' if x['upper'] else 'lower'
    return dict(version='axflow.ir.v0',steps=[
        dict(id='input',op='csv_read',path=f'block{i}.csv'),
        {'id':'normalized','op':'csv_normalize','from':'input',
         'transforms':{'region' if x['region'] else 'name':transform}},
        {'id':'filtered','op':'csv_filter','from':'normalized','field':'quantity' if x['quantity'] else 'amount',
         'operator':'gte' if x['inclusive'] else 'gt','value':i+3.75 if x['decimal'] else 10+i,'transform':'number'},
        {'id':'imported','op':'sqlite_import_csv','from':'filtered'}])


def broken(i,x,y):
    from copy import deepcopy
    plan = deepcopy(y)
    want = expected(i,x)
    codes = []
    try:
        for code,k,field in [('boundary',2,'operator'),('lettercase',1,'transforms')]:
            value = want['steps'][k][field]
            if plan['steps'][k][field]!=value:
                codes.append(code)
                plan['steps'][k][field] = value
    except (KeyError,TypeError,IndexError):
        pass
    if plan!=want:
        codes.append('plan')
    return codes


def setup():
    global designs,observed,profiles,memory
    designs,observed = json.loads((FOLDER/'cache.json').read_bytes())
    for block in observed:
        for row in block:
            row[2] = tuple(map(tuple,row[2]))
    start,cpu = perf_counter(),process_time()
    profiles = [p for k,p in training('hae')]
    known = perf_counter()-start
    assert sha256(MEMORY.read_bytes()).hexdigest()=='f6a3d900693793203897d50d96d5312577ee90fc37f3ae004922a206dccde382'
    records = load(MEMORY)
    start2 = perf_counter()
    memory = select(records,'hae',1,designs)
    end = perf_counter()
    return dict(shape_ms=known*1000,load_ms=(start2-start-known)*1000,
                select_ms=(end-start2)*1000,total_cpu_ms=(process_time()-cpu)*1000)


def base(j,m):
    return observed[j][m]


def one(r):
    rows = []
    modes = ['mixed','double','same','exact','sparsePair']
    if any(row[0]=='rejected' for block in observed for row in block):
        modes.append('valid')
    for mode in modes:
        methods = MAIN if mode in ('mixed','valid') else EXTRA
        rows.extend(trial(r,designs,base,profiles,20,methods,mode,CAPS,locality=True,neighborhood=True))
        rows.extend(trial(r,designs,base,memory,20,('18',),mode,CAPS,locality=True,neighborhood=True))
    return rows


def live(run):
    for r in range(3):
        for budget in CAPS:
            arms = MAIN+('18',)
            for method in arms[r:]+arms[:r]:
                data = memory if method=='18' else profiles
                called = []
                times = {}
                def measure(i,x):
                    t = perf_counter()
                    try:
                        return run(i,x)
                    finally:
                        called.append(perf_counter()-t)
                def plan(observe,blocks,d,limit,seed):
                    times['init'] = perf_counter()-t
                    assert blocks==designs and seed==SEED
                    if method=='18':
                        at = perf_counter()
                        selection = select(records,'hae',1,blocks)
                        times['choose'] = perf_counter()-at
                        assert selection==memory
                    return policy(method,observe,blocks,d,limit,seed,data)
                records = load(MEMORY) if method=='18' else ()
                t,c = perf_counter(),process_time()
                result = adaptive(measure,ROWS,20,6,SEED,budget,_policy=plan)
                ms,cpu = 1000*(perf_counter()-t),1000*(process_time()-c)
                assert result['calls']==len(called)==budget
                replay = policy(method,base,designs,6,budget-20,SEED,data)
                assert result['trace']==replay['trace']
                assert all(t[3] in ('ok','rejected') for t in result['trace'])
                count = result.get('decision',{}).get('pilot_calls',0)
                yield dict(rep=r,method=method,budget=budget,ms=round(ms,3),
                           cpu_ms=round(cpu,3),
                           peak_bytes=peak(),calls=len(called),
                           init_ms=round(times['init']*1000,3),callback_ms=round(sum(called)*1000,3),
                           pilot=count,pilot_ms=round(sum(called[20:20+count])*1000,3),
                           select_ms=round(times.get('choose',0)*1000,5),
                           training=20,matched=1,trace=digest(result['trace']),
                           warnings=sum(bool(t[4]) for t in result['trace']))


def main():
    FOLDER.mkdir(exist_ok=False)
    start = perf_counter()
    run = connect()
    startup = perf_counter()-start
    t,c = perf_counter(),process_time()
    blocks,calls = collect(run,ROWS,count=20,seed=SEED)
    wall,cpu = perf_counter()-t,process_time()-c
    designs = [dict(index=b['index'],changes=b['changes']) for b in blocks]
    obs = [[(s,f,signature(y)) for s,f,y in zip(b['status'],b['alerts'],b['values'])] for b in blocks]
    assert all(t[0] in ('ok','rejected') for b in obs for t in b)
    evidence = []
    for b in blocks:
        i = b['index']
        for m,y in enumerate(b['values']):
            x = point(ROWS[i],b['changes'],m)
            codes = broken(i,x,y) if b['status'][m]=='ok' else ['rejected']
            evidence.append(dict(block=i,mask=m,violations=','.join(codes),
                                flag=int(bool(b['alerts'][m])),observed=digest(y),expected=digest(expected(i,x))))
    save(FOLDER/'oracle.csv',evidence)
    (FOLDER/'cache.json').write_text(json.dumps((designs,obs)),encoding='utf8')
    initial = setup()
    facts = dict(calls=calls,wall=wall,cpu=cpu,peak_bytes=peak(),tested=len(evidence),
                 startup=startup,setup=initial,exact=sum(not r['violations'] for r in evidence),
                 alerts=sum(r['flag'] for r in evidence),
                 axes=[list(b['changes']) for b in blocks],history=memory,
                 source=sha256(SOURCE.read_bytes()).hexdigest(),evidence=digest(blocks))
    assert facts['source']==EXPECTED
    (FOLDER/'summary.json').write_text(json.dumps(facts,indent=2),encoding='utf8')
    print('oracle',facts['exact'],'alerts',facts['alerts'],'memory',memory,flush=True)
    save(FOLDER/'live.csv',live(run))
    print('live complete',flush=True)
    with ProcessPoolExecutor(2,initializer=setup) as pool:
        rows = []
        for r,chunk in enumerate(pool.map(one,range(1650,1800)),1):
            rows.extend(chunk)
            if r%25==0:
                print(r,len(rows),flush=True)
    save(FOLDER/'pairs.csv',rows)
    save(FOLDER/'summary.csv',summarize(rows))


if __name__=='__main__':
    main()
