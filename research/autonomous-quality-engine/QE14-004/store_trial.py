"""Run independently initialized lifecycle drills, with no server or persistent vault."""
from contextlib import contextmanager
from pathlib import Path
from secrets import token_hex
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns
import json
import sqlite3
import subprocess
import sys
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from state_model import steps
import material


class Fixture:
    def __init__(self,n,folder,engine,archive,metrics):
        self.n,self.folder,self.engine,self.metrics = n,folder,engine,metrics
        self.marker = token_hex(32).encode()
        (folder/'fixture').write_bytes(self.marker)
        modules = folder/'modules'
        docs = material.prepare('team',archive,modules)
        bundle, = (archive/'02_기록').glob('*ax300-team_HQ17/outputs/Delivery.zip')
        with zipfile.ZipFile(bundle) as z:
            for name in z.namelist():
                if '/' not in name and Path(name).suffix in ('.html','.py','.css','.js','.zip'):
                    assert Path(name).name==name
                    if name not in material.FILES['team']:
                        with (modules/name).open('xb') as f:
                            f.write(z.read(name))
                    assert z.read(name)==(modules/name).read_bytes()
        self.archive = archive
        self.scope = {k:material.fingerprint(v) for k,v in docs.items()}
        assert self.perform('init')==dict(kind='APPLIED',point='done')

    def perform(self,event):
        cmd = [sys.executable,'-I','-B','-S','-X','utf8',str(HERE/'store_worker.py'),
               str(self.n),event,str(self.engine)]
        t = perf_counter_ns()
        r = subprocess.run(cmd,cwd=self.folder,input=self.marker,timeout=60,capture_output=True)
        elapsed = perf_counter_ns()-t
        # A crash without the planned protocol is never successful evidence.
        if r.stderr or r.returncode not in (0,61,62):
            print('child failed',event,r.returncode,r.stderr.decode('utf8','replace')[-240:],flush=True)
            raise RuntimeError('unexpected worker termination')
        data = json.loads(r.stdout)
        if r.returncode!=0:
            assert r.returncode=={'lost-before':61,'lost-after':62}[event]
        assert (r.returncode in (61,62))==(data['result'].get('kind')=='INTERRUPTED')
        self.metrics.append(dict(event=event,child_cpu_ns=data['cpu'],child_peak=data['peak'],
                                 wall_ns=elapsed,exit=r.returncode))
        if event=='reopen':
            self.metrics[-1]['live_rows']=data['result']['live']['n']
        return data['result']

    def reopen(self):
        return self.perform('reopen')


def run(n,engine,archive,root):
    from quality_engine.recovery import Recovery, exercise
    from examples.time_exchange import peak_bytes
    metrics = []
    sources = {}
    @contextmanager
    def local():
        with TemporaryDirectory(dir=root) as folder:
            instance = Fixture(n,Path(folder),engine,archive,metrics)
            sources.update(instance.scope)
            try:
                yield instance
            finally:
                assert material.check('team',instance.folder/'modules',archive)
    version = material.fingerprint(b''.join((HERE/f).read_bytes() for f in
        ('state_model.py','store_trial.py','store_worker.py')))
    initial,tasks = steps(n)
    study = Recovery(version,'T-B1.1',initial,tasks,local)
    start,cpu = perf_counter_ns(),process_time_ns()
    r = exercise(study,budget=41)
    r.update(rows_a=n,rows_b=1,engine_script=version,wall_ns=perf_counter_ns()-start,
             cpu_ns=process_time_ns()-cpu,peak_bytes=peak_bytes(),processes=len(metrics),
             worker_ns=sum(x['child_cpu_ns'] for x in metrics),
             worker_peak=max((x['child_peak'] for x in metrics),default=0),
             interrupted=[x['exit'] for x in metrics if x['exit'] in (61,62)],
             row_path=[x['live_rows'] for x in metrics if x['event']=='reopen'],
             steps_ns=[x['wall_ns'] for x in metrics],sources=sources)
    return r


def main(engine,archive,root,sizes):
    sys.path.insert(0,str(engine))
    from quality_engine.campaign import engine_id
    root.mkdir(exist_ok=False)
    for n in sizes:
        r = run(n,engine,archive,root)
        r.update(engine=engine_id(),python=sys.version.split()[0],sqlite=sqlite3.sqlite_version)
        with (root/f'run-{n}.json').open('x',encoding='utf8',newline='\n') as f:
            print(json.dumps(r,ensure_ascii=False,sort_keys=True,indent=2),file=f)
        print(n,r['status'],r['calls'],r['reason'],r['interrupted'],r['row_path'],flush=True)
        if r['status']!='PASS':
            print(r['trace'][-1:] or r['reason'])
            return 1
    return 0


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('enable checks')
    args = [Path(p).resolve() for p in sys.argv[1:4]]
    sys.exit(main(*args,[int(n) for n in sys.argv[4:]] or [1,3,1000]))
