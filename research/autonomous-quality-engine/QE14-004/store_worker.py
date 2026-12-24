"""One operation or one read in a child process using an isolated generated store."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from time import process_time_ns
import json
import os
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from state_model import payload, project, source


class Cancelled(Exception):
    pass


def emit(result,exit_code=0):
    from examples.time_exchange import peak_bytes
    packet = dict(result=result,cpu=process_time_ns(),peak=peak_bytes())
    print(json.dumps(packet,ensure_ascii=True),flush=True)
    if exit_code:
        os._exit(exit_code)


def reply(kind='APPLIED',point='done'):
    return dict(kind=kind,point=point)


def service(home,action,*params):
    # Use the application's CLI dispatcher for its normal offline lifecycle.
    assert action in ('init','backup','restore','check','compare')
    out = StringIO()
    previous = sys.argv
    sys.argv = ['app.py',action,*params,'--home',home]
    try:
        with redirect_stdout(out):
            core.service(app)
    finally:
        sys.argv = previous
    return json.loads(out.getvalue()) if action!='init' else None


def review(home):
    if not Path(home).exists():
        return None
    check = service(home,'check')
    rows, batches, requests = [],0,0
    with core.tx() as c:
        for u in 'AB':
            info = app.handle(c,u,'lead',u+'.lead',dict(op='restoreInfo'))
            if home=='live':
                assert info['point'] is None
            else:
                assert info['point']==meta()['point']
            batches += len(core.all_of(c,u,'batch:'))
            requests += len(core.all_of(c,u,'once:'))
            past = {}
            for x in core.all_of(c,u,'history:'):
                past.setdefault(x['key'],[]).append([x[k] for k in ('source','result','version','approved')])
            group = app.handle(c,u,'lead',u+'.lead',dict(op='list'))['rows']
            assert len(group)==check['counts'][u]['rows']==info['rows']
            assert sum(x['result']['won'] for x in group)==info['won']==check['counts'][u]['won']
            for x in group:
                rows.append([x['source'],x['result'],x['version'],x['approved'],past.pop(x['key'],[])])
            assert not past
    return project(rows,batches,requests,home!='live')


def meta():
    return json.loads(Path('point.json').read_text(encoding='utf8'))


def read_all():
    backup = Path('snapshot.json')
    valid = backup.is_file()
    if valid:
        assert core.sha(backup.read_bytes())==meta()['sha256']
    return dict(backup=valid,**{k:review(k) for k in ('live','first','second')})


def transact(n,op):
    home = 'second' if op=='edit-copy' else 'live'
    service(home,'check')
    u = 'B' if op in ('preview-b','migrate-b','edit-copy') else 'A'
    if op in ('edit-live','retry-edit','stale','edit-copy'):
        amount = '20' if u=='B' else '19' if op=='stale' else '18'
        row = dict(source(n,u)[0],orders=amount)
        d = dict(op='save',source=row,version=1,request='REQUEST02' if op=='stale' else 'REQUEST01',
                 note='adjust synthetic order')
    else:
        committing = op in ('cancel','logging','lost-before','lost-after','same-batch','migrate-b')
        d = dict(op='migrate' if committing else 'preview',**payload(n,u,op))
        ticket = Path('batch-'+u)
        if committing:
            d.update(confirm=True,batch=ticket.read_text(encoding='ascii'))
    def profile(frame,event,arg):
        if event=='return' and frame.f_code is core.put.__code__ and op in ('cancel','lost-before'):
            if op=='cancel':
                raise Cancelled('first_row')
            emit(reply('INTERRUPTED','first_row'),61)
        if op=='logging' and event=='return' and frame.f_code is core.event.__code__:
            raise Cancelled('before_commit')
        if op=='lost-after' and event=='c_return' and frame.f_code is core.tx.__wrapped__.__code__:
            if getattr(arg,'__name__',None)=='commit':
                emit(reply('INTERRUPTED','commit'),62)
    try:
        if op in ('cancel','logging','lost-before','lost-after'):
            sys.setprofile(profile)
        with core.tx() as c:
            answer = app.handle(c,u,'lead',u+'.lead',d)
    except Cancelled as error:
        return reply('CANCELLED',str(error))
    except core.Fault as error:
        return reply('REJECTED',str(error.status))
    finally:
        sys.setprofile(None)
    if op in ('preview-a','preview-b'):
        assert not answer['errors'] and not answer['committed']
        with ticket.open('x',encoding='ascii') as f:
            f.write(answer['batch'])
    if op=='mismatch' and not answer['committed'] and len(answer['errors'])==1:
        return reply('REJECTED','not_committed')
    if op=='same-batch' and answer['repeated'] and answer['committed']:
        return reply('APPLIED','already_present')
    if op in ('edit-live','retry-edit','edit-copy'):
        assert answer['version']==2
    if op=='migrate-b':
        assert answer['committed'] and not answer['repeated']
    return reply()


def main(n,op):
    if op=='init':
        service('live','init')
    elif op=='reopen':
        return read_all()
    elif op=='backup':
        point = service('live','backup','snapshot.json')
        with Path('point.json').open('x',encoding='utf8') as f:
            json.dump(point,f)
    elif op in ('restore-now','restore-point'):
        target = 'first' if op=='restore-now' else 'second'
        answer = service('live','restore','snapshot.json',meta()['sha256'],target)
        assert answer['point']==meta()['point'] and answer['state']==meta()['state']
    elif op in ('same','different'):
        try:
            answer = service('live','compare','first' if op=='same' else 'second')
            assert answer['same']
        except core.Fault as exc:
            if '행별 차이 1건' in str(exc):
                return reply('REJECTED','different')
            raise
    else:
        return transact(n,op)
    return reply()


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit('isolated runner only')
    marker = sys.stdin.buffer.read(65)
    if len(marker)!=64 or Path('fixture').read_bytes()!=marker:
        raise SystemExit('missing fixture')
    sys.path[:0] = [str(Path('modules').resolve()),sys.argv[3]]
    import app, core
    emit(main(int(sys.argv[1]),sys.argv[2]))
