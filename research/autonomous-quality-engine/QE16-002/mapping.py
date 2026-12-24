"""Historical mapping regression. Pure functional inputs. No application storage."""
from pathlib import Path
from hashlib import sha256
import json
import sys
from quality_engine.causes import reduce_case


def audit(folder, version):
    folder = Path(folder).resolve()
    def manifest():
        return {p.name:sha256(p.read_bytes()).hexdigest() for p in folder.glob('*.py')}
    before = manifest()
    sys.path.insert(0,str(folder))
    import engine
    assert Path(engine.__file__).parent==folder
    labels = 'row_id vendor po line sku date qty uom item price tax_code'.split()
    record = 'T V P 01 S 2026-01-01 2 ea I 100 x'.split()
    assert len(labels)==len(record)
    def contents(fields=labels, values=record):
        return (','.join(fields)+'\n'+','.join(values)+'\n').encode()
    raw = contents()
    observations = []
    def read(source,mapping):
        try:
            (row,), _ = engine.parse('orders','orders.csv',source,mapping)
            result = [row['qty'],row['price']]
        except ValueError:
            result = 'REJECTED'
        observations.append(result)
        return result
    valid = ['2','100']
    assert read(raw,{})==valid
    assert read(contents(labels[::-1],record[::-1]),{})==valid
    assert read(contents(['units_custom' if f=='qty' else f for f in labels]),
                {'qty':'units_custom'})==valid
    def check(bits):
        mapping = {a:b for a,b in [('qty','price'),('price','qty')] if bits[a]}
        result = read(raw,mapping)
        if len(mapping)==1:
            assert result=='REJECTED'
        return result!='REJECTED' and result!=valid
    rows = [dict(qty=bool(m&1),price=bool(m&2)) for m in range(4)]
    matrix = [check(x) for x in rows]
    minimum = reduce_case(check, rows[0], rows[-1], budget=5,
                          scope=dict(revision=version,state='empty',clock=0,oracle='mapping-v1'))
    assert before==manifest()
    print(json.dumps(dict(version=version,source=before,unchanged=True,inputs=sha256(raw).hexdigest(),
                          calls=len(observations),matrix=matrix,controls=observations[:3],
                          observed=observations[3:7],reason=minimum['reason'],
                          minimality=minimum['minimality'],changes=minimum['changes']),sort_keys=True))


if __name__=='__main__':
    audit(*sys.argv[1:])
