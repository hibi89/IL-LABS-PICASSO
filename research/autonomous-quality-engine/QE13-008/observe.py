"""Generate and read local synthetic files. Never edit an original workbook."""
from collections import Counter
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns,process_time_ns
from xml.etree import ElementTree as ET
import sys
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from proof import check,sha,cases

NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
SHEET = 'xl/worksheets/sheet1.xml'


def cells(raw):
    root = ET.fromstring(raw)
    return root,{c.attrib['r']:c for c in root.iter(NS+'c')}


def rewrite(data,records):
    """Use the exact frozen decimal XML rather than a float round trip through a writer."""
    stream = BytesIO()
    with zipfile.ZipFile(BytesIO(data)) as z, zipfile.ZipFile(stream,'w',zipfile.ZIP_DEFLATED) as out:
        for name in z.namelist():
            raw = z.read(name)
            if name==SHEET:
                root,mapping = cells(raw)
                for r in records:
                    for key,value in zip('GH',r['fields'][6:8]):
                        cell = mapping[key+str(r['row'])]
                        assert cell.attrib.get('t','n')=='n'
                        node = cell.find(NS+'v')
                        assert node is not None
                        node.text = value
                raw = ET.tostring(root,encoding='utf-8')
            out.writestr(name,raw)
    return stream.getvalue()


def make(obj,records):
    from openpyxl import Workbook
    from pptx import Presentation
    from pptx.util import Inches
    book = Workbook()
    s = book.active
    s.title = '지표'
    s.append(obj['headers'])
    deck = Presentation()
    page = deck.slides.add_slide(deck.slide_layouts[6])

    def line(j,phrase):
        box = page.shapes.add_textbox(Inches(.2),Inches(.15+.43*j),Inches(9.6),Inches(.4))
        box.text = phrase
    line(0,obj['heading'])
    for i,r in enumerate(records):
        assert r['row']==2+i
        row = r['fields'][:]
        row[6] = 0
        row[7] = '='+r['formula'] if r['formula'] else 0
        s.append(row)
        s[r['source']].number_format = r['fmt']
        line(i+1,r['phrase'])
    excel,slide = BytesIO(),BytesIO()
    book.save(excel)
    book.close()
    deck.save(slide)
    blobs = [rewrite(excel.getvalue(),records),slide.getvalue()]
    verify_files(obj,records,blobs)
    return blobs


def verify_files(obj,records,blobs):
    from openpyxl import load_workbook
    from pptx import Presentation
    with zipfile.ZipFile(BytesIO(blobs[0])) as z:
        _,mapping = cells(z.read(SHEET))
    book = load_workbook(BytesIO(blobs[0]),data_only=False)
    deck = Presentation(BytesIO(blobs[1]))
    assert len(deck.slides)==1 and book.sheetnames==['지표']
    s = book.active
    lines = list(deck.slides[0].shapes)
    assert len(lines)==1+len(records) and lines[0].text==obj['heading']
    assert [c.value for c in s[1]]==obj['headers'] and s.max_row==1+len(records)
    for r,shape in zip(records,lines[1:],strict=True):
        row = r['row']
        assert shape.text==r['phrase'] and 'S01.D'+str(shape.shape_id)+'.P1.1'==r['location']
        assert s[r['source']].number_format==r['fmt']
        original = r['fields']
        for i,c in enumerate(s[row]):
            if i not in (6,7):
                assert c.value==original[i]
            else:
                cell = mapping[c.coordinate]
                assert cell.find(NS+'v').text==original[i]
                formula = cell.find(NS+'f')
                assert (formula.text if formula is not None else None)==(r['formula'] if i==7 else None)
                if formula is not None:
                    assert c.data_type=='f' and c.value=='='+r['formula']
    book.close()


@contextmanager
def local_reader(package,adjust=None):
    with TemporaryDirectory() as folder:
        p = Path(folder)
        with zipfile.ZipFile(package) as z:
            originals = {name:z.read(name) for name in ('engine.py','shared.py')}
        sources = originals.copy()
        if adjust is not None:
            sources = adjust(sources)
        for filename,raw in sources.items():
            (p/filename).write_bytes(raw)
        saved = {k:sys.modules.pop(k,None) for k in ('engine','shared')}
        sys.path.insert(0,str(p))
        try:
            import engine
            assert Path(engine.__file__).parent==p
            yield engine
        finally:
            sys.path.pop(0)
            for k,m in saved.items():
                sys.modules.pop(k,None)
                if m is not None:
                    sys.modules[k]=m
            assert all((p/name).read_bytes()==raw for name,raw in sources.items())
            assert sha(package.read_bytes())==cases.PACKAGE


def read(reader,records,blobs):
    rows = reader.analyze(blobs,'LAB',{})['rows']
    mapping = {r['id']:r for r in rows}
    wanted = {r['location'] for r in records}
    assert len(mapping)==len(rows)==len(records) and mapping.keys()==wanted, (list(mapping)[:8],len(rows))
    observations = []
    for r in records:
        found = mapping[r['location']]['status']
        assert found in ('일치','불일치','보류')
        observations.append(dict(family=r['family'],id=r['id'],location=r['location'],
                                 trial=r['trial'],expected=r['expect'],observed=found))
    return observations


def counts(samples):
    return dict(Counter(r['expected']+' / '+r['observed'] for r in samples))


def execute(obj,package,adjust=None):
    from examples.time_exchange import peak_bytes
    from quality_engine.contracts import digest
    all_rows,stats = [],[]
    with local_reader(package,adjust) as target:
        for name in ('display','ratio'):
            source = obj[name]
            for i in range(0,len(source),15):
                records = source[i:i+15]
                start,cpu = perf_counter_ns(),process_time_ns()
                blobs = make(obj,records)
                middle,ready = perf_counter_ns(),process_time_ns()
                observed = read(target,records,blobs)
                end,done = perf_counter_ns(),process_time_ns()
                stats.append(dict(family=name,group=i//15,count=len(records),source=digest(records),
                                  observations=digest(observed),setup_ns=middle-start,check_ns=end-middle,
                                  setup_cpu=ready-cpu,check_cpu=done-ready,peak_bytes=peak_bytes()))
                all_rows.extend(observed)
    return all_rows,stats


def run(engine,archive,folder):
    obj,package,header = check(engine,archive)
    from quality_engine.campaign import engine_id
    from quality_engine.contracts import digest,pretty
    from examples.paired import save
    folder.mkdir(exist_ok=False)
    rows,stats = execute(obj,package)
    save(folder/'observations.csv',rows)
    save(folder/'timing.csv',stats)
    summary = dict(engine=engine_id(),evidence=header,measured=len(rows),file_pairs=len(stats),
                   observations=digest(rows),counts=counts(rows),
                   mismatches=[(r['family'],r['id']) for r in rows
                               if r['expected'] not in ('미판정',r['observed'])])
    (folder/'summary.json').write_text(pretty(summary),encoding='utf8')
    print(len(rows),len(stats),summary['counts'],'mismatches',len(summary['mismatches']))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit('arguments: engine checkout, archive root, new output folder')
    run(*(Path(s).resolve() for s in sys.argv[1:]))
