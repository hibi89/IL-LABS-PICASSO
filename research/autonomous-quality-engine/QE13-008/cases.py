"""Freeze synthetic workbook cells and presentation claims before invoking the reader."""
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
DOCUMENT = '575f7b64eff8b5f5d896da183ab4ccb9654bd98821d581e54a92f8ceb52c3903'
PACKAGE = 'a82fddaf72deb4c327ffe42d2f4ab83e0675dfd629cfd80284ac5628c124e7b9'
CASES = '0eacb458566b62d6d9e4dd2593a81a77ec5e51fa703829255d4148bfb2153123'
HEADERS = '번호 지표 대상 전기 당기 단위 이전 현재 소수 분자 분모 고객 판본 공식 담당 반올림'.split()


def text(n,p=0):
    q = str(abs(n)).rjust(p+1,'0')
    return ('-' if n<0 else '')+(q if not p else q[:-p]+'.'+q[-p:])


def nearest(n,d):
    return (2*n+d)//(2*d)


def entry(i,tag,column,g,h,fmt,p,a,b,change,expect,trial,*,j=None,k=None,alter=False):
    row = i%15
    num = row+2
    label = '수율'+str(100+row)
    assert b>a and change>0
    kind = '입력' if j is None else '비율'
    fields = ['Q'+str(row),label,'A공장','2025년','2026년','%',g,h,p,j,k,'LAB','V2',kind,'SA','반올림']
    phrase = (f'{label} | A공장 | 2025년 {text(a,p)}% → 2026년 {text(b+int(alter),p)}% | '
              f'+{text(change,p)}%p 상승')
    return dict(family=tag,id=i,file=i//15,row=num,source=column+str(num),fields=fields,
                fmt=fmt,formula=f'J{num}/K{num}' if j is not None else None,
                location='S01.D'+str(row+3)+'.P1.1',phrase=phrase,expect=expect,
                trial=trial,alter=alter,approved=[a,b,change])


def display():
    for i,(col,p,form,tail,alter) in enumerate(product(
            'GH',range(3),('raw','decimal','percent'),(44,45,49,50,51,55,99),(False,True))):
        extra = 2 if form=='percent' else 0
        fmt = 'General' if form=='raw' else '0.'+'0'*(p+1)+('%' if extra else '')
        ticks = 100*(10**p*(80+tail%10))+tail
        v = text(ticks,p+2+extra)
        g,h = (v,'95') if col=='G' else ('50',v)
        a,b = (ticks,95*10**(p+2)) if col=='G' else (50*10**(p+2),ticks)
        direct = nearest(ticks,100)
        conflict = form!='raw' and nearest(nearest(ticks,10),10)!=direct
        status = '보류' if conflict else '불일치' if alter else '일치'
        yield entry(i,'display',col,g,h,fmt,p,nearest(a,100),nearest(b,100),
                    nearest(b-a,100),status,form+'-'+str(tail),alter=alter)


def ratio():
    for i,(group,delta) in enumerate(product(range(20),(-2,-1,0,1,2,'third-in','third-out','zero','missing'))):
        g = 40+group
        j,k = 80+(group%10),100
        cached = None
        if delta=='zero':
            k = 0
            approved = 800
            status = '보류'
        else:
            if delta in ('third-in','third-out'):
                j,k = 2,3
                cached = '0.66666666666667' if delta=='third-in' else '0.66666666666668'
            elif delta!='missing':
                cached = text(j*10**12+delta,14)
            approved = nearest(1000*j,k)
            if cached is None:
                status = '미판정'
            else:
                ticks = int(cached.replace('.',''))
                # Difference in percentage points is <= 10^-12 iff
                # abs(cached_integer * k - j * 10^14) <= k.
                status = '일치' if abs(ticks*k-j*10**14)<=k else '보류'
        yield entry(i,'ratio','H',str(g),cached,'0.0%',1,g*10,approved,approved-g*10,
                    status,str(delta),j=j,k=k)


def ledger():
    return dict(schema=1,document=DOCUMENT,package=PACKAGE,instructions=CASES,
                heading='REVIEW / LAB / V2',headers=HEADERS,display=list(display()),ratio=list(ratio()))


def serialize(d):
    return json.dumps(d,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf8')


def freeze():
    path = HERE/'cases.json'
    obj = ledger()
    for key in ('display','ratio'):
        rows = obj[key]
        assert len(rows)>=150 and len({serialize(r['fields']+[r['phrase'],r['fmt']]) for r in rows})==len(rows)
        print(key,len(rows),Counter(r['expect'] for r in rows))
    with path.open('xb') as stream:
        stream.write(serialize(obj)+b'\n')
    print('ledger',sha256(serialize(obj)).hexdigest())


if __name__=='__main__':
    if not __debug__ or sys.argv[1:]!=['freeze']:
        raise SystemExit('use freeze once with assertions enabled')
    freeze()
