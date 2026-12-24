"""Child process for an already verified fresh fixture. No server or customer input."""
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import json
import os
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from serial import commands, initial, source
from state_model import payload
import store_worker as product


def bind(engine, marker):
    assert len(marker)==64 and Path('fixture').read_bytes()==marker
    sys.path[:0] = [str(Path('modules').resolve()),str(engine)]
    import app,core
    assert Path(app.__file__).parent == Path(core.__file__).parent == Path('modules').resolve()
    product.app,product.core = app,core


def start(case):
    product.service('live','check')
    def call(request):
        with product.core.tx() as conn:
            return product.app.handle(conn,'A','lead','A.lead',request)
    files = payload(1,'A','start')
    trial = call(dict(op='preview',**files))
    assert not trial['committed'] and not trial['errors']
    commit = call(dict(op='migrate',confirm=True,batch=trial['batch'],**files))
    assert commit['committed'] and not commit['repeated']
    if case=='after':
        row, = call(dict(op='list'))['rows']
        result = call(dict(op='approve',key=row['key'],request='PRECHECK',confirm=True,version=1))
        assert result['approved'] and result['version']==2
    return dict(setup=2 if case!='after' else 4)


def actor(channel,engine,marker,case,name,order,ready,entered,attempting):
    bind(engine,marker)
    from examples.time_exchange import peak_bytes
    app,core = product.app,product.core
    product.service('live','check')
    with core.tx() as conn:
        row, = app.handle(conn,'A','lead','A.lead',dict(op='list'))['rows']
    assert row['version']==initial(case)['row']['version']
    command = commands(case)[name]
    data = dict(request=command['id'],version=command['version'])
    if command['qty'] is None:
        data.update(op='approve',key=row['key'],confirm=True)
    else:
        data.update(op='save',source=dict(source(1,'A')[0],orders=str(command['qty'])),
                    note='synthetic order')
    ready.wait(timeout=20)
    follower = order!='free' and order!=name
    if follower:
        assert entered.wait(20)
    start_ns = perf_counter_ns()
    if follower:
        attempting.set()
    receipt = None
    try:
        with core.tx() as conn:
            acquired = perf_counter_ns()
            if order==name:
                entered.set()
                assert attempting.wait(20)
            answer = app.handle(conn,'A','lead','A.lead',data)
        end_ns = perf_counter_ns()
        assert answer['key']==row['key']
        result = dict(status=200,version=answer['version'],approved=answer['approved'])
        receipt = sha256(json.dumps(answer,sort_keys=True).encode()).hexdigest()
    except core.Fault as exc:
        end_ns = perf_counter_ns()
        result = dict(status=exc.status)
    channel.send(dict(id=name,op=command,response=result,start=start_ns,end=end_ns,acquired=acquired,
                      receipt=receipt,pid=os.getpid(),cpu=process_time_ns(),peak=peak_bytes()))
    channel.close()


def contend(engine,marker,case,order):
    from multiprocessing import get_context
    ctx = get_context('spawn')
    ready,entered,attempting = ctx.Barrier(2),ctx.Event(),ctx.Event()
    workers = []
    try:
        for name in ('left','right'):
            receive, send = ctx.Pipe(duplex=False)
            worker = ctx.Process(target=actor,args=(send,engine,marker,case,name,order,
                                                     ready,entered,attempting))
            worker.start()
            send.close()
            workers.append((worker,receive))
        records = []
        for worker,channel in workers:
            assert channel.poll(50)
            records.append(channel.recv())
            worker.join(timeout=10)
            assert worker.exitcode==0
        assert len({r.pop('pid') for r in records})==2
        offset = min(r['start'] for r in records)
        cpu = sum(r.pop('cpu') for r in records)
        peak = max(r.pop('peak') for r in records)
        replies = [r.pop('receipt') for r in records]
        equal = replies[0] is not None and replies[0]==replies[1]
        locks = {}
        for event in records:
            for t in ('start','end'):
                event[t] -= offset
            locks[event['id']] = event.pop('acquired')-offset
            assert event['start']<=locks[event['id']]<=event['end']
        return dict(events=records,locks=locks,equal=equal,worker_cpu=cpu,worker_peak=peak)
    finally:
        for worker,channel in workers:
            channel.close()
            if worker.is_alive():
                worker.terminate()
                worker.join(timeout=15)
            worker.close()


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit('isolated fixture only')
    marker = sys.stdin.buffer.read(65)
    engine,case,order = sys.argv[1:]
    bind(engine,marker)
    product.emit(start(case) if order=='start' else contend(engine,marker,case,order))
