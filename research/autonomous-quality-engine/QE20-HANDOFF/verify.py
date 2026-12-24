"""Read-only consistency check for the 60e9a1a evaluation snapshot.

No target, adapter, engine, network access, third-party package or write required.
Run under CPython 3.11+ with assertions enabled, from any working directory.
"""
from collections import Counter, defaultdict
from csv import DictReader
from hashlib import sha256
from pathlib import Path
from statistics import mean, stdev
import json
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BUDGETS = (180, 340, 480, 660)
FINAL = (180, 336, 340, 480, 660)


def data(name):
    return json.loads((ROOT / name).read_bytes())


def lines(name):
    return [json.loads(row) for row in (ROOT / name).read_bytes().splitlines()]


def table(name):
    with (ROOT / name).open(encoding='utf8', newline='') as f:
        rows = list(DictReader(f))
    assert all(None not in row and None not in row.values() for row in rows)
    return rows


def verify_files():
    manifest = json.loads((HERE / 'manifest.json').read_bytes())
    assert len(manifest) == 167
    for name, expected in manifest.items():
        p = ROOT / name
        assert p.is_file() and not p.is_symlink() and ROOT in p.resolve().parents
        raw = p.read_bytes()
        if p.suffix != '.gz':
            raw = raw.replace(b'\r\n', b'\n')
        if sha256(raw).hexdigest() != expected:
            raise ValueError('changed evidence: ' + name)
    print(len(manifest), 'tracked files checked (text newlines normalized)')


def frozen_checks():
    # Fixed, reviewed measurement validators only. Never load a command from data.
    for name, args in [('QE10-002/check.py', []),
                       ('QE15-001/check_evidence.py', ['--direct']),
                       ('QE11-003/verify_cost.py', []),
                       ('QE20-F2/check.py', []), ('QE20-F3/check.py', []),
                       ('QE20-R1/check.py', []), ('QE20-R2/check.py', [])]:
        completed = subprocess.run([sys.executable, '-I', '-B', str(ROOT / name), *args],
                                   stdout=subprocess.PIPE, check=True, timeout=180)
        print(name, completed.stdout.decode('utf8').splitlines()[-1])


def verified_repair(evidence, failures):
    assert evidence['status'] == 'VERIFIED_CANDIDATE' and not evidence['merged']
    assert all(evidence[k] for k in ('stable', 'reproduced', 'unchanged', 'integrity'))
    assert evidence['before'] != evidence['after'] and evidence['calls'] == 16
    assert len(evidence['observations']) == 4
    for i, run in enumerate(evidence['observations']):
        expected = 0 if i % 2 else failures
        assert [r['status'] for r in run] == ['FAIL'] * expected + ['PASS'] * (4 - expected)


def history():
    for v, differences, desk in [('311', 20, 1762), ('313', 0, 1763)]:
        d = data('QE10-001/win' + v + '.json')
        assert d['desk']['counts']['23'] == [2578, 2567, 2572]
        assert d['bid']['counts']['23'] == [2572, 2588, 2586]
        assert d['desk']['counts']['8'][2] == desk and d['bid']['counts']['8'][2] == 1741
        assert sum(len(t['archived_cell_diff']) for t in d.values()) == differences
    cases = lines('QE16-001/history.jsonl')
    assert len(cases) == 7 and all(x['unchanged'] for x in cases)
    bad = {t['sha'][:7]: sorted(k for k, v in t['results'].items() if not v['matched'])
           for t in cases}
    assert bad == {'a094796': ['blank', 'extra'], '0c51b8e': ['short'], '6998c91': ['short'],
                   '7c2344f': ['blank'], 'fe15ff5': ['blank'], '07ff807': [], 'onto-sr': []}
    proof = data('QE19-001/proof.json')
    hashes = {t['sha']: t['source'] for t in cases}
    assert proof['minimal']['case'] == [''] and proof['minimal']['calls'] == 5
    assert proof['minimal']['minimality'] == 'smallest_within_changes'
    assert (proof['repair']['before'], proof['repair']['after']) == (hashes[proof['old']], hashes[proof['new']])
    verified_repair(proof['repair'], 1)
    mappings = lines('QE16-002/mapping.jsonl')
    assert [m['calls'] for m in mappings] == [12, 9, 9] and all(m['unchanged'] for m in mappings)
    assert [m['matrix'] for m in mappings] == [[False] * 3 + [True], [False] * 4, [False] * 4]
    assert mappings[0]['changes'] == ['price', 'qty']
    for suffix in ('', '-now'):
        reviewed = data('QE16-003/reviews3-pilot' + suffix + '.json')
        rows = reviewed['entries']
        assert reviewed['classification'] == 'false_positive_on_review' and len(rows) == 5
        assert {(r['block'], r['mask']) for r in rows} == {(15, 8), (15, 9), (15, 10), (18, 49), (18, 53)}
        assert all(r['repeats'] == 2 for r in rows)
    print('History: interpreter drift, three past CSV failures, one mapping contrast and five reviewed warnings')


