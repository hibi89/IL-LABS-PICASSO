"""Bounded replay of the same source in five distinct measurement modes."""
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from quality_engine.campaign import Adapter,Candidate,Violations,audit
from quality_engine.campaign_report import export
from quality_engine.receipt import verify_run
from quality_engine.repair import validate_suite
from quality_engine.contracts import digest
from intent import connect,revisions,SOURCE,ROWS
from evaluate_intent import expected,broken,FOLDER,SEED


def rules(i,x,y):
    ids = broken(i,x,y)
    return Violations(*ids) if ids else True


def single(i,x,y):
    return y==expected(i,x)


def suite():
    cases = []
    for key,role,changes in [
        ('equal','trigger',dict(inclusive=True)),
        ('case','trigger',dict(upper=True)),
        ('joint','trigger',dict(inclusive=True,upper=True)),
        ('translation','invariant',dict(inclusive=True,upper=True,korean=True)),
        ('decimal','invariant',dict(decimal=True)),
        ('ordinary','regression',{}),
        ('columns','regression',dict(quantity=True,region=True))]:
        x = dict(ROWS[0],**changes)
        cases.append(dict(id=key,role=role,input=x,expect=expected(0,x)))
    return cases


def demonstrate():
    original,mutant,partial = revisions()
    cases = suite()
    calls = []
    def runner(path,row):
        calls.append('runner')
        return connect(path)(0,row)
    output = {}
    with TemporaryDirectory() as d:
        path = Path(d)/SOURCE.name
        path.write_bytes(mutant)
        # Only the rule-specific arms receive a candidate. The oracle is not a planning input.
        for mode,source,oracle,change in [
                ('original',SOURCE,rules,None),('blind',path,None,None),('binary',path,single,None),
                ('partial',path,rules,partial),('full',path,rules,original)]:
            run = connect(source)
            def track(i,x):
                calls.append('active')
                return run(i,x)
            candidate = None if change is None else Candidate(
                    path,sha256(mutant).hexdigest(),change,cases,validate_suite(cases),runner,'boundary')
            adapter = Adapter('intent',mode+'1',mode+'-labels1',track,oracle,
                              sources={'planner':source.read_bytes().decode('utf8')},
                              reproduce_limit=2,candidate=candidate)
            req = dict(schema=1,run_id='QE20-F3-'+mode,adapter='intent',revision=mode+'1',
                       policy='neighbor15',seed=SEED,dimension=6,count=1,rows=[ROWS[0]],
                       clock=0,state='empty',budget=128,screen=64)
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
            summary = {k:result[k] for k in ('status','counts','costs','minimum','repair','rule_coverage',
                                            'additional_minima','plan_id','evidence_id','result_id','not_run')}
            summary.update(pause=part,verified=check,unchanged=True,
                           checks=calls.count('runner'),graph=result['graph']['status'],
                           rule_counts=dict(Counter(k for row in result['cases'] for k in row['rules'])),
                           both=sum(len(t['rules'])==2 for t in result['cases']),
                           order=digest([t['input_id'] for t in result['cases']]),
                           observations=digest([t['observation_id'] for t in result['cases']]),
                           flags=sum(bool(t['signals']) for t in result['cases']))
            output[mode] = summary
            print(mode,check['state'],summary['counts'],summary['flags'],len(calls),summary['rule_counts'])
    with (FOLDER/'campaigns.json').open('x',encoding='utf8') as f:
        json.dump(output,f,indent=2)
    for name in ('partial','full'):
        b = output[name]
        print(name,[(r['rule_id'],r['changes']) for r in [b['minimum']]+b['additional_minima']],
              b['repair']['status'],b['repair']['impact'])


if __name__=='__main__':
    demonstrate()
