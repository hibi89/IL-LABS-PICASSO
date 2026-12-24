"""Campaign through a reviewed external local function, including repair on copies."""
import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from quality_engine.campaign import Adapter,Candidate,audit
from quality_engine.campaign_report import export
from quality_engine.receipt import verify_run
from quality_engine.repair import validate_suite
from rank import connect,revisions,SOURCE,ROWS
from evaluate_rank import expected,oracle,FOLDER,SEED


def demonstrate():
    original,mutant = revisions()
    fixed = ROWS[0]
    cases = []
    for key,role,changes in [
        ('late','trigger',dict(late=True)),
        ('one','trigger',dict(late=True,narrow=True)),
        ('none','invariant',dict(late=True,blank=True)),
        ('order','invariant',dict(reverse=True,second=True,korean=True)),
        ('ordinary','regression',{}),
        ('cap','regression',dict(narrow=True,second=True))]:
        x = dict(fixed,**changes)
        cases.append(dict(id=key,role=role,input=x,expect=expected(0,x)))
    calls = []
    def runner(path,row):
        calls.append('runner')
        with connect(path) as (run,_):
            return run(0,row)
    output = {}
    with TemporaryDirectory() as d:
        path = Path(d)/SOURCE.name
        path.write_bytes(mutant)
        for mode,p in [('original',SOURCE),('mutation',path)]:
            with connect(p) as (run,_):
                def track(i,x):
                    calls.append('active')
                    return run(i,x)
                candidate = None if mode=='original' else Candidate(
                    path,sha256(mutant).hexdigest(),original,cases,validate_suite(cases),runner)
                adapter = Adapter('rank',mode+'1','tie1',track,oracle,candidate=candidate)
                req = dict(schema=1,run_id='QE20-F2-'+mode,adapter='rank',revision=mode+'1',
                           policy='hull15',seed=SEED,dimension=6,count=1,rows=[fixed],
                           clock=0,state='empty',budget=112,screen=64)
                dest = FOLDER/mode
                calls.clear()
                pause = audit(req,adapter,dest,stop_after=32)
                export(dest,pause)
                part = verify_run(dest)
                assert len(calls)==part['calls']==32 and part['state']=='PAUSED'
                result = audit(req,adapter,dest,resume=True)
                export(dest,result)
                check = verify_run(dest)
                assert result==audit(req,adapter,dest,resume=True)
                assert check['calls']==result['costs']['calls']==len(calls)
                assert SOURCE.read_bytes()==original and path.read_bytes()==mutant
                assert len(result['cases'])==len(set(t['mask'] for t in result['cases']))==64
                summary = {k:result[k] for k in ('status','counts','costs','minimum','repair',
                                                'plan_id','evidence_id','result_id','not_run')}
                summary.update(pause=part,verified=check,unchanged=True,
                               checks=calls.count('runner'),
                               flags=sum(bool(t['signals']) for t in result['cases']))
                output[mode] = summary
                print(mode,check['state'],summary['counts'],summary['flags'],len(calls))
    with (FOLDER/'campaigns.json').open('x',encoding='utf8') as f:
        json.dump(output,f,indent=2)
    a,b = output.values()
    assert a['status']=='OBSERVED_PASS' and a['counts']=={'PASS':64}
    assert b['status']=='HOLD' and b['counts']=={'PASS':48,'FAIL':16}
    assert b['minimum']['changes']==['late'] and b['minimum']['minimality']=='smallest_within_changes'
    assert b['repair']['status']=='VERIFIED_CANDIDATE' and b['checks']==24
    assert b['repair']['impact']['status']=='UNASSESSED'
    print(b['minimum']['changes'],b['repair']['status'],b['repair']['impact'])


if __name__=='__main__':
    demonstrate()
