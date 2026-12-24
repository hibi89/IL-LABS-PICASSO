"""Time-separated release probes using previously frozen independent display rules."""
from collections import Counter
from fractions import Fraction
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns,process_time_ns
import sys
import zipfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'QE13-007'))
import historical
from rules import decimal, units

sys.path.insert(0,str(HERE.parent/'QE17-008'))
from files import judge

GROUPS = (('fixed','HQ17','HQ17','mismatch'),('return','R2','R2','mismatch'),
          ('aligned','R2','R2','aligned'),('mixed','R2','R2','mixed'),
          ('late','HQ17','R2','mismatch'))
FORMATS=('General','0','0.0','0%','0.0%')


def make(epoch,start,kind):
    from openpyxl import Workbook
    from pptx import Presentation
    from pptx.util import Inches
    book=Workbook()
    s=book.active
    s.title='지표'
    s.append('번호 지표 대상 전기 당기 단위 이전 현재 소수 분자 분모 고객 판본 공식 담당 반올림'.split())
    deck=Presentation()
    slide=deck.slides.add_slide(deck.slide_layouts[6])

    def line(j,text):
        slide.shapes.add_textbox(Inches(.2),Inches(.15+.43*j),Inches(9.6),Inches(.4)).text=text
    line(0,'REVIEW / LAB / V2')
    records=[]
    for j in range(15):
        q,index=divmod(start+j,5)
        fmt=FORMATS[index]
        a=Fraction((35+epoch)*10+q//40,10)
        aligned=kind=='aligned' or (kind=='mixed' and q%2==1)
        b=Fraction((60+q%40)*100+3+(0 if aligned else 10*(q//40+1)),100)
        label='수율'+str(100+j)
        s.append(['Q'+str(j),label,'A공장','2025년','2026년','%',float(a),
                  float(b/100 if '%' in fmt else b),1,None,None,'LAB','V2','입력','SA','반올림'])
        s['H'+str(2+j)].number_format=fmt
        change=decimal(units(b-a,1),1,True)
        phrase=(f'{label} | A공장 | 2025년 {decimal(units(a,1),1)}% → '
                f'2026년 {decimal(units(b,1),1)}% | {change}%p 상승')
        line(j+1,phrase)
        records.append((a,b,fmt,'S01.D'+str(j+3)+'.P1.1'))
    data,presentation=BytesIO(),BytesIO()
    book.save(data)
    book.close()
    deck.save(presentation)
    return [data.getvalue(),presentation.getvalue()],records


def collect(epoch,archive,seen,name,n=600,kind='mismatch'):
    from quality_engine.contracts import digest
    package,=(archive/'02_기록').glob('*ax300-report_'+name+'/outputs/Delivery.zip')
    assert historical.checksum(package.read_bytes())==historical.REPORTS[name]
    inputs,raw=[],[]
    preparation=execution=0
    with TemporaryDirectory() as folder:
        p=Path(folder)
        with zipfile.ZipFile(package) as z:
            for filename in ('engine.py','shared.py'):
                (p/filename).write_bytes(z.read(filename))
        for key in ('engine','shared'):
            sys.modules.pop(key,None)
        sys.path.insert(0,str(p))
        try:
            import engine
            assert Path(engine.__file__).parent==p
            for start in range(0,n,15):
                before=perf_counter_ns()
                blobs,items=make(epoch,start,kind)
                preparation+=perf_counter_ns()-before
                before=perf_counter_ns()
                observations=engine.analyze(blobs,'LAB',{})['rows']
                execution+=perf_counter_ns()-before
                by_key={r['id']:r['status'] for r in observations}
                assert len(observations)==len(by_key)==15
                for a,b,fmt,k in items:
                    ident=digest([str(a),str(b),fmt])
                    assert ident not in seen
                    seen.add(ident)
                    score=.9 if fmt in ('0','0%') else .1
                    inputs.append(dict(id=ident,score=score))
                    raw.append((b,fmt,by_key[k]))
        finally:
            sys.path.pop(0)
        with zipfile.ZipFile(package) as z:
            for filename in ('engine.py','shared.py'):
                assert (p/filename).read_bytes()==z.read(filename)
    assert historical.checksum(package.read_bytes())==historical.REPORTS[name]
    return inputs,raw,dict(epoch=epoch,version=name,digest=digest(inputs),file_pairs=n//15,kind=kind,
                            prep_ns=preparation,analyze_ns=execution,results=dict(Counter(x[2] for x in raw)))



def run(engine,archive,folder):
    sys.path.insert(0,str(engine))
    from examples.time_exchange import peak_bytes
    from examples.window_study import timed,tally
    from quality_engine.campaign import engine_id
    from quality_engine.contracts import digest,pretty
    from quality_engine.drift import Panel
    from quality_engine.recurrence import apply,choose,prepare
    from quality_engine.risk import triage
    folder.mkdir(exist_ok=False)
    for v in ('R3','HQ17'):
        path,=(archive/'02_기록').glob('*ax300-report_'+v+'/outputs/사례.txt')
        assert historical.checksum(path.read_bytes())=='0eacb458566b62d6d9e4dd2593a81a77ec5e51fa703829255d4148bfb2153123'
    panels,groups,rows,seen = [],[],[],set()
    start,cpu = perf_counter_ns(),process_time_ns()

    def train(epoch,version,n=600,kind='mismatch'):
        data,labels,meta=collect(epoch,archive,seen,version,n,kind)
        truth=list(judge(labels))
        groups.append(dict(meta,n=n,positive=sum(truth),labels=digest(truth)))
        return Panel(min(epoch,4),[dict(r,label=y) for r,y in zip(data,truth,strict=True)])

    for t,v in enumerate(('R2','R2','R3','R3')):
        panels.append(train(t,v))
    bank,setup,training=timed(lambda:prepare([(panels[0],panels[1]),(panels[2],panels[3])],
                                            bins=2,minimum=30,percent=4))
    for i,(condition,early,now,kind) in enumerate(GROUPS):
        pilot=train(4+2*i,early,120,kind)
        picked={}
        for key in ('score','loss','checked'):
            picked[key]=timed(lambda:choose(bank,pilot,as_of=5,max_age=6,rule=key))
        items,raw,meta=collect(5+2*i,archive,seen,now,600,kind)
        estimates={}
        for j,name in enumerate(('old','recent')):
            p=bank[j]
            result,w,c=timed(lambda:triage(p.model,p.gate,items))
            estimates[name]=result['guarded'],dict(selected=j,select_ns=0,select_cpu=0,
                                                  apply_ns=w,apply_cpu=c,labels=1200,history=None)
        for key,(selected,elapsed,used) in picked.items():
            pred,w,c=timed(lambda:apply(*selected,items,at=5))
            estimates[key]=pred['guarded'],dict(selected=selected[-1].selected,
                select_ns=elapsed,select_cpu=used,apply_ns=w,apply_cpu=c,
                labels=2520,history=pred['history'])
        truth=list(judge(raw))
        groups.append(dict(meta,n=600,positive=sum(truth),labels=digest(truth)))
        for method,(values,extra) in estimates.items():
            m=tally(truth,values)
            rows.append(dict(condition=condition,method=method,**m,**extra,prediction=digest(values)))
        print(condition,len(seen),sum(truth),[(m['method'],m['fp'],m['tp'],m['hold'])
              for m in rows[-5:]],flush=True)
    assert len(seen)==6000 and sum(g['file_pairs'] for g in groups)==400
    data=dict(engine=engine_id(),groups=groups,measurements=rows,versions={
              v:historical.REPORTS[v] for v in ('R2','R3','HQ17')},setup_ns=setup,setup_cpu=training,
              wall_ns=perf_counter_ns()-start,cpu_ns=process_time_ns()-cpu,peak=peak_bytes())
    with (folder/'results.json').open('x',encoding='utf8',newline='\n') as f:
        f.write(pretty(data))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit('enable assertions')
    run(*(Path(p).resolve() for p in sys.argv[1:]))
