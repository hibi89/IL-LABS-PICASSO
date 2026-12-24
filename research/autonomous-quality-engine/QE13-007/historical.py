"""Two fixed, historical evaluations. No live files, accounts or server."""
from contextlib import closing
from hashlib import sha256
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns
import csv
import json
import re
import sqlite3
import sys
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'QE13-006'))
import actual

ORDERS = {
    'prev':'5813215deb5844dd66c14f3475ec3b1a60202976',
    'fixed':'f2a37c41f9f5a9363bb84e5362f3b4c52f329fa4',
    'current':'ac0aecdd36ca4eca0e8e14a9cb30cdb4ff164e45'}
REPORTS = {
    'R1':'7483090d1e29f2b0d2b6769cf87b7c69ee93fb666bd1c8908ef1f4c3b60d52e7',
    'R2':'2c1a09b24797a2e260a9e739504af5d78cdd7058d6bdd452e0f57f4b372adba4',
    'R3':'eb6f38a40d0f79db95023b9a443dfdc8a02d704538c5c4b2050388c74c8d512b',
    'HQ17':'a82fddaf72deb4c327ffe42d2f4ab83e0675dfd629cfd80284ac5628c124e7b9'}


def checksum(x):
    return sha256(x).hexdigest()


def compile_reference(material,inputs):
    from quality_engine.reference import Reference
    spec = dict(schema=1,id='archive',sources={'review':checksum(material)},cases=inputs)
    return Reference(spec,{'review':material})


def review_row(index,x,expect,rule,kind='example'):
    return dict(index=index,input=x,expect=expect,rule=rule,sources=['review'],kind=kind)


# In generated OOXML only, normalize packaging times before reusing the same file.
def stable(blob):
    out=BytesIO()
    with zipfile.ZipFile(BytesIO(blob)) as z, zipfile.ZipFile(out,'w') as w:
        for name in sorted(z.namelist()):
            data=z.read(name)
            if name=='docProps/core.xml':
                data=re.sub(rb'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z',b'2026-01-01T00:00:00Z',data)
            w.writestr(zipfile.ZipInfo(name),data,compress_type=zipfile.ZIP_DEFLATED)
    return out.getvalue()


def report_cases():
    from openpyxl import load_workbook
    for key,fmt,value,out in (('hidden_integer','0',84.44,'보류'),
                              ('hidden_percent','0%',.8444,'보류'),
                              ('general','General',84.44,'일치'),('one_place','0.0',84.44,'일치'),
                              ('percent_place','0.0%',.8444,'일치')):
        text='수율 | A공장 | 2025년 80% → 2026년 84.4% | +4.4%p 상승'
        x,y=actual.documents('80','84.44',1,'hand',text)
        book=load_workbook(BytesIO(x))
        cell=book['지표']['H2']
        cell.value=value
        cell.number_format=fmt
        stream=BytesIO()
        book.save(stream)
        book.close()
        yield key,[stream.getvalue(),y],out
    for key,a,b,text,out in (
        ('zero','0','4','수율 | A공장 | 2025년 0% → 2026년 4% | +4% 증가','보류'),
        ('sign','80','84','수율 | A공장 | 2025년 80% → 2026년 84% | -4%p 하락','불일치'),
        ('relative','80','84','수율 | A공장 | 2025년 80% → 2026년 84% | +5% 증가','일치')):
        yield key,list(actual.documents(a,b,1,key,text)),out


def report_checks(module,cases,reference,cost):
    rows=[]
    for i,(name,blobs,expected) in enumerate(cases):
        start=perf_counter_ns()
        response=module.analyze(blobs,'LAB',{})
        cost['analyze']+=perf_counter_ns()-start
        row,=response['rows']
        status=row['status']
        start=perf_counter_ns()
        judged=reference(i,[checksum(x) for x in blobs],status)
        cost['review']+=perf_counter_ns()-start
        rows.append(dict(case=name,expected=expected,observed=status,verdict=judged.verdict))
    return rows


