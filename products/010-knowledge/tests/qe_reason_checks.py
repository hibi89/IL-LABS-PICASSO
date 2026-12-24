"""Compare frozen pilot cases and additional controlled reason changes."""
from collections import Counter
import csv
import json
from pathlib import Path
import sys
from unicodedata import normalize
from tests.qe_reasons import reasons, FORMS


def verify(folder, file):
    original = list(csv.DictReader(open('review/qe/paired.csv',encoding='utf-8')))
    paired=json.loads((folder/'comparison.json').read_text(encoding='utf-8'))
    assert len(paired)==len(original)==213
    with (folder/'reason-pairs.csv').open('x',encoding='utf-8',newline='') as out:
        writer=csv.writer(out)
        writer.writerow(['probe','fault','before','after'])
        for a,b in zip(paired,original):
            assert a['name']==b['probe'] and a['final']==bool(int(b['plus_consistency']))
            assert a['defect']==bool(int(b['fault']))==a['after']
            if a['name'].endswith('_reason'):
                assert a['reason_cases']==['check.'+a['name'][:3]+'/0001']
            writer.writerow([a['name'],int(a['defect']),int(a['final']),int(a['after'])])
    rows=json.loads(file.read_bytes())
    assert reasons(rows)['verdict']=='PASS'
    counts=Counter()
    for i,r in enumerate(rows):
        key=r['case_id']
        alt=next((v for v in rows if v['status']==r['status'] and v['reason']!=r['reason']),None)
        probes=[('registered',FORMS[key][1],[]),
                ('spacing',normalize('NFD','  '+r['reason'].replace(' ','   ')),[]),
                ('empty',' ',['invalid_reason']),
                ('contradiction',r['reason']+' 단, 위 판단은 틀렸습니다.',['unverified_reason']),
                ('swap',next(v['reason'] for v in rows if v['status']!=r['status']),['incompatible_reason'])]
        if alt:
            probes.append(('same_status_swap',alt['reason'],['incompatible_reason']))
        for name,value,expected in probes:
            copy=rows[:]
            copy[i]=dict(r,reason=value)
            report=reasons(copy)
            errors={x['id']:x['issues'] for x in report['details'] if x['issues']}
            assert errors==({'check.'+key+'/0001':expected} if expected else {}),(name,key,errors)
            counts[name]+=1
    print(counts)
    (folder/'controls.json').write_text(json.dumps(counts,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    if not __debug__:
        sys.exit('assertions required')
    verify(Path(sys.argv[1]),Path(sys.argv[2]))
