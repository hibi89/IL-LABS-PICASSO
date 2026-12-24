"""Reproduce the observed warning and its proper subsets. Score against public fixture evidence."""
from fixtures import fixture
from quality_engine.interactions import point, subsets
from quality_engine.logic import LogicModel
from quality_engine.contracts import canonical
from replay import load
from pathlib import Path
import json


def check(name):
    frozen = load(Path('cache1')/(name+'-search.json'))
    with fixture(name,'.') as groups:
        (_,run,rows), = groups
        clean = [run(i,row) for i,row in enumerate(rows)]
        model = LogicModel(list({canonical(y):y for y in clean}.values()))
        cases = []
        for j, mask, status in ((15,8,'UNCHANGED'),(18,49,'REVIEW')):
            design = frozen['designs'][j]
            i = design['index']
            before = set(model.inspect(clean[i])['alerts'])
            key = 'text:reason:context_conflict'
            observed = []
            for r in range(2):
                for sub in subsets(mask):
                    row = point(rows[i], design['changes'],sub)
                    result = run(i,row)
                    alerts = set(model.inspect(result)['alerts'])-before
                    observed.append((r,sub,key in alerts,result['status']))
                    assert (key in alerts)==(sub==mask)
                    if sub==mask:
                        assert result['status']==status
            cases.append(dict(block=j,mask=mask,changes={k:v for k,v in row.items() if v!=rows[i][k]},
                              observations=observed,classification='warning_false_positive'))
        return dict(name=name,cases=cases)


if __name__=='__main__':
    print(json.dumps(check('pilot-now'),ensure_ascii=False))
