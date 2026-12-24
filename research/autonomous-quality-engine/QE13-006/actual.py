"""Product projection, separate from the frozen oracle. Use Python -I -B."""
from collections import Counter
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns
import csv
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import material
import rules


def independent(k, inputs, docs):
    from quality_engine.reference import Reference
    pinned = {n:material.PINS[k][n] for n in docs}
    return Reference(dict(schema=1,id=k+'-hq17',sources=pinned,cases=inputs), docs)


def checksum(obj):
    return material.fingerprint(json.dumps(obj,sort_keys=True,separators=(',',':')).encode())


def project(row):
    return [row['date'],int(row['quantity']),int(row['won'])]


def calculations(stage, docs):
    import app, legacy
    items = list(rules.teams())
    thousand = list(rules.thousand())
    assert checksum(items)=='c09050c6ec5834e541a9ab88adc36a68c262f0c6f3c05a2a3b745338eea92d92'
    assert checksum(thousand)=='46b02a499e10d631ded2bd19e02319b51fa27e674beda887998a05726d209ed2'
    claims = [dict(index=i,input=row,rule='output',sources=['manual'],kind='derived',
                   expect=list(expected)) for i,(row,expected) in enumerate(items)]
    claims.append(dict(claims[32],sources=['example','manual'],kind='example'))
    ref = independent('team',claims,docs)
    counts, disagreements, controls = Counter(), [], Counter()
    seen = []
    start = perf_counter_ns()
    for i,(x,expected) in enumerate(items):
        old = project(legacy.figure(x.copy()))
        new = project(app.compute(x.copy(),x['branch']))
        seen.append((i,old,new))
        for name,v in (('legacy',old),('current',new)):
            y = ref(i,x,v)
            counts[name+'_'+y.verdict] += 1
            if y.verdict!='PASS':
                disagreements.append((i,name,y.verdict))
        counts['disagree'] += old!=new
    elapsed = perf_counter_ns()-start
    for i,old,new in seen:
        x = items[i][0]
        for j,what in enumerate(['day','quantity','won']):
            both = [v.copy() for v in (old,new)]
            for v in both:
                v[j] = ('2040-01-01' if j==0 else v[j]+1)
            controls[what+'_pair'] += both[0]!=both[1]
            checked = [ref(i,x,v) for v in both]
            controls[what+'_both'] += all(r.verdict=='FAIL' for r in checked)
            controls[what+'_one'] += (old!=both[1] and ref(i,x,old).verdict=='PASS'
                                      and checked[1].verdict=='FAIL')
    source, target = stage/'inputs.csv', stage/'outputs.csv'
    with source.open('x',encoding='utf8',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=thousand[0])
        writer.writeheader()
        writer.writerows(thousand)
    start = perf_counter_ns()
    large = legacy.calculate(source,target)
    new_large = [app.compute(row,'A') for row in app.stage(
        source.read_text(encoding='utf8'),app.INPUT,'A')]
    large_ns = perf_counter_ns()-start
    with target.open(encoding='utf-8-sig',newline='') as f:
        old_large = list(csv.DictReader(f))
    points = []
    for group in (old_large,new_large):
        out = [project(x) for x in group]
        points.append(dict(n=len(out),quantity=sum(x[1] for x in out),won=sum(x[2] for x in out),
                           errors=sum(x!=['2026-01-01',15,152] for x in out)))
    return dict(points=len(items),by_method=dict(counts),errors=disagreements,
                controls=dict(controls),point_32=seen[32],calls=2*len(items),
                trace=checksum(seen),elapsed_ns=elapsed,large_rows=large,large_ns=large_ns,
                large=points,large_calls=dict(legacy_file=1,current_stage=1,current_compute=len(new_large)),
                reference_id=ref.version)


def documents(a,b,scale,variant,text):
    from openpyxl import Workbook
    from pptx import Presentation
    from pptx.util import Inches
    book = Workbook()
    s = book.active
    s.title='지표'
    s.append('번호 지표 대상 전기 당기 단위 이전 현재 소수 분자 분모 고객 판본 공식 담당 반올림'.split())
    s.append(['QA1','수율','A공장','2025년','2026년','%',float(a),float(b),scale,
              None,None,'LAB','V1','입력','X1','반올림'])
    if variant=='display':
        s['H2'].number_format='0'
    if variant=='missing':
        s['H2']=None
    xlsx, pptx = BytesIO(), BytesIO()
    book.save(xlsx)
    book.close()
    deck = Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    for i,line in enumerate(['REVIEW / LAB / V1',text]):
        slide.shapes.add_textbox(Inches(.3),Inches(i+1),Inches(9),Inches(.9)).text=line
    deck.save(pptx)
    return xlsx.getvalue(),pptx.getvalue()


