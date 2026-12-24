"""Compare original, rechecked and overlap-aware costs on the frozen R1 contracts."""
from collections import Counter
from contextlib import contextmanager
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory
from time import perf_counter, process_time

from quality_engine.campaign import Adapter, Candidate, audit, engine_id
from quality_engine.campaign_report import export
from quality_engine.contracts import digest
from quality_engine.interactions import collect, point
from quality_engine.receipt import verify_run
from quality_engine.repair import validate_suite
from regression import ENGINE, HERE, tree
from live import peak


def read(path):
    return json.loads(path.read_bytes())


@contextmanager
def first(tmp):
    from held import ROOT, ROWS, render, run
    from evaluate_final import oracle
    from reproduce import expected
    path = ROOT/'proofqa_p85.py'
    original = path.read_bytes()
    find = b'",".join(row["evidence_refs"])'
    assert original.count(find)==1
    mutant = original.replace(find,b'",".join(row["evidence_refs"][:1])')
    copy = tmp/path.name
    copy.write_bytes(mutant)
    x = ROWS[0]
    tests = [dict(id=k, role=r, input=y, expect=expected(y)) for k,r,y in [
        ('first','trigger',dict(x,first_extra=True)), ('second','trigger',dict(x,second_extra=True)),
        ('ordinary','regression',x), ('identity','invariant',dict(x,second_ref=True))]]
    def runner(p,row):
        assert p.read_bytes() in (original,mutant)
        return render(runpy.run_path(str(p))['canonical_lines'],0,row)
    fn = runpy.run_path(str(copy))['canonical_lines']
    candidate = Candidate(copy,sha256(mutant).hexdigest(),original,tests,validate_suite(tests),runner)
    a = Adapter('format','m1','reference1',lambda i,x:render(fn,i,x),oracle,
                {'formatter':mutant.decode()},candidate=candidate)
    yield ROOT,path,run,ROWS,812,oracle,[('mutation',a,'QE20-F1','mutant1','hull15',96)]
    assert copy.read_bytes()==mutant and path.read_bytes()==original


@contextmanager
def second(tmp):
    from rank import connect, revisions, SOURCE, ROWS
    from evaluate_rank import expected, oracle, SEED
    original,mutant = revisions()
    copy = tmp/SOURCE.name
    copy.write_bytes(mutant)
    tests = []
    for name,role,changes in [
            ('late','trigger',dict(late=True)),('one','trigger',dict(late=True,narrow=True)),
            ('none','invariant',dict(late=True,blank=True)),
            ('order','invariant',dict(reverse=True,second=True,korean=True)),
            ('ordinary','regression',{}),('cap','regression',dict(narrow=True,second=True))]:
        x = dict(ROWS[0],**changes)
        tests.append(dict(id=name,role=role,input=x,expect=expected(0,x)))
    def runner(p,row):
        with connect(p) as (run,_):
            return run(0,row)
    candidate = Candidate(copy,sha256(mutant).hexdigest(),original,tests,validate_suite(tests),runner)
    with connect(SOURCE) as (run,_), connect(copy) as (changed,_):
        arms = [(m,Adapter('rank',m+'1','tie1',fn,oracle,candidate=change),'QE20-F2-'+m,m+'1','hull15',112)
                for m,fn,change in [('original',run,None),('mutation',changed,candidate)]]
        yield SOURCE.parent,SOURCE,run,ROWS,SEED,oracle,arms
    assert copy.read_bytes()==mutant and SOURCE.read_bytes()==original


@contextmanager
def third(tmp):
    from intent import connect, revisions, ROOT, SOURCE, ROWS
    from reproduce_intent import rules,single,suite,SEED
    original,mutant,partial = revisions()
    path = tmp/SOURCE.name
    path.write_bytes(mutant)
    tests = suite()
    def runner(p,row):
        return connect(p)(0,row)
    arms = []
    for mode,p,oracle,change in [('original',SOURCE,rules,None),('blind',path,None,None),
            ('binary',path,single,None),('partial',path,rules,partial),('full',path,rules,original)]:
        candidate = None if change is None else Candidate(
            path,sha256(mutant).hexdigest(),change,tests,validate_suite(tests),runner,'boundary')
        a = Adapter('intent',mode+'1',mode+'-labels1',connect(p),oracle,
                    sources={'planner':p.read_bytes().decode('utf8')},
                    reproduce_limit=2,candidate=candidate)
        arms.append((mode,a,'QE20-F3-'+mode,mode+'1','neighbor15',128))
    yield ROOT,SOURCE,connect(),ROWS,SEED,single,arms
    assert path.read_bytes()==mutant and SOURCE.read_bytes()==original


