"""New isolated store per two-write test. Test-only data, no live service."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns
import json
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from serial import CASES, ORDERS, initial, commands, transition, expected
from store_trial import Fixture
import material


def process(fx,case,action):
    command = [sys.executable,'-I','-S','-B','-X','utf8',str(HERE/'change.py'),
               str(fx.engine),case,action]
    start = perf_counter_ns()
    r = subprocess.run(command,cwd=fx.folder,input=fx.marker,timeout=95,capture_output=True)
    if r.returncode or r.stderr:
        print(r.stderr.decode('utf8','replace')[-740:],flush=True)
        raise RuntimeError('incomplete observation')
    data = json.loads(r.stdout)
    info = data['result']
    fx.metrics.append(dict(event=action,child_cpu_ns=data['cpu']+info.pop('worker_cpu',0),
                           child_peak=max(data['peak'],info.pop('worker_peak',0)),
                           wall_ns=perf_counter_ns()-start,exit=0))
    return info


def verdict(case,events,state):
    from quality_engine.linearize import check
    from quality_engine.contracts import digest
    start = initial(case)
    assert {v['id']:v['op'] for v in events}==commands(case)
    result = check(start,events,state,transition,project=expected)
    if result['status']!='PASS':
        return dict(result=result,negatives={})
    tested = {}
    for key in ('quantity','requests'):
        altered = dict(state)
        altered[key]+=1
        tested[key] = check(start,events,altered,transition,project=expected)['status']
    if case!='duplicate':
        altered = deepcopy(events)
        conflict, = [v for v in altered if v['response']['status']==409]
        leader, = [v for v in altered if v['response']['status']==200]
        conflict['response']=leader['response']
        tested['ack'] = check(start,altered,state,transition,project=expected)['status']
    version = initial(case)
    by_name = {v['id']:v for v in events}
    for name in result['witness']:
        item = by_name[name]
        version,answer = transition(version,item['op'])
        assert answer==item['response']
    return dict(result=result,negatives=tested,restored_id=digest(expected(version,True)))


def trial(engine,archive,root,case,order,rep):
    from examples.time_exchange import peak_bytes
    from quality_engine.contracts import digest
    wall,cpu = perf_counter_ns(),process_time_ns()
    metrics = []
    with TemporaryDirectory(dir=root) as folder:
        fx = Fixture(1,Path(folder),engine,archive,metrics)
        try:
            guide = fx.folder/'modules'/'guide.html'
            assert material.fingerprint(guide.read_bytes())=='46eb918142fdc61a010656458fd12e8ebb349418511252e54c7f1aa3792634f2'
            setup = process(fx,case,'start')
            before = fx.reopen()
            assert before==dict(live=expected(initial(case)),first=None,second=None,backup=False)
            data = process(fx,case,order)
            final = fx.reopen()
            assert not final['backup'] and final['first'] is None and final['second'] is None
            readback = final['live']
            validation = perf_counter_ns()
            checks = verdict(case,data['events'],readback)
            elapsed = perf_counter_ns()-validation
            for action in ('backup','restore-now','same'):
                assert fx.perform(action)==dict(kind='APPLIED',point='done')
            opened = fx.reopen()
            matched = (opened['live']==readback and opened['second'] is None and opened['backup'] and
                       opened['first']==dict(readback,recovered=True))
            result = dict(rep=rep,case=case,order=order,**data,**checks,check_ns=elapsed,
                          live=readback,restore_match=matched,restored_observation=digest(opened['first']),
                          setup=setup['setup'],processes=len(metrics)+2,
                          phase_ns=[v['wall_ns'] for v in metrics],
                          worker_ns=sum(v['child_cpu_ns'] for v in metrics),
                          child_peak=max(v['child_peak'] for v in metrics))
        finally:
            assert material.check('team',fx.folder/'modules',archive)
    return dict(result,wall_ns=perf_counter_ns()-wall,parent_ns=process_time_ns()-cpu,peak=peak_bytes())


def main(engine,archive,root,smoke=False):
    sys.path.insert(0,str(engine))
    from quality_engine.campaign import engine_id
    from quality_engine.contracts import pretty
    root.mkdir(exist_ok=False)
    sequence = [(r,c,ORDERS[(i+r)%3]) for r in range(3) for i in range(3) for c in CASES]
    if smoke:
        sequence = [(99,c,ORDERS[j%3]) for j,c in enumerate(CASES)]
    records = []
    for r,case,order in sequence:
        data = trial(engine,archive,root,case,order,r)
        records.append(data)
        print(len(records),case,order,data['result']['status'],data['result']['overlaps'],
              data['live']['quantity'],data['restore_match'],data['negatives'],flush=True)
        with (root/'records.jsonl').open('a',encoding='utf8',newline='\n') as f:
            print(json.dumps(data,ensure_ascii=False,sort_keys=True),file=f)
    result = dict(python=sys.version.split()[0],engine=engine_id(),scope=material.PINS['team'],
                  trials=records)
    with (root/'results.json').open('x',encoding='utf8',newline='\n') as f:
        f.write(pretty(result))


if __name__=='__main__':
    if not __debug__ or sys.argv[4:] not in ([],['smoke']):
        raise SystemExit('enable assertions')
    main(*(Path(x).resolve() for x in sys.argv[1:4]),smoke=len(sys.argv)>4)
