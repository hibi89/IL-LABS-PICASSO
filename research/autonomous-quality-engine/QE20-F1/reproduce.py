"""Held-out report formatter, deliberately mutated copy and manually fixed contract."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import runpy

from held import ROOT,ROWS,render
from evaluate_final import oracle
from quality_engine.campaign import Adapter,Candidate,audit
from quality_engine.repair import validate_suite
from quality_engine.campaign_report import export


def expected(x):
    # Static reference independent of either source version. Only index 0 is used.
    return dict(lines=[
        'PROOFQA AX P85 SYNTHETIC REPORT','CONTRACT: proofqa.p85.audit.v1',
        'SUBJECT_SHA256: '+sha256(b'demo0').hexdigest(),
        'CASE_SOURCE: SYNTHETIC_ONLY','RUN_STATUS: incomplete',
        'COVERAGE: planned=14 completed=8 not_covered=6',
        'FINDINGS: total=2 confirmed=0 needs_validation=2 rejected=0 not_covered=0',
        'FINDING F0Y STATUS NEEDS_VALIDATION EVIDENCE sample-0-0-A'+(',extra-0-0' if x['first_extra'] else ''),
        'FINDING F1Y STATUS NEEDS_VALIDATION EVIDENCE sample-0-1-'+('B' if x['second_ref'] else 'A')+
        (',extra-0-1' if x['second_extra'] else ''),
        'VERIFIER: code_contract_only; fresh_agent=NOT_RUN','SECURITY_CERTIFICATION: FALSE',
        'CUSTOMER_ACCEPTED: FALSE','RELEASE: HOLD'])


def main():
    source = ROOT/'proofqa_p85.py'
    original = source.read_bytes()
    token = b'",".join(row["evidence_refs"])'
    assert original.count(token)==1
    mutant = original.replace(token,b'",".join(row["evidence_refs"][:1])')
    fixed = ROWS[0]
    cases = [dict(id=key,role=role,input=x,expect=expected(x)) for key,role,x in [
        ('first','trigger',dict(fixed,first_extra=True)),
        ('second','trigger',dict(fixed,second_extra=True)),
        ('ordinary','regression',fixed),
        ('identity','invariant',dict(fixed,second_ref=True))]]
    def runner(path,row):
        assert path.read_bytes() in (original,mutant)
        return render(runpy.run_path(str(path))['canonical_lines'],0,row)
    with TemporaryDirectory() as d:
        path = Path(d)/source.name
        path.write_bytes(mutant)
        fn = runpy.run_path(str(path))['canonical_lines']
        repair = Candidate(path,sha256(mutant).hexdigest(),original,cases,validate_suite(cases),runner)
        adapter = Adapter('format','m1','reference1',lambda i,x:render(fn,i,x),oracle,
                          {'formatter':mutant.decode()},candidate=repair)
        req = dict(schema=1,run_id='QE20-F1',adapter='format',revision='mutant1',policy='hull15',
                   seed=812,dimension=6,count=1,rows=[fixed],clock=0,state='empty',budget=96,screen=64)
        dest = Path('holdout')/'mutation'
        paused = audit(req,adapter,dest,stop_after=32)
        assert paused['status']=='PAUSED'
        result = audit(req,adapter,dest,resume=True)
        export(dest,result)
        assert result==audit(req,adapter,dest,resume=True)
        assert source.read_bytes()==original and path.read_bytes()==mutant
        summary = {k:result[k] for k in ('status','counts','costs','minimum','repair','plan_id','evidence_id')}
        summary['original_unchanged'] = True
        summary['pause_calls'] = paused['costs']['calls']
        with Path('holdout/repair.json').open('x',encoding='utf8') as f:
            json.dump(summary,f,indent=2)
        print(result['status'],result['counts'],result['minimum']['changes'],result['repair']['status'])
        assert result['repair']['status']=='VERIFIED_CANDIDATE'


if __name__=='__main__':
    main()
