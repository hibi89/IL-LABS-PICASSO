"""Paired output mutations, never modify product inputs or the frozen evaluator."""
import csv
import json
from copy import deepcopy
from decimal import Decimal, ROUND_HALF_UP
from unittest.mock import patch
import test_rules as tr
from quality_engine.plan import build
from quality_engine.evaluate import evaluate

REV = "ac0aecdd36ca4eca0e8e14a9cb30cdb4ff164e45"
with (tr.base / 'public/expected.csv').open(encoding='utf-8-sig') as f:
    gold = list(csv.DictReader(f))


def codes(s):
    return [v for v in s.split('|') if v]


def encode(items):
    return json.dumps(sorted(items), separators=(',', ':'))


def evidence(e):
    return [codes(e[k + '_rows']) for k in ('order', 'receipt', 'invoice')]


def rows(x):
    return [[r['row_id'] for r in x['rows'] if r['source'] == s] for s in tr.FIELDS]


def key(groups):
    return tuple(map(frozenset, groups))


def plan(extra):
    checks = []
    for e in gold:
        i = e['case_id']
        case = dict(input=i, expect=e['decision'], reasons=dict(allow=[encode(codes(e['reasons']))]))
        if extra:
            case = dict(input=i, expect=[list(map(sorted, evidence(e))),
                                         int(e['delta_krw']) if e['delta_krw'] else None, True])
        checks.append(dict(id=i, part='rules', cases=[case]))
    return build(dict(schema=1, project='MatchDesk009', checks=checks))


basic, extension = plan(False), plan(True)


def hold(p, values):
    obs = [dict(id=j['id'], value=values[j['input']]) for j in p.jobs]
    run = dict(revision=REV, observations=obs)
    batch = dict(schema=1, project=p.project, plan_id=p.fingerprint, source='synthetic', runs=[run])
    return evaluate(p, batch, REV)['verdict'] == 'HOLD'


def accounting(x):
    if x['delta'] is None:
        return True
    if not all(k in x for k in ('R','B','P','A','E','quantity','price')):
        return False
    def amount(q):
        return int((Decimal(x[q]) * Decimal(x['P'])).to_integral_value(rounding=ROUND_HALF_UP))
    expected, billed = amount('R'), amount('B')
    return (x['E'], x['quantity'], x['price'], x['delta']) == (
        expected, billed - expected, x['A'] - billed, x['A'] - expected)


def measure(kind, case, result, fs):
    with patch.object(tr, 'reconcile', return_value=deepcopy(result)):
        try:
            tr.Rules().compare(fs)
            a = False
        except AssertionError:
            a = True
    index = {key(rows(x)): x for x in result['results']}
    assert len(index) == len(gold) == len(result['results'])
    decisions, facts = {}, {}
    for e in gold:
        i = e['case_id']
        x = index[key(evidence(e))]
        decisions[i] = dict(decision=x['decision'], reason=encode(x['reasons']))
        facts[i] = [list(map(sorted, rows(x))), x['delta'], accounting(x)]
    b = hold(basic, decisions)
    # Same set semantics as Rules.compare, holding the evaluator fixed.
    unique = {i: dict(decision=v['decision'], reason=encode(set(json.loads(v['reason']))))
              for i, v in decisions.items()}
    b_set = hold(basic, unique)
    c = hold(extension, facts)
    return [kind, case, *map(int, (a, b, a or b, a or b or c, b_set, a or b_set))]


def variants(x):
    yield 'decision', dict(decision='MATCH' if x['decision'] != 'MATCH' else 'HOLD')
    yield 'unknown_reason', dict(reasons=['UNKNOWN_TEST'])
    yield 'known_wrong_reason', dict(reasons=['QTY'] if 'QTY' not in x['reasons'] else ['PRICE'])
    if x['reasons']:
        yield 'missing_reason', dict(reasons=x['reasons'][1:])
        yield 'duplicate_reason', dict(reasons=x['reasons'] + x['reasons'][:1])
    if len(x['reasons']) > 1:
        yield 'control_reason_order', dict(reasons=x['reasons'][::-1])
    yield 'duplicate_row', dict(rows=x['rows'] + x['rows'][:1])
    yield 'delta', dict(delta=(x['delta'] or 0) + 1)
    if x['delta'] is not None:
        yield 'offset', dict(quantity=x['quantity'] + 1, price=x['price'] - 1)
        yield 'expected_amount', dict(E=x['E'] + 1)
        yield 'remaining', dict(remaining=str(Decimal(x['remaining']) + 1))


def run():
    fs = tr.files()
    base = tr.reconcile(fs, tr.cut)
    names = {key(evidence(e)): e['case_id'] for e in gold}
    for mask in range(8):
        inputs = {}
        for j, (s, (n, data)) in enumerate(fs.items()):
            head, *lines = data.splitlines()
            inputs[s] = (n, b'\n'.join([head] + lines[::-1]) if mask & (1 << j) else data)
        yield measure('control_order', str(mask), tr.reconcile(inputs, tr.cut), inputs)
    for j, x in enumerate(base['results']):
        for kind, changes in variants(x):
            r = deepcopy(base)
            r['results'][j].update(changes)
            yield measure(kind, names[key(rows(x))], r, fs)


if __name__ == '__main__':
    data = list(run())
    with (tr.base.parent / 'review/qe/paired.csv').open('w', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['variant', 'case', 'existing', 'frozen', 'union', 'union_plus_009', 'frozen_set', 'union_set'])
        w.writerows(data)
    for kind in sorted({r[0] for r in data}) + ['ALL_MUTATIONS']:
        group = [r for r in data if (not r[0].startswith('control') if kind == 'ALL_MUTATIONS' else r[0] == kind)]
        print(kind, len(group), *map(sum, zip(*(r[2:] for r in group))))
