"""Two separately calculated points with equal counts, quantities, amounts and approvals."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'QE14-004'))
from state_model import csv_data,row_result,source


def inputs(n,unit):
    rows = source(n,unit)
    if unit=='A':
        for i,quantity in enumerate((12,19)):
            rows[i] = dict(rows[i],orders=str(quantity),rate='17.75')
    return rows


def files(n,unit):
    rows = inputs(n,unit)
    return dict(source=csv_data(rows),original=csv_data([dict(r,**row_result(r)) for r in rows]))


def values(original,i,current):
    def record(row,v,approved):
        return dict(source=row,result=row_result(row),version=v,approved=approved)
    states = [record(original,1,False)]
    if original['branch']=='A' and i<2:
        if i==0:
            states.append(record(original,2,True))
        if current:
            edited = dict(original,orders=('19','12')[i])
            states.append(record(edited,len(states)+1,False))
            if i==1:
                states.append(record(edited,3,True))
    return dict(states[-1],history=states[:-1])


def expected(n,current,point):
    from quality_engine.contracts import digest
    rows = [dict(key=[unit,r['item']],values=values(r,i,current)) for unit in ('A','B')
            for i,r in enumerate(inputs(n,unit))]
    return dict(point=digest(point),complete=True,
                meta=dict(batches=2,requests=4 if current else 1),rows=rows)


def total(view):
    items = [r['values'] for r in view['rows']]
    return [len(items),sum(r['result']['quantity'] for r in items),
            sum(r['result']['won'] for r in items),sum(r['approved'] for r in items)]


def proof(n):
    a,b = [expected(n,k,None) for k in (False,True)]
    assert total(a)==total(b) and total(a)[3]==1 and a['rows']!=b['rows']
    for state in (a,b):
        assert sorted((r['values']['result']['quantity'],r['values']['result']['won'])
                      for r in state['rows'][:2])==[(12,213),(19,337)]
    return total(a)
