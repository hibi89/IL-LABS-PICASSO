"""An operator lifecycle in a generated vault. No network, production or arbitrary input."""
from contextlib import redirect_stdout
from pathlib import Path
import inspect
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from basis import files,inputs
import store_worker as product


DEST = ('baseline','before','after','current')


def call(unit,request):
    with product.core.tx() as c:
        return product.app.handle(c,unit,'lead',unit+'.lead',request)


def setup(n):
    product.service('live','check')
    for unit in ('A','B'):
        data = files(n,unit)
        preview = call(unit,dict(op='preview',**data))
        assert not preview['committed'] and not preview['errors']
        result = call(unit,dict(op='migrate',confirm=True,batch=preview['batch'],**data))
        assert result['committed'] and not result['repeated']
    items = call('A',dict(op='list'))['rows']
    keys = {x['source']['item']:x['key'] for x in items}
    initial = inputs(n,'A')
    assert len(keys)==n
    a,b = [keys[x['item']] for x in initial[:2]]
    prior = call('A',dict(op='approve',key=a,confirm=True,version=1,request='FIRSTAPPROVAL'))
    assert prior['approved'] and prior['version']==2
    old = backup('old')
    for i,(key,version,qty) in enumerate(((a,2,'19'),(b,1,'12'))):
        data = dict(op='save',key=key,source=dict(initial[i],orders=qty),version=version,
                    note='test replacement',request='REPLACE0'+str(i))
        result = call('A',data)
        assert not result['approved'] and result['version']==version+1
    result = call('A',dict(op='approve',key=b,confirm=True,version=2,request='SECONDAPPROVAL'))
    assert result['approved'] and result['version']==3
    latest = backup('latest')
    assert old['sha256']!=latest['sha256']
    return dict(old=old,latest=latest)


def backup(slot):
    point = product.service('live','backup',slot+'.json')
    with Path(slot+'.point').open('x',encoding='utf8') as f:
        json.dump(point,f)
    return dict(point=point['point'],sha256=point['sha256'])


def truth(slot):
    return json.loads(Path(slot+'.point').read_bytes())


def view(home):
    from quality_engine.contracts import digest
    check = product.service(home,'check')
    rows,points = [],set()
    batches = requests = 0
    with product.core.tx() as c:
        for unit in 'AB':
            def read(action):
                return product.app.handle(c,unit,'lead',unit+'.lead',dict(op=action))
            meta = read('restoreInfo')
            points.add(meta['point'])
            batches += len(product.core.all_of(c,unit,'batch:'))
            requests += len(product.core.all_of(c,unit,'once:'))
            items = read('list')['rows']
            assert len(items)==meta['rows']==check['counts'][unit]['rows']
            assert sum(r['result']['won'] for r in items)==meta['won']==check['counts'][unit]['won']
            assert sum(r['result']['quantity'] for r in items)==meta['quantity']
            assert sum(r['approved'] for r in items)==meta['approved']
            previous = {}
            def fields(x):
                return {k:x[k] for k in ('source','result','version','approved')}
            for x in product.core.all_of(c,unit,'history:'):
                previous.setdefault(x['key'],[]).append(fields(x))
            for item in items:
                history = sorted(previous.pop(item['key'],[]),key=lambda x:x['version'])
                rows.append(dict(key=[unit,item['source']['item']],values=dict(fields(item),history=history)))
            assert not previous
    assert len(points)==1
    return dict(point=digest(points.pop()),meta=dict(batches=batches,requests=requests),
                complete=True,rows=rows)


def readback(dest):
    # A staged directory is quarantined. No attempt is made to inspect or resume its contents.
    from hashlib import sha256
    slots = {k:sha256(Path(k+'.json').read_bytes()).hexdigest() for k in ('old','latest')}
    stage = {k:len(list(Path.cwd().glob(k+'.part-*'))) for k in DEST}
    ready = Path(dest).is_dir()
    return dict(slots=slots,stage=stage,published=ready,source=view('live'),
                copy=view(dest) if ready else None)


def restore(dest):
    core = product.core
    slot = 'latest' if dest=='current' else 'old'
    point = truth(slot)
    assert not Path(dest).exists() and not list(Path.cwd().glob(dest+'.part-*'))
    if dest in ('before','after'):
        lines,start = inspect.getsourcelines(core.restore)
        offset, = [i for i,s in enumerate(lines) if s.strip()=='stage.rename(dest)']
        assert lines[offset+1].strip().startswith('print(')
        cutoff = start+offset+int(dest=='after')
        def interrupt(frame,event,arg):
            if frame.f_code is core.restore.__code__ and event=='line' and frame.f_lineno==cutoff:
                with redirect_stdout(sys.__stdout__):
                    product.emit(dict(boundary=dest),71 if dest=='before' else 72)
            return interrupt
        sys.settrace(interrupt)
    try:
        reply = product.service('live','restore',slot+'.json',point['sha256'],dest)
    finally:
        sys.settrace(None)
    assert dest in ('baseline','current')
    assert reply['state']==point['state'] and reply['point']==point['point']
    return dict(boundary='normal')


def compare(dest):
    try:
        answer = product.service('live','compare',dest)
        assert answer['same']
        return dict(same=True)
    except product.core.Fault as e:
        if '행별 차이 2건' in str(e):
            return dict(same=False)
        raise


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5:
        raise SystemExit('only invoked by trial.py')
    marker = sys.stdin.buffer.read(65)
    assert len(marker)==64 and Path('fixture').read_bytes()==marker
    engine,n,op,dest = sys.argv[1:]
    assert dest in DEST
    sys.path[:0] = [str(Path('modules').resolve()),engine]
    import app,core
    assert Path(app.__file__).parent==Path(core.__file__).parent==Path('modules').resolve()
    product.app,product.core = app,core
    if op=='setup':
        out = setup(int(n))
    else:
        out = {'restore':restore,'read':readback,'compare':compare}[op](dest)
    product.emit(out)
