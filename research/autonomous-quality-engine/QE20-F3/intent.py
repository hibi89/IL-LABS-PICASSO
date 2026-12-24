"""Reviewed offline adapter. Only plan data, no executor or external service."""
from hashlib import sha256
from importlib.util import spec_from_file_location, module_from_spec
from pathlib import Path
import sys

from quality_engine.explore import Rejected

ROOT = Path('source/haef/apps/ax-flow').resolve()
SOURCE = ROOT/'axflow/planner.py'
EXPECTED = '1d9ceb90ab6cbd1c4fbb267c766f9b9b696c84111ecf7634f85d69c5be2b957f'
FILES = {'planner':EXPECTED,
         'engine':'226f9c3d11b00d8e1be235203ec6773b8645d17269b5a992bbb2e5a70ab35a7c',
         'templates':'6ed587ee0a043975ee59f3c99787051807b1db84f75c98c9abbaF4de73a04738'.lower(),
         '__init__':'778df2a106528bfd58bc48331be370bb4557e2e9ef1149ae714be52e1a04257b'}
ROWS = [dict(korean=False,inclusive=False,upper=False,decimal=False,quantity=False,region=False)
        for _ in range(20)]


def checked():
    for key,signature in FILES.items():
        if sha256((ROOT/'axflow'/(key+'.py')).read_bytes()).hexdigest()!=signature:
            raise ValueError('source mismatch '+key)


def revisions():
    checked()
    original = SOURCE.read_bytes()
    a = b'">=": "gte"'
    b = b'else "upper"'
    assert original.count(a)==original.count(b)==1
    partial = original.replace(b,b'else "lower"')
    mutant = partial.replace(a,b'">=": "gt"')
    return original,mutant,partial


def sentence(i,x):
    field = 'quantity' if x['quantity'] else 'amount'
    col = 'region' if x['region'] else 'name'
    threshold = i+(3.75 if x['decimal'] else 10)
    if x['korean']:
        case = '대문자' if x['upper'] else '소문자'
        comp = '이상' if x['inclusive'] else '초과'
        return f'CSV의 {col} 열을 {case}로 변경하고 {field}가 {threshold} {comp}인 행을 로컬 SQLite에 저장해줘'
    case = 'Uppercase' if x['upper'] else 'Lowercase'
    comp = '>=' if x['inclusive'] else '>'
    return f'{case} the {col} column and import this CSV where {field} {comp} {threshold} into SQLite'


def connect(path=SOURCE):
    if path.read_bytes() not in revisions():
        raise ValueError('unknown code')
    if str(ROOT) not in sys.path:
        sys.path.insert(0,str(ROOT))
    from axflow import engine,templates
    assert all(Path(m.__file__).resolve().parent==ROOT/'axflow' for m in (engine,templates))
    spec = spec_from_file_location('axflow.review_planner',path)
    planner = module_from_spec(spec)
    spec.loader.exec_module(planner)
    def run(i,x):
        try:
            return planner.plan_request(sentence(i,x),f'block{i}.csv')
        except engine.PlanError as exc:
            raise Rejected() from exc
    return run
