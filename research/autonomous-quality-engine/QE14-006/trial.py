"""Run in fresh disposable paths only. Keep aggregate evidence, never store payloads."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns,process_time_ns
import json
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from basis import expected,proof,total
from store_trial import Fixture, material


def action(fixture,op,dest):
    cmd = [sys.executable,'-I','-B','-S','-X','utf8',str(HERE/'worker.py'),
           str(fixture.engine),str(fixture.n),op,dest]
    t = perf_counter_ns()
    p = subprocess.run(cmd,cwd=fixture.folder,input=fixture.marker,capture_output=True,timeout=180)
    wall = perf_counter_ns()-t
    wanted = {'before':71,'after':72}.get(dest,0) if op=='restore' else 0
    if p.returncode!=wanted or p.stderr:
        print(op,dest,p.returncode,p.stderr.decode('utf8','replace')[-650:])
        raise RuntimeError('unverified process boundary')
    reply = json.loads(p.stdout)
    fixture.metrics.append(dict(event=op+'-'+dest,child_cpu_ns=reply['cpu'],child_peak=reply['peak'],
                                wall_ns=wall,exit=p.returncode))
    return reply['result']


def controls(ref,e):
    from quality_engine.contracts import digest
    # These transformations affect only normalized in-memory evidence.
    out = {}
    for k in ('result','approved','history','point','incomplete','missing-boundary'):
        x = deepcopy(e)
        rows = sorted(x['copy']['rows'],key=lambda r:r['key'])
        if k in ('result','approved','history'):
            a,b = [r['values'] for r in rows[:2]]
            a[k],b[k] = b[k],a[k]
            assert a[k]!=b[k] and total(x['copy'])==total(e['copy'])
        elif k=='point':
            x['copy']['point'] = digest('another snapshot')
        elif k=='incomplete':
            x['copy']['complete'] = False
            x['copy']['rows'].pop()
        else:
            x['boundary'] = None
        r = ref.review(x)
        assert r['status']==('HOLD' if k in ('incomplete','missing-boundary') else 'FAIL')
        assert not r['retry']
        out[k] = [r['status'],r['copy']['changed'],r['copy']['field_counts']]
    return out


def trial(n,engine,archive,folder):
    from quality_engine.publication import Publication
    from quality_engine.campaign import engine_id
    from quality_engine.contracts import digest
    from examples.time_exchange import peak_bytes
    start,cpu = perf_counter_ns(),process_time_ns()
    totals = proof(n)
    events,series = [],[]
    with TemporaryDirectory(dir=folder) as tmp:
        f = Fixture(n,Path(tmp),engine,archive,events)
        try:
            points = action(f,'setup','baseline')
            markers = {k:digest(v['point']) for k,v in points.items()}
            latest = expected(n,True,None)
            expected_stage = dict.fromkeys(('baseline','before','after','current'),0)
            first_state = None
            for stage in ('baseline','before','after','current','reread'):
                dest = 'baseline' if stage=='reread' else stage
                point = points['latest' if dest=='current' else 'old']
                boundary = dest if dest in ('before','after') else 'normal'
                model = expected(n,dest=='current',point['point'])
                assert total(model)==totals
                spec = dict(schema=1,id='restore-'+dest,boundary=boundary,
                            backup=point['sha256'],source=latest,copy=model)
                before = perf_counter_ns()
                ref = Publication(spec)
                prepared = perf_counter_ns()-before
                if stage!='reread':
                    edge = action(f,'restore',dest)['boundary']
                    assert edge==boundary
                    if stage=='baseline':
                        first_boundary = edge
                    if stage=='before':
                        expected_stage['before'] = 1
                else:
                    edge = first_boundary
                observed = action(f,'read',dest)
                assert observed['stage']==expected_stage
                assert observed['slots']=={k:v['sha256'] for k,v in points.items()}
                data = dict(schema=1,plan_id=ref.version,boundary=edge,backup=point['sha256'],
                            staged=bool(observed['stage'][dest]),published=observed['published'],
                            source=observed['source'],copy=observed['copy'])
                before = perf_counter_ns()
                answer = ref.review(data)
                checked = perf_counter_ns()-before
                if answer['status']!='PASS':
                    print(n,stage,answer['status'],answer['failures'],answer['incomplete'])
                    for k in ('source','copy'):
                        record = answer[k]
                        if record:
                            print(k,record['expected'],record['observed'],record['same_point'],
                                  record['changed'],record['field_counts'],record['metadata'])
                    raise RuntimeError('unconfirmed restore')
                assert total(data['source'])==totals
                comparison = None
                negative = None
                if dest!='before':
                    assert total(data['copy'])==totals
                    comparison = action(f,'compare',dest)['same']
                    assert comparison==(dest=='current')
                    if stage=='baseline':
                        first_state = digest(data['copy'])
                        negative = controls(ref,data)
                    if stage=='reread':
                        assert digest(data['copy'])==first_state
                series.append(dict(stage=stage,readback=answer,comparison=comparison,
                                   controls=negative,quarantined=sum(observed['stage'].values()),
                                   prepare_ns=prepared,review_ns=checked))
        finally:
            assert material.check('team',f.folder/'modules',archive)
    return dict(n=n,totals=totals,trace=series,events=events,engine=engine_id(),source=f.scope,
                points=markers,package=material.PINS['team']['package'],
                python=sys.version.split()[0],peak=peak_bytes(),
                cpu_ns=process_time_ns()-cpu,wall_ns=perf_counter_ns()-start)


def main(engine,archive,folder,sizes):
    sys.path.insert(0,str(engine))
    folder.mkdir(exist_ok=False)
    for n in sizes:
        r = trial(n,engine,archive,folder)
        with (folder/f'run-{n}.json').open('x',encoding='utf8',newline='\n') as output:
            print(json.dumps(r,ensure_ascii=False,sort_keys=True,indent=2),file=output)
        print(n,r['totals'],len(r['events']),[x['readback']['status'] for x in r['trace']],flush=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)<4:
        raise SystemExit('expected engine, archive and new temporary output folder')
    main(*(Path(x).resolve() for x in sys.argv[1:4]),[int(x) for x in sys.argv[4:]] or [2,20,1000])
