"""Cross-check the pre-existing integer ledger without importing a target program."""
from collections import Counter
from decimal import Decimal, localcontext, ROUND_HALF_UP
from hashlib import sha256
from pathlib import Path
import sys, json, zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import cases

TOKEN = '7a13a1483f37ff88bfa46051fbe33fafaccaf78248771a51413a65fc782225c4'


def sha(raw):
    return sha256(raw).hexdigest()


def sources(archive):
    folder, = (archive/'02_기록').glob('*ax300-report_HQ17/outputs')
    package = folder/'Delivery.zip'
    assert sha(package.read_bytes())==cases.PACKAGE
    assert sha((folder/'사례.txt').read_bytes())==cases.CASES
    with zipfile.ZipFile(package) as z:
        policy = z.read('운영.txt')
    assert sha(policy)==cases.DOCUMENT
    return package,policy


def compiled(row):
    from quality_engine.quantities import assess
    f = row['fields']
    fmt,p = row['fmt'],f[8]
    policy = dict(approval=p,unit='to_percent' if fmt.endswith('%') else 'same',
                  display='raw' if fmt=='General' else len(fmt.rstrip('%').split('.')[1]))
    ref = dict(policy,stored=f[6 if row['source'][0]=='G' else 7],operation='read')
    if row['formula']:
        ref.update(operation='ratio',numerator=str(f[9]),denominator=str(f[10]),
                   tolerance='0.000000000001')
    got = assess(ref)
    return ref,got


def independent(row):
    # Separate Decimal computation. Directly recheck cells, displayed scale and unrounded delta.
    f = row['fields']
    p,fmt = f[8],row['fmt']
    before = Decimal(f[6])
    after = Decimal(f[7]) if f[7] is not None else None
    if not row['formula']:
        if fmt.endswith('%'):
            if row['source'][0]=='G':
                before *= 100
            else:
                after *= 100
        if fmt!='General':
            original = before if row['source'][0]=='G' else after
            display = original.quantize(Decimal(1).scaleb(-p-1))
            quantum = Decimal(1).scaleb(-p)
            hold = display.quantize(quantum)!=original.quantize(quantum)
        else:
            hold = False
    elif f[10]==0:
        assert row['trial']=='zero'
        return '보류'
    elif after is None:
        assert row['trial']=='missing'
        return '미판정'
    else:
        calculated = Decimal(f[9])/Decimal(f[10])
        hold = abs(after-calculated)*100>Decimal('0.000000000001')
        after = calculated*100
    approved = [int((x*10**p).to_integral_value()) for x in (before,after,after-before)]
    assert approved==row['approved']
    return '보류' if hold else '불일치' if row['alter'] else '일치'


def check(engine,archive):
    sys.path.insert(0,str(engine.resolve()))
    from quality_engine.contracts import digest
    from quality_engine.quantities import derive
    from quality_engine.reference import Reference
    package,policy = sources(archive)
    d = json.loads((HERE/'cases.json').read_text(encoding='utf8'))
    assert d==cases.ledger() and sha(cases.serialize(d))==digest(d)==TOKEN
    inputs,outputs = [],[]
    with localcontext() as ctx:
        ctx.prec = 80
        ctx.rounding = ROUND_HALF_UP
        for i,r in enumerate(d['display']+d['ratio']):
            x,answer = compiled(r)
            expected = r['expect']
            assert independent(r)==expected
            assert answer.state=={'보류':'HOLD','미판정':'UNASSESSED'}.get(expected,'VALUE')
            if answer.state=='VALUE':
                field = 0 if r['source'].startswith('G') else 1
                assert answer.value==cases.text(r['approved'][field],r['fields'][8])
            inputs.append(dict(index=i,input=x,rule=r['family'],sources=['manual']))
            outputs.append(dict(index=i,input=x,value=answer.payload() if expected!='미판정' else None))
    specification = dict(schema=1,id='measured-column',cases=inputs,sources=dict(manual=cases.DOCUMENT))
    manifest,scope = derive(specification)
    reference = Reference(manifest,{'manual':policy})
    evidence = dict(schema=1,reference_id=scope['manifest_id'],revision='calculation',rows=outputs)
    # Arithmetic only. Product observations are compared to the independent statements in observe.py.
    report = reference.review(evidence)
    assert report['status']=='HOLD' and report['counts']==dict(PASS=284,HOLD=128,UNASSESSED=20)
    return d,package,dict(ledger=TOKEN,manifest_id=scope['manifest_id'],arithmetic=report['counts'],
                          document=cases.DOCUMENT,instructions=cases.CASES,package=cases.PACKAGE)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('enable assertions')
    print(check(*(Path(k).resolve() for k in sys.argv[1:]))[2])