def exercise(req,a,target,previous,extended,optimized):
    visits = []
    candidate = a.candidate
    if candidate is not None:
        def check(path,row):
            visits.append('check')
            return candidate.runner(path,row)
        updated = replace(candidate,runner=check,recheck=extended,
                          reuse_fixed=optimized,stop_on_regression=optimized)
    else:
        updated = None
    def run(i,row):
        visits.append('run')
        return a.run(i,row)
    measured = replace(a,run=run,candidate=updated)
    if extended:
        req = req|dict(budget=400)
    start,cpu = perf_counter(),process_time()
    paused = audit(req,measured,target,stop_after=32)
    export(target,paused)
    assert verify_run(target)['calls']==len(visits)==32
    stops = [32]
    if extended and previous['repair']['status']=='VERIFIED_CANDIDATE':
        limit = previous['costs']['calls'] + 13
        p = audit(req,measured,target,resume=True,stop_after=limit-32)
        export(target,p)
        assert p['next_job']['phase']=='recheck' and verify_run(target)['calls']==len(visits)==limit
        stops.append(limit)
    result = audit(req,measured,target,resume=True)
    export(target,result)
    verified = verify_run(target)
    assert result==audit(req,measured,target,resume=True)
    elapsed,spent = perf_counter()-start,process_time()-cpu
    assert verified['calls']==result['costs']['calls']==len(visits) and verified['consistency']=='VERIFIED'
    assert result['status']==previous['status'] and result['counts']==previous['counts']
    assert len(result['cases'])==64 and result['not_run']==0
    phases = result['costs']['phases'].copy()
    added = phases.pop('recheck',0)
    assert phases==previous['costs']['phases']
    def changes(record):
        return [(x.get('rule_id'),x['changes'],x['minimality']) for x in
                [record['minimum']]+record.get('additional_minima',[]) if x]
    assert changes(result)==changes(previous)
    record = dict(status=result['status'],counts=result['counts'],stops=stops,minima=changes(result),
                  calls=len(visits),checks=visits.count('check'),phases=phases,added=added,
                  seconds=elapsed,cpu=spent,peak_bytes=peak(),plan=verified['plan_id'],
                  evidence=verified['evidence_id'],verified=verified['consistency'],
                  order=digest([c['input_id'] for c in result['cases']]),
                  observed=digest([c['observation_id'] for c in result['cases']]))
    if 'order' in previous:
        assert record['order']==previous['order'] and record['observed']==previous['observations']
    if candidate is None:
        assert result['repair'] is None and not added
        return record
    proof = result['repair']
    assert all(proof[k]==previous['repair'][k] for k in
               ('before','after','suite_id','status','unchanged','integrity','stable','merged','calls'))
    assert proof['link']['verified'] and proof['unchanged'] and not proof['merged']
    record.update(fixed=proof['status'],suite=proof['suite_id'],linked=proof['link']['verified'])
    if extended:
        extra = proof['recheck']
        if proof['status']=='VERIFIED_CANDIDATE':
            assert extra['status']=='VERIFIED_OBSERVATIONS' and len(extra['cases'])==64
            assert extra['stable'] and extra['integrity'] and extra['unchanged']
            assert extra['calls']==added and not extra['excluded']
            hits = Counter(digest(c['input']) for c in candidate.cases)
            unique = Counter(c['input_id'] for c in extra['cases'])
            common = sum(hits[k]==v==1 for k,v in unique.items())
            linked = extra.get('reused',0)
            assert linked==4*common*int(optimized) and linked+added==256
            assert extra.get('incomplete',0)==extra.get('unreviewed',0)==0
            assert not extra.get('stop')
            assert all(len(row)==64 for row in extra['runs'])
            assert not any(x['fault'] for row in extra['runs'] for x in row)
            record.update(overlap=common,reused=linked,judgments=digest(extra['runs']),
                          sample=extra['sample_id'],complete=64)
        else:
            assert extra['status']=='NOT_RUN' and not added
        record['extra'] = extra['status']
    else:
        assert not added
    return record


def main(name,path):
    assert engine_id()==ENGINE
    orig = HERE.parent/('QE20-'+name)
    facts = read(orig/'summary.json')
    previous = ({'mutation':read(orig/'repair.json')} if name=='F1' else read(orig/'campaigns.json'))
    path.mkdir(exist_ok=False)
    with TemporaryDirectory() as tmp, {'F1':first,'F2':second,'F3':third}[name](Path(tmp)) as state:
        root,source,run,rows,seed,oracle,arms = state
        before = tree(root)
        assert sha256(source.read_bytes()).hexdigest()==facts['source']
        start,cpu = perf_counter(),process_time()
        blocks,calls = collect(run,rows,count=20,seed=seed)
        elapsed,spent = perf_counter()-start,process_time()-cpu
        assert calls==1300 and facts['evidence']==digest(blocks)
        matches = [oracle(b['index'],point(rows[b['index']],b['changes'],m),y)
                   for b in blocks for m,y in enumerate(b['values'])]
        assert sum(matches)==len(matches)==1280 and not any(f for b in blocks for f in b['alerts'])
        results = {}
        print(name,'source',len(matches),flush=True)
        for mode,a,run_id,revision,policy,budget in arms:
            req = dict(schema=1,run_id=run_id,adapter=a.name,revision=revision,policy=policy,
                       seed=seed,dimension=6,count=1,rows=[rows[0]],clock=0,state='empty',
                       budget=budget,screen=64)
            for extra in (('', '-all', '-reuse') if a.candidate else ('',)):
                key = mode+extra
                record = exercise(req,a,path/key,previous[mode],bool(extra),extra=='-reuse')
                results[key] = record
                if extra:
                    assert all(record[k]==results[mode][k] for k in ('order','observed','suite'))
                if extra=='-reuse':
                    control = results[mode+'-all']
                    assert all(record.get(k)==control.get(k) for k in
                               ('fixed','minima','phases','extra','judgments','sample','complete'))
                    assert record['calls']+record.get('reused',0)==control['calls']
                print(name,key,record['status'],record['calls'],record.get('extra'),flush=True)
        assert before==tree(root)
    out = dict(name=name,engine=ENGINE,full_match=True,source=facts['source'],unchanged=True,files=before[1],
               tested=len(matches),calls=calls,seconds=elapsed,cpu=spent,outcomes=results)
    with (path/'summary.json').open('x',encoding='utf8') as f:
        json.dump(out,f,indent=2)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('use assertions')
    main(sys.argv[1],Path(sys.argv[2]))
