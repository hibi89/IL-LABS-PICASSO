"""Use disjoint application observations for a one-look alarm and a subsequent check."""
from fractions import Fraction
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'QE17-009'))
from recur import FORMATS, collect, historical, judge


# Name, release, input at the first two samples, alarm sample, refreshed samples and final check.
CASES = (('fixed','HQ17','mismatch','mismatch','mismatch','mismatch'),
         ('present','R2','mismatch','mismatch','mismatch','mismatch'),
         ('reduced','R2','mismatch','aligned','aligned','aligned'),
         ('silent','R2','aligned','mismatch','mismatch','mismatch'),
         ('mixture','R2','mismatch','mixed','mixed','mixed'),
         ('temporary','R2','mismatch','aligned','mismatch','mismatch'),
         ('late','R2','mismatch','mismatch','mismatch','aligned'))
CRITERION = '0eacb458566b62d6d9e4dd2593a81a77ec5e51fa703829255d4148bfb2153123'


def run(engine,archive,folder):
    sys.path.insert(0,str(engine))
    from quality_engine import current,recurrence,monitor
    from quality_engine.campaign import engine_id
    from quality_engine.contracts import digest,pretty
    from quality_engine.drift import Panel
    from examples.window_study import timed,tally
    from examples.time_exchange import peak_bytes
    folder.mkdir(exist_ok=False)
    material = archive/'02_기록'
    for name in ('R3','HQ17'):
        path, = material.glob('*ax300-report_'+name+'/outputs/사례.txt')
        assert historical.checksum(path.read_bytes())==CRITERION

    def scope(version):
        path, = material.glob('*ax300-report_'+version+'/outputs/Delivery.zip')
        release = historical.checksum(path.read_bytes())
        assert release==historical.REPORTS[version]
        return current.Scope(release,digest(['columns-v1',FORMATS]),CRITERION,
                             digest([['0','0%'],.9,.1]))

    groups,results,seen = [],[],set()
    begin,cpu = perf_counter_ns(),process_time_ns()

    def observe(name,n,kind):
        j = len(groups)
        value = Fraction(102+60*j,100)
        items,raw,meta = collect(value-35,archive,seen,name,n,kind)
        del meta['epoch']
        return items,raw,dict(meta,batch=j,first=str(value))

    def record(t,labels,meta):
        values = list(judge(labels))
        groups.append(dict(meta,at=t,n=len(labels),positive=sum(values),labels=digest(values)))
        return values

    def train(t,version,n=600,kind='mismatch'):
        items,raw,meta = observe(version,n,kind)
        labels = record(t,raw,meta)
        return Panel(t,[dict(i,label=y) for i,y in zip(items,labels,strict=True)])

    a,b,c,d = (train(t,v) for t,v in enumerate(('R2','R2','R3','R3')))
    bank,setup,trained = timed(lambda:recurrence.prepare([(a,b),(c,d)],bins=2))

    for tag,version,initial,alarm,new,actual in CASES:
        target = scope(version)
        def data(t,n,kind):
            return current.Sample(train(t,version,n,kind),target)

        pilot = data(4,240,initial)
        old = data(5,1200,initial)
        locked,pre,pre_cpu = timed(lambda:current.calibrate(bank,pilot,old,as_of=6,target=target))
        incoming = data(6,120,alarm)
        blocked,alarm_ns,alarm_cpu = timed(lambda:monitor.inspect(*locked,incoming,size=120,target=target))
        refreshed,check = data(6,240,new),data(7,1200,new)
        always,full_ns,full_cpu = timed(lambda:current.calibrate(
            bank,refreshed,check,as_of=8,target=target,previous=locked))
        applied,refresh_ns,refresh_cpu = blocked,0,0
        if blocked[-1].reason=='negative_alarm':
            applied,refresh_ns,refresh_cpu = timed(lambda:monitor.renew(
                bank,blocked,refreshed,check,as_of=8,target=target))
        options = dict(locked=(locked,current,0,0,0,0,3840),
                       hold120=(blocked,monitor,alarm_ns,alarm_cpu,0,0,3960),
                       sample120=(applied,monitor,alarm_ns,alarm_cpu,refresh_ns,refresh_cpu,
                                  3960+1440*int(applied[-1].renewed)),
                       always=(always,current,0,0,full_ns,full_cpu,5280))
        items,raw,meta = observe(version,600,actual)
        assert scope(version)==target
        forecasts = {}
        for name,(configuration,module,w,u,x,y,price) in options.items():
            evidence = configuration[-1]
            report,wall,spent = timed(lambda:module.apply(
                *configuration,items,at=evidence.as_of,target=target))
            forecasts[name] = report['guarded'],dict(clock=evidence.as_of,labels=price,
                prepare_ns=pre,prepare_cpu=pre_cpu,inspect_ns=w,inspect_cpu=u,refresh_ns=x,
                refresh_cpu=y,apply_ns=wall,apply_cpu=spent,controls=configuration[1].source,
                evidence=report['history'],release=target.release,sample=digest(items))
        truth = record(8,raw,meta)
        for name,(values,extra) in forecasts.items():
            results.append(dict(condition=tag,method=name,prediction=digest(values),
                                **tally(truth,values),**extra))
        print(tag,len(seen),sum(truth),blocked[-1].alarm,
              [(r['method'],r['fp'],r['tp'],r['hold']) for r in results[-4:]],flush=True)
    assert len(groups)==46 and len(seen)==27600 and sum(r['file_pairs'] for r in groups)==1840
    report = dict(engine=engine_id(),groups=groups,measurements=results,criterion=CRITERION,
                  setup_ns=setup,setup_cpu=trained,
                  wall_ns=perf_counter_ns()-begin,cpu_ns=process_time_ns()-cpu,peak=peak_bytes())
    with (folder/'results.json').open('x',encoding='utf8',newline='\n') as stream:
        stream.write(pretty(report))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit('expected engine, archive, fresh result folder and assertions')
    run(*(Path(p).resolve() for p in sys.argv[1:]))
