"""One-off private diagnostic of the two original Desk stage 9 conditions.

Use only the pinned, isolated package and fixture from PLAN.md. No raw observations
or product files go into the evidence. No edits to historical code or measurements.
"""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from math import fsum
from pathlib import Path
from random import Random
from time import perf_counter, process_time
from types import FunctionType
import gzip
import json
import sys

from quality_engine import selective as engine
from quality_engine.adaptive import signature
from quality_engine.campaign import engine_id
from quality_engine.contracts import digest
from quality_engine.explore import Rejected
from quality_engine.interactions import collect
from examples.time_exchange import peak_bytes
from worknova_desk import core

METHODS = ('native', 'left', 'fsum', 'exact')
CAPS = (8, 16, 23, 32)
HERE = Path(__file__).resolve().parent
FROZEN = HERE.parents[1]/'selective-transfer'


def terms(trace, cache, d):
    failures, fresh = set(), set()
    patterns = Counter()
    for j, m, arm, status, flags in trace:
        if status.startswith('error:'):
            failures.add((j, status))
        if status == 'ok':
            fresh.add((j, cache[j,m][2]))
        for width in (3, 4):
            patterns[j,width] |= engine._patterns(d,width)[m]
    parts = [[bits.bit_count(), engine._patterns(d,w)[0].bit_count()]
             for (_,w), bits in patterns.items()]
    base = len(fresh)
    left = 0.
    for a,b in parts:
        left += a/b
    total = Fraction(base) + sum((Fraction(a,b) for a,b in parts), Fraction(0))/2
    native = engine._utility(trace,cache,d)
    assert native == (len(failures), base + .5*sum(a/b for a,b in parts))
    scores = dict(native=native[1], left=base+.5*left, fsum=base+.5*fsum(
                  a/b for a,b in parts), exact=total)
    raw = dict(errors=len(failures), novel=base, coverage=parts, plan=digest(trace),
               values={key:str(v) for key,v in scores.items()})
    return raw, scores


def screen(cb, designs, seed, products, rep, method='native'):
    arms = []
    def utility(trace, cache, d):
        entry, values = terms(trace, cache, d)
        arms.append(entry)
        return entry['errors'], values[method]
    original = engine.screen
    # Scope this single substitution to a new function. Never patch module globals.
    local = FunctionType(original.__code__, dict(original.__globals__, _utility=utility))
    result = local(cb, designs, 6, 640, seed, products)
    assert len(arms) == 2 and len(result['trace']) == 640
    assert len({(i,m) for i,m,*_ in result['trace']}) == 640
    applied = result['decision']['applied']
    def score(a, key):
        number = Fraction if key=='exact' else float
        return a['errors'], number(a['values'][key])
    choices = {k:score(arms[1], k)>score(arms[0], k) for k in METHODS}
    assert applied == choices[method]
    outcomes = []
    for cap in CAPS:
        found = {i for i, m, arm, status, flags in result['trace'][:cap*20]
                 if status == 'error:Simulated'}
        outcomes.append([len(found),int(applied),result['decision']['pilot_calls'],
                         *[sum((rep+i)%4 == k for i in found) for k in range(4)]])
    return arms, choices, dict(counts=outcomes, trace=digest(result['trace']))


def inject(measured, rep, valid):
    rng = Random(807001+rep)
    scenarios = []
    for i in range(20):
        width,on = ((3,3),(3,2),(4,2),(6,3))[(rep+i)%4]
        for _ in range(10000):
            axes = rng.sample(range(6),width)
            mask, target = sum(1<<j for j in axes), sum(1<<j for j in axes[:on])
            if not valid or any(m&mask == target and measured[i][m][0]=='ok' for m in range(64)):
                scenarios.append((mask, target))
                break
    assert len(scenarios)==20
    def observe(i, m):
        mask, target = scenarios[i]
        if (m&mask == target and (not valid or measured[i][m][0]=='ok')):
            return 'error:Simulated', ['error:Simulated'], ()
        return measured[i][m]
    return observe


def inputs():
    rows = [dict(q1=i%5+1,p1=101+17*i,q2=1+i%4,p2=503+i*31,
                 q3=i%3+1,p3=71+i*13,tax=bool(i%2)) for i in range(20)]
    def run(i, r):
        items = [dict(description=str(j),quantity=r[f'q{j}'],unit_krw=r[f'p{j}']) for j in range(1,4)]
        try:
            lines, total, tax = core.Desk._priced_items(items,r['tax'])
        except core.DeskError:
            raise Rejected
        return dict(subtotal=total,vat=tax,**{f'line{j}':x['line_total_krw']
                                            for j,x in enumerate(lines)})
    cubes,calls = collect(run, rows, count=20, seed=812)
    assert calls == 1300
    observed = [[(s,f,signature(y)) for s,f,y in zip(b['status'],b['alerts'],b['values'])]
                for b in cubes]
    return observed, [dict(changes=b['changes']) for b in cubes]


def main(out):
    if not __debug__:
        raise ValueError('assertions required')
    start, cpu = perf_counter(), process_time()
    source = Path(core.__file__)
    src = sha256(source.read_bytes()).hexdigest()
    assert src == 'c2b0613c3d420b41a6b1d33d122cbe45e250f4a86f2c6a3a57c3e27959c95d04'
    assert engine_id()=='728e5dea2bb71f93e733a4966fd54f58716b65b1cc129bff9e449a7e1ad4c37b'
    profiles = (FROZEN/'shapes.json').read_bytes().replace(b'\r\n', b'\n')
    assert sha256(profiles).hexdigest()=='faf4562a8f0ed42280893be5d9208b8ed1766547cd621bdf2c14eea063f0a559'
    products = json.loads(profiles)
    measured, designs = inputs()
    capture = (perf_counter()-start,process_time()-cpu)
    rows = []
    replayed = 0
    for valid in (False, True):
        for rep in range(150):
            seed = 812+20*rep
            cb = inject(measured, rep, valid)
            arms, choices, original = screen(cb,designs,seed,products,rep)
            alternatives = {}
            for method in METHODS[1:]:
                # An unchanged decision leaves the downstream trace invariant.
                # Run two negative controls explicitly in each cohort as well.
                if choices[method] != choices['native'] or rep in (0,149):
                    seen, decisions, result = screen(cb,designs,seed,products,rep,method)
                    assert seen == arms and choices == decisions
                    if choices[method] == choices['native']:
                        assert original == result
                    alternatives[method] = result
                    replayed += 1
            rows.append(dict(valid=valid,rep=rep,arms=arms,choices=choices,
                             original=original,alternatives=alternatives))
            if len(set(choices.values())) > 1:
                print('decision',valid,rep,choices, [a['values'] for a in arms],flush=True)
            if rep%50==49:
                print(len(rows),replayed,flush=True)
    assert sha256(source.read_bytes()).hexdigest() == src
    record = dict(python=sys.version.split()[0],source=src, engine=engine_id(),calls=1300,
                  observation=digest(measured), design=digest(designs), capture=list(capture),
                  extra=replayed, wall=perf_counter()-start, cpu=process_time()-cpu, peak=peak_bytes(),
                  rows=rows)
    with out.open('xb') as f:
        f.write(gzip.compress(json.dumps(record,separators=(',',':')).encode(),mtime=0))


if __name__=='__main__':
    main(Path(sys.argv[1]))