def statements(stage, docs):
    import engine
    import openpyxl,pptx,defusedxml
    items = list(rules.reports())
    assert checksum(items)=='128d53416c8f7413096eba239ce91649293cfac9e5a7ad306710bc2f2657b637'
    items.append(('80','84',1,'%p','missing',items[0][5],'보류'))
    claims = []
    for i,(a,b,scale,mode,kind,text,expect) in enumerate(items):
        uncertain = kind=='true' and a!=b and text.endswith('유지')
        row = dict(index=i,input=[a,b,scale,mode,kind,text],rule='claim',
                   sources=['manual','case'],kind='derived')
        if uncertain:
            row['kind']='unresolved'
        else:
            row['expect']=expect
        if kind=='hand':
            row.update(kind='example',sources=['example','manual'])
        claims.append(row)
    ref = independent('report',claims,docs)
    out, bad, counts, semantic, seen = [],[],Counter(),Counter(),Counter()
    elapsed = internal_ns = 0
    for i,(raw,claim) in enumerate(zip(items,claims,strict=True)):
        a,b,scale,mode,kind,text,expect = raw
        blobs=documents(a,b,scale,kind,text)
        start = perf_counter_ns()
        result = engine.analyze(blobs,'LAB',{})
        elapsed += perf_counter_ns()-start
        row, = result['rows']
        assert row['id']=='S01.D3.P1.1'
        start = perf_counter_ns()
        catalog,_ = engine.register(blobs[0],'LAB')
        status = engine.assess(('k','test',text,''),catalog)['status']
        internal_ns += perf_counter_ns()-start
        x = claim['input']
        for name,v in (('file',row['status']),('statement',status)):
            decision = ref(i,x,v)
            counts[name+'_'+decision.verdict] += 1
            if decision.verdict!='PASS':
                bad.append((i,name,kind,decision.verdict,expect,v))
        seen[kind] += 1
        semantic[expect+'→'+row['status']] += 1
        out.append((i,kind,expect,row['status'],status))
    swaps={'불일치':'일치','일치':'불일치','보류':'일치','미검사':'일치'}
    controls = Counter()
    for i,kind,expect,x,y in out:
        data = claims[i]['input']
        if claims[i]['kind']=='unresolved':
            continue
        both = [swaps[v] for v in (x,y)]
        controls['pair'] += both[0]!=both[1]
        checks = [ref(i,data,v) for v in both]
        controls['both'] += all(r.verdict=='FAIL' for r in checks)
        controls['one'] += x!=both[1] and ref(i,data,x).verdict=='PASS' and checks[1].verdict=='FAIL'
        controls['n'] += 1
    return dict(points=len(items),frozen=len(items)-1,elapsed_ns=elapsed,statement_ns=internal_ns,
                file_calls=len(items),register_and_assess_pairs=len(items),semantic=dict(semantic),
                by_method=dict(counts),differences=bad,by_type=dict(seen),trace=checksum(out),
                reference_id=ref.version,controls=dict(controls),hand=out[-6],dependencies=dict(
                    openpyxl=openpyxl.__version__,pptx=pptx.__version__,defusedxml=defusedxml.__version__))


def main(engine,root,output):
    sys.path.insert(0, str(engine))
    from quality_engine.campaign import engine_id
    from examples.time_exchange import peak_bytes
    output.mkdir(exist_ok=False)
    record = dict(engine=engine_id(),python=sys.version.split()[0], test='QE13-006')
    for k,check in (('team',calculations),('report',statements)):
        with TemporaryDirectory(dir=output) as temp:
            stage = Path(temp)/k
            docs = material.prepare(k,root,stage)
            sys.path.insert(0,str(stage))
            start,cpu = perf_counter_ns(),process_time_ns()
            result = check(stage,docs)
            result.update(wall_ns=perf_counter_ns()-start,cpu_ns=process_time_ns()-cpu,
                          peak_bytes=peak_bytes(),unchanged=material.check(k,stage,root))
            sys.path.pop(0)
            record[k]=result
            print(k,result['by_method'],result['controls'],flush=True)
    with (output/'actual.json').open('x',encoding='utf8',newline='\n') as f:
        print(json.dumps(record,ensure_ascii=False,sort_keys=True,indent=2),file=f)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable checks')
    main(*(Path(v).resolve() for v in sys.argv[1:]))
