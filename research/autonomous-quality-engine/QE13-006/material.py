"""Read verified archive copies. Only product modules are staged, never customer data."""
from hashlib import sha256
import zipfile

PINS = {
    'team': {
        'package':'a4e37f79b1b1ad16c6a14068fe45a4a65edf6ecd1b403e053113f74de68093a2',
        'independent':'dc39eae16c4e99997b9ae7f52782050fa9e6bf085b2803b3063983642d2c9cce',
        'example':'2d478fedc69925538480178f2beeb35c42d10adccfa78cfa8c48272c828bc971',
        'manual':'c7d19d2356a29dc72bfbca1bae78f6f3e97008fdca28e350288453295bacc580'},
    'report': {
        'package':'a82fddaf72deb4c327ffe42d2f4ab83e0675dfd629cfd80284ac5628c124e7b9',
        'independent':'60e8c7068e41b1dafafdb143268db064601cfec170618e2ded120f53f9429b5a',
        'example':'0856633b03f8ab065f4f2f0be37e860b116b16d50b70724dcd73abdec816548a',
        'manual':'575f7b64eff8b5f5d896da183ab4ccb9654bd98821d581e54a92f8ceb52c3903',
        'guide':'532009ceb52d515a2409e8e23edd9f56dd545cf52ecc830b452d1a3312349f0a',
        'case':'0eacb458566b62d6d9e4dd2593a81a77ec5e51fa703829255d4148bfb2153123'}
}
FILES = {'team':('core.py','app.py','legacy.py','output.py'),
         'report':('engine.py','shared.py','briefing.py')}


def fingerprint(data):
    return sha256(data).hexdigest()


def prepare(k, root, stage):
    outputs, = (root/'02_기록').glob('*ax300-'+k+'_HQ17/outputs')
    package = outputs/'Delivery.zip'
    archived = root/'06_작업/상품/AX300_HQ17'/k
    if fingerprint(package.read_bytes()) != PINS[k]['package']:
        raise ValueError('unverified release')
    docs = {'independent':(archived/'independent.json').read_bytes(),
            'example':(archived/'case.json').read_bytes()}
    with zipfile.ZipFile(package) as source:
        if k == 'report':
            docs.update(guide=source.read('이용자 설명서.html'),
                        manual=source.read('운영.txt'),case=(outputs/'사례.txt').read_bytes())
        else:
            docs.update(manual=source.read('운영안내.txt'))
        if any(fingerprint(v) != PINS[k][key] for key,v in docs.items()):
            raise ValueError('changed evidence')
        stage.mkdir(exist_ok=False)
        for name in FILES[k]:
            with (stage/name).open('xb') as f:
                f.write(source.read(name))
    return docs


def check(k, stage, root):
    original, = (root/'02_기록').glob('*ax300-'+k+'_HQ17/outputs/Delivery.zip')
    if fingerprint(original.read_bytes()) != PINS[k]['package']:
        raise ValueError('archive changed')
    with zipfile.ZipFile(original) as z:
        for name in FILES[k]:
            if z.read(name) != (stage/name).read_bytes():
                raise ValueError('module changed')
    return True
