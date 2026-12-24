"""Independent state model. Only integer quantities and documented lifecycle effects."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'QE14-004'))
from state_model import source, project, row_result

CASES = ('edit','duplicate','approve','after')
ORDERS = ('left','right','free')
WON = {12:213,18:320,19:337}


def initial(case):
    assert case in CASES
    row = dict(version=1,approved=False,qty=12)
    if case=='after':
        return dict(row=dict(version=2,approved=True,qty=12),past=[row],seen=['PRECHECK'])
    return dict(row=row,past=[],seen=[])


def commands(case):
    v = initial(case)['row']['version']
    a = dict(id='COMMAND01',version=v,qty=18)
    b = dict(id='COMMAND02',version=v,qty=19)
    if case=='duplicate':
        b = a.copy()
    elif case=='approve':
        b['qty'] = None
    return dict(left=a,right=b)


def transition(state,op):
    row = state['row']
    if op['id'] not in state['seen']:
        if op['version']!=row['version']:
            return state,dict(status=409)
        value = op['qty']
        state['past'].append(row)
        state['seen'].append(op['id'])
        row = state['row'] = dict(qty=row['qty'] if value is None else value,
                                  approved=value is None,version=row['version']+1)
    return state,dict(status=200,version=row['version'],approved=row['approved'])


def expected(state,restored=False):
    def value(row):
        data = dict(source(1,'A')[0],orders=str(row['qty']))
        result = row_result(data)
        assert result['quantity']==row['qty'] and result['won']==WON[row['qty']]
        return [data,result,row['version'],row['approved']]
    entries = [[*value(state['row']),list(map(value,state['past']))]]
    return project(entries,1,len(state['seen']),restored)
