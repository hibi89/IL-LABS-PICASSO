"""Use independent local scoring rules and product bytes on both sides of a revision."""
from fractions import Fraction
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'QE17-009'))
from recur import FORMATS, collect, historical, judge

CASES = (('fixed','HQ17','HQ17','mismatch'),('return','R2','R2','mismatch'),
         ('late','HQ17','R2','mismatch'),('benign','R3','HQ17','mismatch'),
         ('silent','R2','R2','aligned'))
CRITERION = '0eacb458566b62d6d9e4dd2593a81a77ec5e51fa703829255d4148bfb2153123'


def run(engine,archive,folder):
    sys.path.insert(0,str(engine))
    from quality_engine import current,recurrence
    from quality_engine.campaign import engine_id
    from quality_engine.contracts import digest,pretty
    from quality_engine.drift import Panel
    from examples.local_study import forecast,recalibrate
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
        value = Fraction(290+6*j if j<9 else 490+6*(j-9),10)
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
    recent,latest,latest_cpu = timed(lambda:recurrence.prepare([(c,d)],bins=2))
    assert recent[0]==bank[1]
    for tag,pre,post,kind in CASES:
        history = scope(pre)
        pilot = train(4,pre,240,kind)
        controls = train(5,pre,1200,kind)
        target = scope(post)
        active = [current.Sample(p,history) for p in (pilot,controls)]
        unbound,w,u = timed(lambda:recalibrate('global',bank,pilot,controls,bins=2))
        initial,a_wall,a_cpu = timed(lambda:current.calibrate(bank,*active,as_of=6,target=target))
        must_renew = bool(initial[-1].differences)
        assert must_renew==(pre!=post)
        final,b_wall,b_cpu = initial,0,0
        if must_renew:
            t6 = current.Sample(train(6,post,240),target)
            t7 = current.Sample(train(7,post,1200),target)
            final,b_wall,b_cpu = timed(lambda:current.calibrate(
                bank,t6,t7,as_of=8,target=target,previous=initial))
        choices = dict(recent=((recent[0].model,recent[0].gate,None),0,0,0,0,6,1200),
                       single=(unbound,w,u,0,0,6,3840),bound=(initial,a_wall,a_cpu,0,0,6,3840),
                       renewed=(final,a_wall,a_cpu,b_wall,b_cpu,8 if must_renew else 6,
                                5280 if must_renew else 3840))
        items,raw,meta = observe(post,600,'mismatch')
        assert scope(post)==target
        forecasts = {}
        for method,(config,sw,sc,rw,rc,at,price) in choices.items():
            if method in ('single','recent'):
                result,wall,used = timed(lambda:forecast(config,items))
            else:
                result,wall,used = timed(lambda:current.apply(*config,items,at=at,target=target))
            forecasts[method] = result['guarded'],dict(
                clock=at,labels=price,select_ns=sw,select_cpu=sc,refresh_ns=rw,refresh_cpu=rc,
                apply_ns=wall,apply_cpu=used,controls=config[1].source,learner=config[1].learner,
                evidence=result.get('history'),initial=history.release,target=target.release,
                sample=digest(items))
        truth = record(8 if must_renew else 6,raw,meta)
        for method,(pred,extra) in forecasts.items():
            results.append(dict(condition=tag,method=method,prediction=digest(pred),
                                **tally(truth,pred),**extra))
        print(tag,len(seen),sum(truth),[(r['method'],r['fp'],r['tp'],r['hold'])
              for r in results[-4:]],flush=True)
    assert len(groups)==23 and len(seen)==15480 and sum(r['file_pairs'] for r in groups)==1032
    report = dict(engine=engine_id(),groups=groups,measurements=results,criterion=CRITERION,
                  setup_ns=setup,setup_cpu=trained,latest_ns=latest,latest_cpu=latest_cpu,
                  wall_ns=perf_counter_ns()-begin,cpu_ns=process_time_ns()-cpu,peak=peak_bytes())
    with (folder/'results.json').open('x',encoding='utf8',newline='\n') as stream:
        stream.write(pretty(report))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit('supply engine, source archive and fresh output directory')
    run(*(Path(p).resolve() for p in sys.argv[1:]))
