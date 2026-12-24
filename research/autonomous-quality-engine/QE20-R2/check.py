"""Offline checks of R2. Does not import or execute a product or its adapter."""
from collections import Counter
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
OLD = ROOT.parent/'QE20-R1'/'measurements'
NEW = ROOT/'measurements'
ENGINE = '728e5dea2bb71f93e733a4966fd54f58716b65b1cc129bff9e449a7e1ad4c37b'


def data(p):
    return json.loads(p.read_bytes())


def development():
    visits = traces = groups = 0
    different = []
    outcomes = Counter()
    for name in ('md','md-now','bid','desk','onto','pilot','pilot-now'):
        file = name+'.json'
        for a,b in zip(data(OLD/file),data(NEW/file),strict=True):
            assert b['engine']==ENGINE and a['engine']!=ENGINE and b['name']==name
            assert all(a[k]==b[k] for k in ('name','group','calls','source','files',
                       'identity','outcomes','flagged','traces','full_match'))
            if b['full_match']:
                assert a['evidence']==b['evidence']
            else:
                different.append(name)
            assert len(b['traces'])==24 and all(t['match'] for t in b['traces'])
            assert re.fullmatch('[a-f0-9]{64}',b['evidence'])
            visits += b['calls']
            outcomes.update(b['outcomes'])
            traces += len(b['traces'])
            groups += 1
    assert (visits,groups,traces)==(11306,11,264) and different==['pilot','pilot-now']
    assert outcomes==dict(ok=10336,rejected=672)
    print('R2: 11306 calls, 11 groups, 264 matching traces, two unresolved historical output differences')


def cases():
    direct = verified = reference = total = num = extra = reused = 0
    for name,expected in [('F1',4),('F2',6),('F3',7)]:
        file = name+'.json'
        old,new = data(OLD/file),data(NEW/file)
        assert new['name']==name and new['engine']==ENGINE and new['full_match'] and new['unchanged']
        assert all(new[k]==old[k] for k in ('source','files','tested','calls'))
        assert new['calls']==1300 and new['tested']==1280
        direct += new['calls']
        verified += new['tested']
        previous,now = old['outcomes'],new['outcomes']
        targets = {k.removesuffix('-all')+'-reuse' for k in previous if k.endswith('-all')}
        assert set(now)==set(previous)|targets
        for key,x in now.items():
            assert x['verified']=='VERIFIED'
            assert x['calls']==sum(x['phases'].values())+x['added']
            assert x['checks']==x['phases'].get('verification',0)+x['added']
            assert all(re.fullmatch('[a-f0-9]{64}',x[k]) for k in ('plan','evidence','order','observed'))
            num += 1
            total += x['calls']
            extra += x['added']
            if key in previous:
                old_case = previous[key]
                assert all(x.get(k)==old_case[k] for k in old_case if k not in
                           ('plan','evidence','seconds','cpu','peak_bytes'))
                assert x['plan']!=old_case['plan']
                reference += x['calls']
                continue
            mode = key.removesuffix('-reuse')
            a = now[mode+'-all']
            for k in ('order','observed','suite','fixed','linked','phases','status','counts',
                      'stops','minima','extra','sample','judgments','complete','overlap'):
                assert x.get(k)==a.get(k),(name,key,k)
            assert x['linked'] and x['status']=='HOLD'
            assert x['plan']!=a['plan']
            if mode=='partial':
                assert x['fixed']=='HOLD' and x['extra']=='NOT_RUN' and not x['added']
                assert x['calls']==a['calls']==106 and x['stops']==[32]
                continue
            assert x['fixed']=='VERIFIED_CANDIDATE' and x['extra']=='VERIFIED_OBSERVATIONS'
            assert x['complete']==64 and x['overlap']==expected
            assert x['reused']==4*expected and a['reused']==0
            assert x['added']+x['reused']==a['added']==256
            assert x['calls']+x['reused']==a['calls']
            assert x['stops']==[32,now[mode]['calls']+13]
            assert all(re.fullmatch('[a-f0-9]{64}',x[k]) for k in ('judgments','sample'))
            reused += x['reused']
            print(name, 'same 4 x 64 results', a['calls'], 'to', x['calls'])
    assert (direct,verified,reference)==(3900,3840,1815)
    assert (num,total,extra,reused)==(16,2906,1468,68)
    print('R2: 3840 cases, 16 campaigns, 2906 calls including 1468 extra checks, 68 reused')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('run with assertions enabled')
    development()
    cases()
