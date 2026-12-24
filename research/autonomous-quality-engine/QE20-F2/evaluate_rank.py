"""Second frozen assessment. Evaluator-only controls and measurements."""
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
from rank import connect,ROWS,SOURCE,EXPECTED

CAPS = (180,336,340,480,660)
FOLDER = Path('rank_eval')
MEMORY = Path('memory2/frozen.json')
MAIN = CORE+('15-hull','round8','15-serial')
EXTRA = ('7','15','15-hull','round8','15-serial')
SEED = 812+20*1050


def expected(i,x):
    ordered = [] if x['blank'] else [('a',1)]
    if not x['blank'] and not x['narrow']:
        if x['late']:
            ordered.append(('a',2))
        if x['second']:
            ordered.append(('b',4))
    return dict(intact=True,found=[dict(document_id=prefix+str(i),line=n,
                quote='배송' if x['korean'] else 'delivery',source_unit='line') for prefix,n in ordered])


def oracle(i,x,y):
    return y==expected(i,x)


def setup():
    global designs,observed,profiles,memory
    designs,observed = json.loads((FOLDER/'cache.json').read_bytes())
    for block in observed:
        for row in block:
            row[2] = tuple(map(tuple,row[2]))
    start,cpu = perf_counter(),process_time()
    profiles = [p for k,p in training('cite')]
    known = perf_counter()-start
    assert sha256(MEMORY.read_bytes()).hexdigest()=='f6a3d900693793203897d50d96d5312577ee90fc37f3ae004922a206dccde382'
    records = load(MEMORY)
    start2 = perf_counter()
    memory = select(records,'cite',1,designs)
    end = perf_counter()
    return dict(shape_ms=known*1000,load_ms=(start2-start-known)*1000,
                select_ms=(end-start2)*1000,total_cpu_ms=(process_time()-cpu)*1000)


def base(j,m):
    return observed[j][m]


def one(r):
    rows = []
    modes = ['mixed','double','same','exact']
    if any(row[0]=='rejected' for block in observed for row in block):
        modes.append('valid')
    for mode in modes:
        methods = MAIN if mode in ('mixed','valid') else EXTRA
        rows.extend(trial(r,designs,base,profiles,20,methods,mode,CAPS,locality=True))
        rows.extend(trial(r,designs,base,memory,20,('18',),mode,CAPS,locality=True))
    return rows


def live(run,stats):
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
                        selection = select(records,'cite',1,blocks)
                        times['choose'] = perf_counter()-at
                        assert selection==memory
                    return policy(method,observe,blocks,d,limit,seed,data)
                records = load(MEMORY) if method=='18' else ()
                before = stats()
                t,c = perf_counter(),process_time()
                result = adaptive(measure,ROWS,20,6,SEED,budget,_policy=plan)
                ms,cpu = 1000*(perf_counter()-t),1000*(process_time()-c)
                after = stats()
                assert result['calls']==len(called)==budget
                replay = policy(method,base,designs,6,budget-20,SEED,data)
                assert result['trace']==replay['trace']
                assert all(t[3]=='ok' for t in result['trace'])
                count = result.get('decision',{}).get('pilot_calls',0)
                yield dict(rep=r,method=method,budget=budget,ms=round(ms,3),
                           cpu_ms=round(cpu,3),node_cpu_ms=(after['cpu']-before['cpu'])/1000,
                           peak_bytes=peak(),node_peak=after['peak'],calls=len(called),
                           init_ms=round(times['init']*1000,3),callback_ms=round(sum(called)*1000,3),
                           pilot=count,pilot_ms=round(sum(called[20:20+count])*1000,3),
                           select_ms=round(times.get('choose',0)*1000,5),
                           training=20,matched=1,trace=digest(result['trace']),
                           warnings=sum(bool(t[4]) for t in result['trace']))


def main():
    FOLDER.mkdir(exist_ok=False)
    start = perf_counter()
    with connect() as (run,stats):
        before = stats()
        startup = perf_counter()-start
        t,c = perf_counter(),process_time()
        blocks,calls = collect(run,ROWS,count=20,seed=SEED)
        wall,cpu = perf_counter()-t,process_time()-c
        after = stats()
        designs = [dict(index=b['index'],changes=b['changes']) for b in blocks]
        obs = [[(s,f,signature(y)) for s,f,y in zip(b['status'],b['alerts'],b['values'])] for b in blocks]
        assert all(t[0]=='ok' for b in obs for t in b)
        accuracy = [oracle(b['index'],point(ROWS[b['index']],b['changes'],m),y)
                    for b in blocks for m,y in enumerate(b['values'])]
        (FOLDER/'cache.json').write_text(json.dumps((designs,obs)),encoding='utf8')
        initial = setup()
        facts = dict(calls=calls,wall=wall,cpu=cpu,peak_bytes=peak(),tested=len(accuracy),
                     node_cpu=(after['cpu']-before['cpu'])/1e6,node_peak=after['peak'],
                     startup=startup,setup=initial,exact=sum(accuracy),alerts=sum(bool(t[1]) for b in obs for t in b),
                     axes=[list(b['changes']) for b in blocks],history=memory,
                     source=sha256(SOURCE.read_bytes()).hexdigest(),evidence=digest(blocks))
        assert facts['source']==EXPECTED
        (FOLDER/'summary.json').write_text(json.dumps(facts,indent=2),encoding='utf8')
        print('oracle',facts['exact'],'alerts',facts['alerts'],flush=True)
        save(FOLDER/'live.csv',live(run,stats))
    print('live complete',flush=True)
    with ProcessPoolExecutor(2,initializer=setup) as pool:
        rows = []
        for r,chunk in enumerate(pool.map(one,range(1050,1200)),1):
            rows.extend(chunk)
            if r%25==0:
                print(r,len(rows),flush=True)
    save(FOLDER/'pairs.csv',rows)
    save(FOLDER/'summary.csv',summarize(rows))


if __name__=='__main__':
    main()
