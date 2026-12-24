from quality_engine.selective import profile
from pathlib import Path
import json, hashlib

profiles = []
for base in map(Path, ('md','pilot')):
    runs = json.loads((base/'review/qe/seven_live.json').read_text())
    profiles.append([profile(json.loads((base/f'seven_{k}.json').read_text()), v['trace'])
                     for k,v in runs.items()])
data = json.dumps(profiles,sort_keys=True).encode()
Path('wd/shapes.json').write_bytes(data)
print(hashlib.sha256(data).hexdigest())
