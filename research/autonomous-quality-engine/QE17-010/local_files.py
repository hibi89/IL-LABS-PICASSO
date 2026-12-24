"""Compare per-bin histories and two independent current samples on generated files."""
from pathlib import Path
from time import perf_counter_ns, process_time_ns
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'QE17-009'))
from recur import collect, GROUPS, historical, judge

METHODS = ('recent4','checked','global','forced','local','fresh')


def run(engine,archive,folder):
    sys.path.insert(0,str(engine))
    from examples.local_study import recalibrate, forecast
    from examples.time_exchange import peak_bytes
    from examples.window_study import timed, tally
    from quality_engine.campaign import engine_id
    from quality_engine.contracts import digest, pretty
    from quality_engine.drift import Panel
    from quality_engine.recurrence import prepare
    folder.mkdir(exist_ok=False)
    for version in ('R3','HQ17'):
        path, = (archive/'02_기록').glob('*ax300-report_'+version+'/outputs/사례.txt')
        assert historical.checksum(path.read_bytes())=='0eacb458566b62d6d9e4dd2593a81a77ec5e51fa703829255d4148bfb2153123'
    groups,measurements,seen = [],[],set()
    start,cpu = perf_counter_ns(),process_time_ns()

    def sample(version,n,kind):
        # Reuse the independently specified formats, reserve different numeric inputs.
        return collect(len(groups)-34,archive,seen,version,n,kind)

    def record(meta,raw,at):
        truth = list(judge(raw))
        groups.append(dict(meta,at=at,n=len(raw),positive=sum(truth),labels=digest(truth)))
        return truth

    def train(t,version,n=600,kind='mismatch'):
        items,raw,meta = sample(version,n,kind)
        labels = record(meta,raw,t)
        return Panel(t,[dict(i,label=y) for i,y in zip(items,labels,strict=True)])

    a,b,c,d = (train(t,v) for t,v in enumerate(('R2','R2','R3','R3')))
    bank,setup,trained = timed(lambda:prepare([(a,b),(c,d)],bins=2))
    recent,latest,latest_cpu = timed(lambda:prepare([(c,d)],bins=2))
    assert recent[0]==bank[1]
    for condition,early,now,kind in GROUPS:
        pilot = train(4,early,240,kind)
        controls = train(5,early,1200,kind)
        choices = {'recent4':((recent[0].model,recent[0].gate,None),0,0)}
        for method in METHODS[1:]:
            active = None if method=='fresh' else bank
            extra = None if method=='checked' else controls
            choices[method] = timed(lambda:recalibrate(method,active,pilot,extra,bins=2))
        items,raw,meta = sample(now,600,kind)
        forecasts = {}
        for key,(prepared,elapsed,used) in choices.items():
            result,wall,spent = timed(lambda:forecast(prepared,items))
            model,gate,history = prepared
            n = 1200 if key=='recent4' else 1440 if key=='fresh' else 2640 if key=='checked' else 3840
            details = dict(history=history.describe() if history else None,learner=gate.learner,
                           controls=gate.source,cutoff=gate.cutoff,labels=n,select_ns=elapsed,
                           select_cpu=used,apply_ns=wall,apply_cpu=spent,drift=result['drift'],
                           decided_controls=gate.decided_controls,control_flags=gate.control_flags)
            forecasts[key] = result['guarded'],details
        truth = record(meta,raw,6)
        for key,(values,extra) in forecasts.items():
            metrics = tally(truth,values)
            measurements.append(dict(condition=condition,method=key,**metrics,**extra,
                                     prediction=digest(values)))
        print(condition,len(seen),sum(truth),[(m['method'],m['fp'],m['tp'],m['hold'])
              for m in measurements[-len(METHODS):]],flush=True)
    assert len(seen)==12600 and sum(g['file_pairs'] for g in groups)==840
    data=dict(engine=engine_id(),groups=groups,measurements=measurements,versions={
              v:historical.REPORTS[v] for v in ('R2','R3','HQ17')},setup_ns=setup,setup_cpu=trained,
              latest_ns=latest,latest_cpu=latest_cpu,wall_ns=perf_counter_ns()-start,
              cpu_ns=process_time_ns()-cpu,peak=peak_bytes())
    with (folder/'results.json').open('x',encoding='utf8',newline='\n') as f:
        f.write(pretty(data))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit('use engine, archive and new output directory with assertions')
    run(*(Path(p).resolve() for p in sys.argv[1:]))
