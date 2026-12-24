"""Windows local-only fixture factories. No expected values or production data."""
import csv
from contextlib import contextmanager
from datetime import datetime
from hashlib import sha256
from io import StringIO
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from quality_engine.explore import Rejected


@contextmanager
def fixture(name, root):
    root = Path(root).resolve()
    if name.startswith(('md','pilot')):
        folder, = (root/'source'/name/'products').iterdir()
        sys.path.insert(0, str(folder))
        public = folder/'tests/public'
    else:
        sys.path.insert(0, str(root/'wd'))
    if name.startswith('md'):
        sys.path.insert(0, str(folder/'src'))
        from src.engine import reconcile, FIELDS
        files = {k:(k+'.csv',(public/(k+'.csv')).read_bytes()) for k in FIELDS}
        tables = {k:list(csv.DictReader(StringIO(b.decode('utf-8-sig'))))
                  for k,(_,b) in files.items()}
        # Different ledger schemas are evaluated separately.
        def group(k):
            records = tables[k]
            def run(i,x):
                x = dict(x)
                cut = x.pop('cut')
                stream = StringIO()
                writer = csv.DictWriter(stream,fieldnames=list(records[0]))
                writer.writeheader()
                ident = records[i]['row_id']
                writer.writerows(r if t!=i else dict(x,row_id=ident)
                                 for t,r in enumerate(records))
                try:
                    out = reconcile({**files,k:(files[k][0],stream.getvalue().encode())},cut)
                except ValueError as e:
                    if any(word in str(e) for word in ('날짜','십진수','정밀도')):
                        raise Rejected from e
                    raise
                match = next((r for r in out['results'] if any(
                    v['source']==k and v['row_id']==ident for v in r['rows'])),{})
                return dict(match,total=out['total'])
            seeds = [dict({a:b for a,b in r.items() if a!='row_id'},cut='2026-12-20') for r in records]
            return k,run,seeds
        yield [group(k) for k in tables]
        return
    if name.startswith('pilot'):
        from src.accept import HTTP, bundle, test_roster
        queries = list(csv.DictReader(StringIO((public/'queries.csv').read_text(encoding='utf-8-sig'))))
        rows = [{k:v for k,v in r.items() if k not in ('actor','case_id')} for r in queries]
        with TemporaryDirectory() as tmp:
            api = HTTP(Path(tmp)/'local',test_roster(public)).setup()
            api.publish(bundle(public))
            def run(i,x):
                api.as_user(queries[i]['actor'])
                code, y = api.post('search',{**queries[i],**x})
                if 400 <= code < 500:
                    raise Rejected
                if code != 200:
                    raise RuntimeError(code)
                return y
            yield [('search',run,rows)]
        return
    if name == 'onto':
        sys.path.insert(0,str(root/'source/onto-src'))
        from backend.app.services.ontoinsight_p50 import verify_synthetic_kpis
        rows = [{**{f's{j}':100+10*i+3*j for j in range(3)},
                 **{f'r{j}':(i+j)%10+1 for j in range(3)}} for i in range(20)]
        def run(i,x):
            f = StringIO()
            writer = csv.writer(f)
            writer.writerow(['order_id','sales','refund'])
            writer.writerows((f'sample-{j}',x[f's{j}'],x[f'r{j}']) for j in range(3))
            b = f.getvalue().encode()
            try:
                return verify_synthetic_kpis(b,expected_sha256=sha256(b).hexdigest())['kpis']
            except ValueError as e:
                raise Rejected from e
    elif name == 'desk':
        from worknova_desk.core import Desk, DeskError
        rows = [dict(q1=i%5+1,p1=101+17*i,q2=1+i%4,p2=503+i*31,
                     q3=i%3+1,p3=71+i*13,tax=bool(i%2)) for i in range(20)]
        def run(i,x):
            items = [dict(description=str(j),quantity=x[f'q{j}'],unit_krw=x[f'p{j}'])
                     for j in range(1,4)]
            try:
                lines,total,tax = Desk._priced_items(items,x['tax'])
            except DeskError as e:
                raise Rejected from e
            return dict(subtotal=total,vat=tax,**{f'line{j}':v['line_total_krw']
                                                   for j,v in enumerate(lines)})
    elif name == 'bid':
        from bidax.core import validate_notice,evaluate,KST
        rows = [dict(region=['서울','부산','전국'][i%3], area=['서울','부산'][i%2],
                     code=['A','B','C'][i%3],license=['B','C'][i%2],minimum=100+i,
                     maximum=98+i+i%6,expiry=f'2026-12-{20+i%10:02}') for i in range(20)]
        def run(i,x):
            try:
                notice = validate_notice(dict(notice_no='sample',revision='01',title='synthetic',
                    issuer='test',category='goods',deadline='2026-12-27T12:00:00+09:00',
                    source_url='https://www.g2b.go.kr/',regions=[x['region']],license_codes=[x['code']],
                    required_documents=['doc'],budget_min_krw=x['minimum']))
                company = dict(company='demo',regions=[x['area']],license_codes=[x['license']],
                               documents={'doc':x['expiry']},max_budget_krw=x['maximum'])
                return evaluate(notice,company,datetime(2026,12,24,12,tzinfo=KST))
            except ValueError as e:
                raise Rejected from e
    else:
        raise ValueError('unknown fixture')
    yield [(name,run,rows)]
