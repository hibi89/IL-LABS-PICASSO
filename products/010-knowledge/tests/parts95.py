"""Additional contract tests. No business data or network."""
from datetime import date,timedelta
from itertools import product
from pathlib import Path
import csv,io,secrets,json,sys
from src import contract as c, decision as d, vault as v

def source():
    folder=Path(__file__).parent/'public'
    files={k:(folder/k).read_bytes() for k in c.HEADERS}
    group=['ALL','FIN','HR']
    raw=c.parse(files,group)
    for k in files:
        rows=list(csv.reader(io.StringIO(files[k].decode('utf-8-sig'))))
        buf=io.StringIO()
        csv.writer(buf).writerows([r[::-1] for r in rows])
        changed=c.parse({**files,k:buf.getvalue().encode('utf-8-sig')},group)
        assert raw['rows'].keys()==changed['rows'].keys()
        for key,r in raw['rows'].items():
            assert all(r[h]==changed['rows'][key][h] for h in c.HEADERS['clauses.csv'])
    return len(files)
def dates():
    n=0
    for year in [2000,2024,2025,2100]:
        start=date(year,2,28)
        for duration in (1,2,3,30):
            end=start+timedelta(days=duration)
            for offset in range(-2,33):
                r={'start':str(start),'end':str(end)}
                assert d.covers(r,str(start+timedelta(days=offset)))==(0<=offset<duration)
                n+=1
    return n
def permissions():
    n=0
    for role,on,member,deny,approved,visible in product(['operator','reader','editor','approver'],*[range(2)]*5):
        actor=dict(enabled=on,role=role,groups=['FIN'] if member else ['ALL'],deny=[{'doc':'A'}] if deny else [])
        row=dict(doc='A',acl='FIN',published='2026-02-01',state='APPROVED' if approved else 'DRAFT')
        ok=d.qualified({'a':row},actor,'2026-02-01' if visible else '2026-01-31')
        assert bool(ok)==bool(role!='operator' and on and member and not deny and approved and visible)
        n+=1
    return n
def chain():
    for n in range(1,21):
        path=[str(i) for i in range(n+1)]
        links=[dict(old_id=i,new_id=j) for i,j in zip(path,path[1:])]
        result=dict(before_ids=['0'],after_ids=[str(n)],links=links[::-1]+links,reuse=[{'row':{'id':'R'}}])
        assert d.dependencies(result)==sorted(path+['R'])
    return 20
def media():
    key=secrets.token_bytes(32)
    for kind,other in [('backup','roster'),('roster','backup')]:
        body=dict(schema=v.SCHEMA,kind=kind,note='합성 자료')
        test=v.portable_pack(key,kind,body)
        assert v.portable_open(key,kind,test)==body
        try:v.portable_open(key,other,test)
        except c.Fault as e:assert e.code=='BACKUP'
        else:raise AssertionError(kind)
    return 4
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    result={}
    for i,fn in enumerate((source,dates,permissions,chain,media),1):
        result['X'+str(i)]=fn()
    print(result)
    Path(sys.argv[1]).write_text(json.dumps(result),encoding='utf8')