def adapted_files(files,indices,mutate):
    name,source=files['receipts']
    if indices is None and not mutate:
        return files
    table=csv.DictReader(StringIO(source.decode('utf-8-sig')))
    data=StringIO(newline='')
    writer=csv.DictWriter(data,fieldnames=table.fieldnames)
    writer.writeheader()
    changes={'R1001':('60','59'),'R1014':('3','4')}
    for row in table:
        if indices is not None and row['row_id'] not in indices:
            continue
        if mutate and row['row_id'] in changes:
            old,new=changes[row['row_id']]
            assert row['qty']==old
            row['qty']=new
        writer.writerow(row)
    return dict(files,receipts=(name,data.getvalue().encode('utf-8-sig')))


def workbook(data):
    """Supply an in-memory fixture for the product's workbook writer and read it back."""
    from openpyxl import load_workbook
    import continuity,report
    body=dict(id=1,signature='fixture',cut=data['cut'],policy=1,user='TEST',
              t='2026-12-20',previous=None,meta=json.dumps(data['meta']),
              excluded=json.dumps(data['excluded']))
    with closing(sqlite3.connect(':memory:')) as c:
        c.row_factory=sqlite3.Row
        continuity.setup_controls(c)
        c.execute('CREATE TABLE events(seq INTEGER PRIMARY KEY, bid INTEGER)')
        c.execute('CREATE TABLE items (bid INTEGER, body TEXT, stage TEXT, owner TEXT, due TEXT, revision INTEGER)')
        for r in data['results']:
            c.execute('INSERT INTO items VALUES(1,?,?,?,?,0)',(json.dumps(r),'미검토','',''))
        out=BytesIO()
        report.report(c,body,out)
    w=load_workbook(BytesIO(out.getvalue()),read_only=True,data_only=True)
    rows=list(w['요약'].values)
    w.close()
    caption,=[r[4] for r in rows if r[0]=='receipts']
    details=[list(r[1:5]) for r in rows if r[0]==continuity.KINDS['receipts'] and r[1] in ('EA','BOX')]
    return str(caption),details


def order_inputs(data):
    for selection,units in (('full',None),('two',['R1001','R1014']),
                            ('ea',['R1001']),('box',['R1014'])):
        for change in (False,True):
            files=adapted_files(data,units,change)
            expected=[]
            if units is None or 'R1001' in units:
                before=577 if units is None else 60
                a=before-int(change)
                after=4 if units is None else 0
                expected.append(['EA',a,a-after,after])
            if units is None or 'R1014' in units:
                b=(7 if units is None else 3)+int(change)
                expected.append(['BOX',b,b,0])
            yield selection+('-changed' if change else ''),files,expected


def order_checks(module,cases,reference,cost):
    rows=[]
    for i,(name,files,expected) in enumerate(cases):
        start=perf_counter_ns()
        data=module.reconcile(files,'2026-12-20')
        cost['calculate']+=perf_counter_ns()-start
        item=data['meta']['receipts']
        preview=[[v['uom'],int(v['all']),int(v['included']),int(v['excluded'])]
                 for v in item.get('quantities',())]
        # The old scalar cannot prove individual unit totals. Never infer a missing split.
        start=perf_counter_ns()
        caption,details=workbook(data)
        cost['workbook']+=perf_counter_ns()-start
        start=perf_counter_ns()
        ident=[checksum(files[p][1]) for p in sorted(files)]
        matches=[reference(i,ident,v).verdict for v in (preview,details)]
        cost['review']+=perf_counter_ns()-start
        rows.append(dict(case=name,preview=preview,scalar=item.get('qty'),caption=caption,
                         details=details,checks=matches,net=data['total']['net'],
                         decisions=data['total']['total']))
    return rows


def check_version(src,modules,prefix,version,cases,check,reference):
    for module in ('engine','report','shared','store','continuity','columns'):
        sys.modules.pop(module,None)
    with TemporaryDirectory() as directory:
        p=Path(directory)
        with zipfile.ZipFile(src) as z:
            for name in modules:
                (p/name).write_bytes(z.read(prefix+name))
        hashes={n:checksum((p/n).read_bytes()) for n in modules}
        sys.path.insert(0,str(p))
        try:
            import engine
            assert Path(engine.__file__).parent==p
            outputs=[]
            timing=[]
            cost=dict(analyze=0,calculate=0,workbook=0,review=0)
            for _ in range(2):
                t,cpu=perf_counter_ns(),process_time_ns()
                outputs.append(check(engine,cases,reference,cost))
                timing.append([perf_counter_ns()-t,process_time_ns()-cpu])
            assert outputs[0]==outputs[1]
            assert hashes=={n:checksum((p/n).read_bytes()) for n in modules}
            return dict(version=version,modules=hashes,rows=outputs[0],timing_ns=timing,cost_ns=cost,
                        repeated=True,unchanged=True,reference_id=reference.version)
        finally:
            sys.path.pop(0)