def grouped(raw, summary, reference, reps):
    groups = defaultdict(dict)
    for row in raw:
        key = row['mode'], row['method'], int(row['budget'])
        i = int(row['rep'])
        assert i not in groups[key] and row['d'] == '6' and row['total'] == row['feasible']
        groups[key][i] = row
        n = int(row['found'])
        assert n == sum(int(row[k]) for k in ('positive3', 'mixed3', 'mixed4', 'exact'))
        assert 0 <= n <= int(row['total'])
        for pct, field in [(1, 'first'), (80, 'at80'), (95, 'at95')]:
            assert bool(row[field]) == (100 * n >= pct * int(row['total']))
            assert not row[field] or 0 < int(row[field]) <= key[2]
    assert len(groups) == len(summary) == len({(x['mode'], x['method'], x['budget']) for x in summary})
    for cell in summary:
        m, k, b = cell['mode'], cell['method'], int(cell['budget'])
        sample, base = groups[m, k, b], groups[m, reference, b]
        assert sample.keys() == base.keys() == set(reps)
        assert int(cell['n']) == len(sample) == 150
        for field in ('total', 'feasible', 'found'):
            assert sum(int(x[field]) for x in sample.values()) == int(cell[field])
        assert float(cell['pct']) == round(100 * int(cell['found']) / int(cell['total']), 3)
        diff = [100 * int(sample[i]['found']) / int(sample[i]['total']) -
                100 * int(base[i]['found']) / int(base[i]['total']) for i in reps]
        assert abs(float(cell['delta']) - mean(diff)) < .000501
        assert abs(float(cell['half95']) - 1.96 * stdev(diff) / len(diff) ** .5) < .000501
        for pct in ('80', '95'):
            assert int(cell['reached' + pct]) == sum(bool(x['at' + pct]) for x in sample.values())
    return groups


def transfer():
    counts = Counter()
    for version in (1, 2):
        folder = ROOT / ('QE18-00' + str(version))
        summaries = sorted(folder.glob('*-summary.csv'))
        assert len(summaries) == 5
        for path in summaries:
            cells = table(path)
            methods = ('11', '18', '15-hull') if version == 1 else ('11', '18')
            expected = {(k, b) for k in methods for b in BUDGETS}
            assert len(cells) == len(expected)
            assert {(r['method'], int(r['budget'])) for r in cells} == expected
            if version == 1:
                assert all(float(t['delta']) == float(t['half95']) == 0 for t in cells if t['method'] in ('11', '18'))
                for b in BUDGETS:
                    assert len({r['found'] for r in cells if int(r['budget']) == b and r['method'] in ('11', '18')}) == 1
                continue
            raw = table(path.with_name(path.name.replace('-summary', '-pairs')))
            assert len(raw) == 1200
            grouped(raw, cells, '11', range(300, 450))
            for t in cells:
                if t['method'] != '18':
                    continue
                d = float(t['delta'])
                assert abs(d) <= float(t['half95'])
                counts[(d > 0) - (d < 0)] += 1
    assert counts == {1: 8, 0: 6, -1: 6}
    print('Transfer v1: 20 summary ties. v2: 6000 rows, 8/6/6 signs, every interval spans zero')


def first_final():
    facts = data('QE20-F1/summary.json')
    assert facts['calls'] == 1300 and facts['tested'] == facts['exact'] == 1280 and not facts['alerts']
    assert facts['history'] == {'sources': [], 'bias': {}}
    proof = data('QE20-F1/repair.json')
    assert proof['pause_calls'] == 32 and proof['status'] == 'HOLD' and proof['original_unchanged']
    assert proof['costs']['calls'] == sum(proof['costs']['phases'].values()) == 85
    assert proof['counts'] == {'FAIL': 48, 'PASS': 16}
    assert proof['minimum']['changes'] == ['first_extra'] and proof['minimum']['reason'] == 'reproduced'
    assert proof['repair']['after'] == facts['source']
    verified_repair(proof['repair'], 2)
    live = table('QE20-F1/live.csv')
    arms = {t['method'] for t in live}
    assert len(arms) == 12 and len(live) == 180 and sum(int(t['budget']) for t in live) == 71856
    for k in arms:
        for b in FINAL:
            sample = [t for t in live if t['method'] == k and int(t['budget']) == b]
            assert len(sample) == 3 and {int(t['rep']) for t in sample} == {0, 1, 2}
            assert len({t['trace'] for t in sample}) == 1
            assert all(t['warnings'] == '0' and t['training'] == '20' for t in sample)
    raw, cells = table('QE20-F1/pairs.csv'), table('QE20-F1/summary.csv')
    assert len(raw) == 18000 and len(cells) == 120
    groups = grouped(raw, cells, '7', range(150))
    assert set(groups) == {(m, k, b) for b in FINAL for m in ('mixed', 'same', 'double', 'exact')
                           for k in (arms if m == 'mixed' else ('7', '15', '15-hull', '18'))}
    assert all(int(t['total']) == (40 if t['mode'] in ('same', 'double') else 20) for t in raw)
    print('QE20-F1: 18000 rows, 120 cells, 180 direct runs (71856 requested calls), one restored mutation')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('run without -O or -OO')
    verify_files()
    history()
    transfer()
    first_final()
    frozen_checks()
    print('Consistency checks passed. No rerun of target code, certification or release decision.')
