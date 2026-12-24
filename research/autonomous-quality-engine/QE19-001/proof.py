"""Fixed trusted historical modules only, never run customer uploads."""
from hashlib import sha256
from pathlib import Path
import json
import runpy
import sys
from quality_engine.repair import verify,validate_suite
from quality_engine.causes import reduce_case

OLD = 'fe15ff525e2d1247590e44491e831d4f4cb9bc97'
NEW = '07ff80735081a7e49708c0c46b4e313024c55724'
root = Path('versions')
path = root/OLD/'backend/app/main.py'
sys.path.insert(0,str((root/OLD).resolve()))


def call(path, records):
    parse = runpy.run_path(str(path))['_read_csv_from_bytes']
    try:
        frame = parse(('a,b\n'+'\n'.join(records)+'\n').encode(),encoding='utf-8')
    except ValueError:
        return 'rejected'
    return [len(frame),int(frame.isna().sum().sum())]


def main():
    cases = [dict(id=i,role=r,input=x,expect=y) for i,r,x,y in [
        ('blank','trigger',['','1,2'],'rejected'),
        ('two','invariant',['1,2'],[1,0]),
        ('extra','regression',['1,2,3'],'rejected'),
        ('short','regression',['1'],[1,1])]]
    result = verify(path,(root/NEW/'backend/app/main.py').read_bytes(),cases,call,budget=16,
                    source_sha=sha256(path.read_bytes()).hexdigest(),suite_id=validate_suite(cases))
    # Empty list is the control with no additional rows beyond a known-good row.
    def reproduces(events):
        value = call(path,events+['1,2'])
        return '' in events and value!='rejected'
    reduced = reduce_case(reproduces,[],['0,1','','2,3'],budget=10,
                          scope=dict(revision=OLD,state='fresh',clock=0,oracle='blank.v1'))
    print(json.dumps(dict(old=OLD,new=NEW,repair=result,minimal=reduced)))
    assert result['status']=='VERIFIED_CANDIDATE' and reduced['case']==['']


if __name__=='__main__':
    main()