def presentation(archive):
    def location(v):
        path,=(archive/'02_기록').glob('*ax300-report_'+v+'/outputs')
        return path
    review=(location('R3')/'사례.txt').read_bytes()
    assert checksum(review)=='0eacb458566b62d6d9e4dd2593a81a77ec5e51fa703829255d4148bfb2153123'
    cases=[(k,[stable(b) for b in blobs],e) for k,blobs,e in report_cases()]
    reference=compile_reference(review,[
        review_row(i,[checksum(v) for v in blobs],expected,'claim','example' if i<2 else 'derived')
        for i,(_,blobs,expected) in enumerate(cases)])
    results={}
    for name,pin in REPORTS.items():
        file=location(name)/'Delivery.zip'
        assert checksum(file.read_bytes())==pin
        results[name]=check_version(file,['engine.py','shared.py'],'',pin,cases,report_checks,reference)
        assert checksum(file.read_bytes())==pin
        assert [r['verdict'] for r in results[name]['rows']]==(['FAIL']*2+['PASS']*6 if name in ('R1','R2') else ['PASS']*8)
        print(name,[r['observed'] for r in results[name]['rows']],flush=True)
    return results


def quantities(folder,acceptance):
    source=acceptance.read_bytes()
    assert checksum(source)=='48c981ed1f34a1ea1b9a341776651f64f5cb81140f9a24ec836dcf9c8082be15'
    prefix='products/009-settlement/'
    results={}
    for name,pin in ORDERS.items():
        file=folder/(name+'.zip')
        before=checksum(file.read_bytes())
        with zipfile.ZipFile(file) as z:
            assert z.comment.decode()==pin
            data={k:(k+'.csv',z.read(prefix+'tests/public/'+k+'.csv'))
                  for k in ('receipts','invoices','orders')}
        if not results:
            fixed=data
            cases=list(order_inputs(data))
            reference=compile_reference(source,[
                review_row(i,[checksum(files[p][1]) for p in sorted(files)],expect,'unit',
                           'example' if i<2 else 'derived')
                for i,(_,files,expect) in enumerate(cases)])
        assert fixed==data
        results[name]=check_version(file,['engine.py','store.py','report.py','continuity.py','columns.py'],
                                    prefix+'src/',pin,cases,order_checks,reference)
        assert checksum(file.read_bytes())==before
        rows=results[name]['rows']
        assert all(r['checks']==(['FAIL','FAIL'] if name=='prev' else ['PASS','PASS']) for r in rows)
        assert [(r['net'],r['decisions']) for r in rows[:2]]==[(110801,25),(133551,25)]
        assert [(rows[j]['caption']==rows[j+1]['caption']) for j in (0,2,4,6)]==[name=='prev']*2+[False,False]
        print(name,[(r['caption'],r['net'],r['checks']) for r in results[name]['rows'][:2]],flush=True)
    return results


def main(engine,archive,folder,acceptance,libs,output):
    sys.path.insert(0,str(engine))
    sys.path.append(str(libs))
    from quality_engine.campaign import engine_id
    from examples.time_exchange import peak_bytes
    result=dict(engine=engine_id(),python=sys.version.split()[0])
    output.mkdir(exist_ok=False)
    for key,fn in [('report',lambda:presentation(archive)),('orders',lambda:quantities(folder,acceptance))]:
        start=perf_counter_ns()
        result[key]=fn()
        result[key+'_end_to_end_ns']=perf_counter_ns()-start
        result[key+'_peak_bytes']=peak_bytes()
    with (output/'records.json').open('x',encoding='utf8',newline='\n') as f:
        print(json.dumps(result,ensure_ascii=False,indent=2,sort_keys=True),file=f)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable checks')
    main(*(Path(p).resolve() for p in sys.argv[1:]))
