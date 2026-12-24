"""Expected business projections for QE14-004. All rows are artificial."""
from hashlib import sha256
from io import StringIO
import csv
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'QE13-006'))
from rules import production, item, thousand


def checksum(value):
    return sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def source(n,unit):
    if unit=='A' and n==1000:
        return list(thousand())
    return [item(i,'2026-01-01T00:00:00+09:00',
                 (12,0,0,1,'17.75') if unit=='A' else (15,0,0,1,'10.10'),unit)
            for i in range(n if unit=='A' else 1)]


def row_result(row):
    day,qty,won = production(row)
    return dict(date=day,quantity=qty,won=won)


def csv_data(rows):
    stream = StringIO(newline='')
    writer = csv.DictWriter(stream,fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def payload(n,unit,variant):
    inputs = source(n,unit)
    expected = [dict(row,**row_result(row)) for row in inputs]
    if variant=='invalid':
        inputs[0] = dict(inputs[0],pack='0',instant='')
    if variant=='mismatch':
        expected[-1]['won'] += 1
    if variant=='duplicate':
        if len(inputs)>1:
            inputs[-1],expected[-1]=inputs[0],expected[0]
        else:
            inputs *= 2
            expected *= 2
    return dict(source=csv_data(inputs),original=csv_data(expected))


def project(rows,batches,repeats,restored):
    ordered = sorted(rows,key=lambda z:(z[0]['branch'],z[0]['item']))
    return dict(scope=checksum(ordered),n=len(ordered),batches=batches,requests=repeats,
                recovered=restored,quantity=sum(x[1]['quantity'] for x in rows),
                won=sum(x[1]['won'] for x in rows))


def expected(n,units='',edit=None,restored=False):
    records = []
    for unit in units:
        for i,base in enumerate(source(n,unit)):
            change = unit==edit and i==0
            row = dict(base,orders='18' if unit=='A' else '20') if change else base
            history = [[base,row_result(base),1,False]] if change else []
            records.append([row,row_result(row),1+change,False,history])
    return project(records,len(units),int(edit is not None),restored)


def steps(n):
    empty = expected(n)
    a = expected(n,'A')
    ab = expected(n,'AB')
    a2 = expected(n,'AB','A')
    replica = expected(n,'AB',restored=True)
    b2 = expected(n,'AB','B',True)
    def state(live,backup=False,first=None,second=None):
        return dict(live=live,backup=backup,first=first,second=second)
    start = state(empty)
    first = state(ab,True,replica)
    newer = state(a2,True,replica)
    both = state(a2,True,replica,replica)
    def step(op,s,kind='APPLIED',point='done'):
        return dict(id=op,event=op,receipt=dict(kind=kind,point=point),state=s)
    tasks = [step('invalid',start,'REJECTED','422'),
             step('duplicate',start,'REJECTED','422'),
             step('mismatch',start,'REJECTED','not_committed'),
             step('preview-a',start),
             step('cancel',start,'CANCELLED','first_row'),
             step('logging',start,'CANCELLED','before_commit'),
             step('lost-before',start,'INTERRUPTED','first_row'),
             step('lost-after',state(a),'INTERRUPTED','commit'),
             step('same-batch',state(a),'APPLIED','already_present'),
             step('preview-b',state(a)),step('migrate-b',state(ab)),
             step('backup',state(ab,True)),step('restore-now',first),
             step('same',first),step('edit-live',newer),step('retry-edit',newer),
             step('stale',newer,'REJECTED','409'),
             step('restore-point',both),step('different',both,'REJECTED','different'),
             step('edit-copy',state(a2,True,replica,b2))]
    return start,tasks
