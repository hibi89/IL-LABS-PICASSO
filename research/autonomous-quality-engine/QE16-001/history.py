"""Read-only historical pair verification, with separate Python processes per revision."""
import json
import sys
from pathlib import Path
from hashlib import sha256

CASES = {'valid':(b'a,b\n1,2\n','two'),
         'extra':(b'a,b\n1,2,3\n','rejected'),
         'short':(b'a,b\n1\n','missing'),
         'blank':(b'a,b\n\n1,2\n','rejected')}


def snapshot(path):
    return {str(p.relative_to(path)):sha256(p.read_bytes()).hexdigest()
            for p in path.rglob('*.py')}


def verify(folder):
    before = snapshot(folder)
    sys.path.insert(0,str(folder))
    import backend.app.main as app
    import pandas as pd
    assert Path(app.__file__).resolve()==folder/'backend/app/main.py'
    result = {}
    for case,(data,expected) in CASES.items():
        try:
            frame = app._read_csv_from_bytes(data,encoding='utf-8')
            outcome = 'other'
            if frame.shape==(1,2) and list(frame.columns)==['a','b'] and frame.iloc[0,0]==1:
                if pd.isna(frame.iloc[0,1]):
                    outcome = 'missing'
                elif frame.iloc[0,1]==2:
                    outcome = 'two'
        except ValueError:
            outcome = 'rejected'
        result[case] = dict(outcome=outcome,expected=expected,matched=outcome==expected)
    assert before==snapshot(folder)
    print(json.dumps(dict(sha=folder.name,source=before[str(Path('backend/app/main.py'))],
                          pandas=pd.__version__,results=result,unchanged=True)))


if __name__=='__main__':
    verify(Path(sys.argv[1]).resolve())
