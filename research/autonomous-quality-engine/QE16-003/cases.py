"""After-the-fact review of each flagged synthetic case. Never used as a planner."""
import csv
from pathlib import Path
import json
import sys
from fixtures import fixture
from replay import load
from quality_engine.contracts import canonical,digest
from quality_engine.interactions import point
from quality_engine.logic import LogicModel

EXPECTED = {(15,8):'T1',(15,9):'T1',(15,10):'T1',(18,49):'D1',(18,53):'D1'}


def evaluate(name):
    f = load(Path('cache1')/(name+'-search.json'))
    cases = {(j,m) for j,group in enumerate(f['observed']) for m,(_,signals,_) in enumerate(group)
             if signals}
    assert cases==EXPECTED.keys()
    origin = Path('source')/name/'products/010-knowledge/tests/public/clauses.csv'
    with origin.open(encoding='utf-8-sig',newline='') as stream:
        evidence = list(csv.DictReader(stream))
    with fixture(name,'.') as groups:
        (_,run,rows), = groups
        clean = [run(i,row) for i,row in enumerate(rows)]
        model = LogicModel(list({canonical(y):y for y in clean}.values()))
        entries = []
        for j,m in sorted(cases):
            b = f['designs'][j]
            i = b['index']
            x = point(rows[i],b['changes'],m)
            key = EXPECTED[j,m]
            anchors = []
            for field in ('d1','d2'):
                day = x[field]
                matches = [r for r in evidence if r['state']=='APPROVED' and r['acl']=='ALL'
                           and r['published']<=x['known'] and r['title']==x['query']
                           and r['event']==x['event'] and r['scope'] in ('ALL',x['scope'])
                           and r['start']<=day and (not r['end'] or day<r['end'])]
                assert len(matches)==1 and matches[0]['id']==key
                anchors.append(matches[0])
            assert anchors[0]==anchors[1]
            manual = anchors[0]['review']=='MANUAL'
            expected = ('REVIEW','NO') if manual else ('UNCHANGED','YES')
            before = set(model.inspect(clean[i])['alerts'])
            hashes = []
            for _ in range(2):
                observed = run(i,x)
                assert set(model.inspect(observed)['alerts'])-before=={'text:reason:context_conflict'}
                assert observed['before_ids']==observed['after_ids']==[key]
                assert (observed['status'],observed['certainty'])==expected
                detail = observed['reason']
                assert ('해석이 필요' in detail if manual else '번호와 내용이 같' in detail)
                hashes.append(digest(observed))
            assert hashes[0]==hashes[1]
            entries.append(dict(block=j,mask=m,source=key,scope=x['scope'],start=x['d1'],
                                end=x['d2'],known=x['known'],source_id=digest(anchors[0]),
                                expected=expected,observation=hashes[0],repeats=len(hashes)))
    return dict(name=name,classification='false_positive_on_review',calls=len(rows)+10,entries=entries)


if __name__=='__main__':
    assert sys.argv[1] in ('pilot','pilot-now')
    print(json.dumps(evaluate(sys.argv[1]),ensure_ascii=False,indent=2))
