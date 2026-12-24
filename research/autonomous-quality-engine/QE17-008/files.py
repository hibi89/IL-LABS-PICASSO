"""Cross-version exercise. Synthetic time indexes do not represent deployments."""
from collections import Counter
from fractions import Fraction
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns,process_time_ns
import json
import sys
import zipfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'QE13-007'))
import historical
from rules import decimal, units

GROUPS=('R1','R2','R2','R3','R3','R3','HQ17','R2','R2')
FORMATS=('General','0','0.0','0%','0.0%')


def make(epoch,start):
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
        a=Fraction((20+epoch)*10+q//40,10)
        b=Fraction((60+q%40)*100+4+(0 if epoch==7 else 10*(q//40+1)),100)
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


def collect(epoch,archive,seen):
    from quality_engine.contracts import digest
    name=GROUPS[epoch]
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
            for start in range(0,1200,15):
                before=perf_counter_ns()
                blobs,items=make(epoch,start)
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
    return inputs,raw,dict(epoch=epoch,version=name,digest=digest(inputs),file_pairs=80,
                            prep_ns=preparation,analyze_ns=execution,results=dict(Counter(x[2] for x in raw)))


def judge(raw):
    for b,fmt,actual in raw:
        places=0 if fmt in ('0','0%') else 1
        display=b if fmt=='General' else Fraction(units(b,places),10**places)
        expected='보류' if units(display,1)!=units(b,1) else '일치'
        yield actual!=expected


def assess(epochs,spec,truth):
    from quality_engine.calibration import metrics
    from quality_engine.contracts import digest
    rows=[]
    for name,record in spec.items():
        n,train,elapsed,news,forecast=record
        measured=metrics(truth,forecast)
        count=measured['tn']+measured['fp']+measured['held_negative']
        rows.append(dict(epoch=epochs,method=name,labels=n,prepare_ns=train,apply_ns=elapsed,
                         signals=news,forecast=digest(forecast),
                         overall_fpr=measured['fp']/count if count else None,**measured))
    return rows


def forecast(panels,epoch,items):
    from quality_engine.calibration import fit
    from quality_engine.drift import apply,refresh
    from quality_engine.risk import decided_gate,triage
    answer={}
    names=['original','old'] if epoch in (3,7) else ['original','old','expired','new']
    for method in names:
        start=perf_counter_ns()
        if method=='original':
            model=fit(panels[1].rows,bins=2,minimum=30)
            gate=decided_gate(model,panels[2].rows)
            fit_ns=perf_counter_ns()-start
            start=perf_counter_ns()
            scores=triage(model,gate,items)
            n,news=2400,None
        else:
            a,b=(4,5) if method=='new' else (1,2)
            fitted=refresh(panels[0],panels[a],panels[b],as_of=epoch,
                           max_age=2 if method=='expired' else 8,bins=2,minimum=30)
            fit_ns=perf_counter_ns()-start
            start=perf_counter_ns()
            scores=apply(*fitted,items,at=epoch)
            n,news=3600,scores['history']
        answer[method]=n,fit_ns,perf_counter_ns()-start,news,scores['guarded']
    return answer


def run(engine,archive,output):
    sys.path.insert(0,str(engine))
    from quality_engine.campaign import engine_id
    from quality_engine.drift import Panel
    from quality_engine.contracts import digest
    from examples.time_exchange import peak_bytes
    output.mkdir(exist_ok=False)
    for version in ('R3','HQ17'):
        source,=(archive/'02_기록').glob('*ax300-report_'+version+'/outputs/사례.txt')
        assert historical.checksum(source.read_bytes())=='0eacb458566b62d6d9e4dd2593a81a77ec5e51fa703829255d4148bfb2153123'
    rows,groups,panels,seen=[],[],{},set()
    wall,cpu=perf_counter_ns(),process_time_ns()
    for epoch in range(9):
        inputs,raw,context=collect(epoch,archive,seen)
        forecasts=forecast(panels,epoch,inputs) if epoch in (3,6,7,8) else {}
        truth=list(judge(raw))
        if not forecasts:
            panels[epoch]=Panel(epoch,[dict(x,label=y) for x,y in zip(inputs,truth,strict=True)])
        else:
            rows.extend(assess(epoch,forecasts,truth))
        groups.append(dict(context,positive=sum(truth),n=len(truth),labels=digest(truth)))
        print(epoch,context['version'],len(seen),sum(truth),context['results'],flush=True)
    assert len(seen)==10800 and len(rows)==12
    assert all(r['total']==1200 for r in rows)
    result=dict(engine=engine_id(),versions=historical.REPORTS,groups=groups,metrics=rows,
                wall_ns=perf_counter_ns()-wall,cpu_ns=process_time_ns()-cpu,peak=peak_bytes())
    with (output/'versions.json').open('x',encoding='utf8',newline='\n') as f:
        print(json.dumps(result,ensure_ascii=False,indent=2,sort_keys=True),file=f)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('enable assertions')
    run(*(Path(p).resolve() for p in sys.argv[1:]))
