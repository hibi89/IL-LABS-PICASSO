"""Synthetic, local tie-contract adapter. No labels or prior sightings in the callback."""
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
from subprocess import PIPE, Popen

SOURCE = Path("source/rag/enterprise/p85-bm25.mjs").resolve()
WORKER = Path(__file__).with_suffix('.mjs').resolve()
EXPECTED = 'ba31da1e010af73a616f1cb0cc55ce59a9b6eab0eb321f89ba4a259bff7c0d27'
FIELDS = ('korean','narrow','reverse','second','late','blank')
ROWS = [dict.fromkeys(FIELDS, False) for i in range(20)]


def revisions():
    raw = SOURCE.read_bytes()
    a = b'(a.source.line??a.source.page??a.source.paragraph??0)'
    b = a.replace(b'a.source.',b'b.source.')
    assert sha256(raw).hexdigest()==EXPECTED and raw.count(a+b'-'+b)==1
    return raw,raw.replace(a+b'-'+b,b+b'-'+a)


def request(i,x):
    yes,no = ('배송','기타') if x['korean'] else ('delivery','other')
    def cite(prefix,n,match):
        return dict(document_id=prefix+str(i),line=n,quote=yes if match else no,source_unit='line')
    chunks = [cite('c',3,False),cite('b',4,x['second']),cite('a',2,x['late']),cite('a',1,True)]
    return dict(chunks=chunks[::-1] if x['reverse'] else chunks,
                question='?' if x['blank'] else yes,limit=1 if x['narrow'] else 3)


@contextmanager
def connect(path=SOURCE):
    data = path.read_bytes()
    if data not in revisions():
        raise ValueError('only the two reviewed source fingerprints are allowed')
    with Popen(['node',str(WORKER),str(path.resolve()),sha256(data).hexdigest()],
               stdin=PIPE,stdout=PIPE,encoding='utf-8') as child:
        def send(message):
            child.stdin.write(json.dumps(message)+'\n')
            child.stdin.flush()
            return json.loads(child.stdout.readline())
        try:
            yield lambda i,x:send(request(i,x)),lambda:send(None)
        finally:
            child.stdin.close()
            if child.wait(timeout=15):
                raise RuntimeError('worker failed')
            assert path.read_bytes()==data
