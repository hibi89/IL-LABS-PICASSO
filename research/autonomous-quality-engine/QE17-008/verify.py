"""Replay invariant checks, comparing stable evidence only, never machine timing."""
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent


def check(path):
    record = json.loads(path.read_text(encoding='utf8'))
    groups, results = record['groups'], record['metrics']
    assert len(record['engine']) == 64 and len(record['versions']) == 4
    assert len(groups) == len(set(g['digest'] for g in groups)) == 9
    assert [g['version'] for g in groups] == ['R1','R2','R2','R3','R3','R3','HQ17','R2','R2']
    assert all(record[k] > 0 for k in ('wall_ns','cpu_ns','peak'))
    for index, group in enumerate(groups):
        assert group['epoch'] == index and group['n'] == 1200 and group['file_pairs'] == 80
        assert group['positive'] == (480 if index in (0,1,2,8) else 0)
        assert group['results'] == ({'일치':720, '보류':480} if 3 <= index <= 6 else {'일치':1200})
        assert group.pop('analyze_ns') > 0 and group.pop('prep_ns') > 0
    assert len(results) == 12
    assert {(m['epoch'], m['method']) for m in results} == {
        (epoch,method) for epoch in (3,6,7,8)
        for method in (('original','old') if epoch in (3,7) else ('original','old','new','expired'))}
    for m in results:
        epoch, method = m['epoch'], m['method']
        positive = groups[epoch]['positive']
        negative = 1200 - positive
        assert m['total'] == 1200 and m['scored'] == (0 if method == 'expired' else 1200)
        assert m['tp'] + m['fn'] + m['held_positive'] == positive
        assert m['tn'] + m['fp'] + m['held_negative'] == negative
        assert m['labels'] == (2400 if method == 'original' else 3600)
        assert m.pop('prepare_ns') > 0 and m.pop('apply_ns') > 0
        expired = method == 'expired'
        if method == 'original':
            assert m['signals'] is None
        else:
            s = m['signals']
            assert s['as_of'] == epoch and s['recent'] < s['controls'] < epoch
            assert s['score_shift'] == 0 and s['expired'] == expired
            assert s['changed_bins'] == ([1] if method == 'new' else [])
        assert m['hold'] == float(expired)
        alarm = method in ('original','old')
        assert m['fp'] == (480 if alarm and not positive else 0)
        assert m['tp'] == (480 if alarm and positive else 0)
        assert m['fpr'] == (None if expired else m['fp']/negative)
        assert m['overall_fpr'] == m['fp']/negative
        assert m['overall_recall'] == (m['tp']/positive if positive else None)
    return record['versions'],groups,results


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('enable assertions')
    expected = check(HERE/'versions.json')
    for path in sys.argv[1:]:
        assert check(Path(path)) == expected
    print('9 groups, 720 file pairs, 10800 observations, 12 decisions, replays', len(sys.argv)-1)
