"""RuleLens R4 local evidence viewer. Run python -m tests.board95 RUN_DIR."""
import ast,hashlib,json,sys,re
from pathlib import Path
from tests.score import grade
root=Path(__file__).resolve().parents[1]
spec=root/'review/parts95.txt'
allow=dict(contract='',decision='contract',vault='contract',accounts='contract decision vault',editions='accounts contract decision vault',evidence='accounts contract decision vault',continuity='accounts contract vault',service='accounts continuity editions evidence contract vault',app='contract service')
def graph():
    actual={}
    for src in (root/'src').glob('*.py'):
        if src.stem in ('accept','__init__'):continue
        deps=set()
        for node in ast.walk(ast.parse(src.read_text(encoding='utf-8-sig'))):
            if isinstance(node,ast.ImportFrom):
                if node.level or (node.module or '').split('.')[0]=='src':
                    name=(node.module or '').removeprefix('src.').split('.')[0]
                    deps.update([name] if name and name!='src' else [a.name for a in node.names])
            if isinstance(node,ast.Import):
                deps.update(a.name.split('.')[1] for a in node.names if a.name.startswith('src.'))
        actual[src.stem]=sorted(deps)
    return actual
def legal(g):
    return set(g)==set(allow) and all(set(v)<=set(allow[k].split()) for k,v in g.items())
def parse():
    items=[]
    for line in spec.read_text(encoding='utf8').splitlines():
        bits=line.split('|')
        if len(bits)==3:
            items.append(dict(title=bits[0],modules=bits[1],rule=bits[2],checks=[]))
        else:
            ids=[]
            for s in bits[1].split():
                m=re.fullmatch(r'([QME])(\d+)-(\d+)',s)
                if m:
                    k,a,b=m.groups()
                    ids.extend(k+str(i).zfill(1 if k=='E' else 2) for i in range(int(a),int(b)+1))
                else:ids.append(s)
            assert ids
            items[-1]['checks'].append(dict(name=bits[0],ids=ids))
    return items
def evaluate(items,values,boundary):
    all_ids=[];scores=[]
    for p in items:
        for check in p['checks']:
            vs=[values.get(i) for i in check['ids']]
            check['state']='실패' if False in vs else '미확인' if None in vs else '통과'
            all_ids+=check['ids']
        p['score']=100*sum(k['state']=='통과' for k in p['checks'])/len(p['checks'])
        scores.append(p['score'])
    assert len(all_ids)==len(set(all_ids)) and set(all_ids)==set(values)
    mean=sum(scores)/len(scores)
    ok=mean>=95 and min(scores)>=90 and boundary and False not in values.values() and all(v is True for k,v in values.items() if k!='DEVICE')
    return mean,ok
def anchors():
    files=[root/'review/extra95.json',spec,*sorted((root/'src').rglob('*.py')),*sorted((root/'src/static').rglob('*')),*sorted((root/'tests/public').glob('*.csv')),*sorted((root/'tests').glob('*.py'))]
    return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in files if p.is_file() and p.name!='board95.py'}

def impact(names):
    g=graph()
    changed={Path(s).stem for s in names}
    if not changed<=set(g):return [p['title'] for p in parse()]+['전체 통합 재검증']
    while True:
        more=changed|{k for k,v in g.items() if set(v)&changed}
        if changed==more:break
        changed=more
    return [p['title'] for p in parse() if changed.intersection(p['modules'].split())]+['연결 · 교대 · 복원 재검증']

def run(folder):
    locked=json.loads((folder/'anchor.json').read_text(encoding='utf8'))
    actual=anchors()
    dirty=[k for k in set(locked)|set(actual) if locked.get(k)!=actual.get(k)]
    if dirty:raise SystemExit('판본 변경. 새 시험 경로에서 재검증: '+str(impact(dirty)))
    names=json.loads((root/'review/extra95.json').read_text(encoding='utf8'))

    if not __debug__:raise RuntimeError('assertions required')
    def load(path):
        return json.loads((folder/path).read_text(encoding='utf-8-sig'))
    rows=grade(root/'tests/public',folder/'public/results.json')
    assert len(rows)==40
    v={r['case']:True for r in rows}
    m=load('mutations.json');assert len(m)==30
    v.update({r['case']:r['status']=='PASS_HTTP' for r in m})
    extra=load('extra.json');assert len(extra)==73 and [x['name'] for x in extra]==names
    v.update({'E'+str(i):r['status']=='PASS' for i,r in enumerate(extra,1)})
    s=load('bench/measurements.json')
    v['LOAD']=s['input']['lineages']==100 and s['input']['rows']==300 and s['steps_ms']['total_ms']<=60000
    for k,name,n,limit in [('READ','query',100,2000),('DIFF','compare',50,3000),('OPEN','reopen',50,3000)]:
        x=s['statistics'][name]
        v[k]=x['count']==n and not x['errors'] and x['p95']<=limit
    ui=load('interaction/ui.json');res=load('delivery/result.json')
    assert res['exe']=='d8ce958bc8e2e3e23871ee98f40ae5df0243601e97e691ecdec91453216ee2ad'
    v.update(UI13=ui['M13']['subsequent']=='NONE',UI15='logout' in ui['M15'] and ui['flow']['page_errors']==0,
        UI28='preserved' in ui['M28'] and ui['literal']['page_errors']==0,LATE='retained' in ui['overtaken'],
        OFFLINE='cleared' in ui['disconnect'] and res['browser_external_requests']==0,
        REOPEN=res['comparisons']['hashes_match'] and res['comparisons']['states']==3,
        RECOVER=res['status']=='PASS' and res['restart_s']<=300,DEVICE=None)
    new=load('parts.json')
    for i,n in enumerate([3,560,128,20,4],1):v[f'X{i}']=new.get(f'X{i}')==n
    g=graph();items=parse()
    before={k:None if k.startswith('X') else x for k,x in v.items()}
    initial=evaluate(parse(),before,legal(g))
    score,ok=evaluate(items,v,legal(g))
    # A high average never overrides a failed or missing core test or illegal import.
    assert not evaluate(parse(),dict(v,M13=False),True)[1]
    assert not evaluate(parse(),dict(v,M12=None),True)[1]
    assert not evaluate(parse(),dict(v,DEVICE=True),False)[1]
    assert not legal(dict(g,decision=['vault']))
    stats=dict(initial=initial[0],mean=score,local=ok,dependencies=g,allowed=legal(g),parts=items,values=v,
               bench=s['statistics'],restore=res['fresh_folder_restore_s'],new=new)
    def dump(name,data):(folder/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    dump('board.json',stats)
    template=(root/'review/board95.html').read_text(encoding='utf8')
    (folder/'index.html').write_text(template.replace('/*RESULT*/',json.dumps(stats,ensure_ascii=False).replace('<',r'\u003c')),encoding='utf8')
    artifacts=[folder/p for p in ['anchor.json','public/manifest.json','public/results.json','mutations.json','extra.json','parts.json','interaction/ui.json','bench/measurements.json','delivery/result.json','board.json','index.html']]
    files=[spec,*sorted((root/'src').glob('*.py')),*sorted((root/'tests').glob('*.py')),*artifacts]
    dump('fingerprints.json',{str(p.relative_to(root) if p.is_relative_to(root) else p.relative_to(folder)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files})
    print(initial,score,ok,legal(g),[i['score'] for i in items])
    if not ok:raise SystemExit(1)
if __name__=='__main__':
    if sys.argv[1]=='--impact':print(' → '.join(impact(sys.argv[2:])))
    elif sys.argv[1]=='--start':
        dst=Path(sys.argv[2]);dst.mkdir(parents=True,exist_ok=False)
        (dst/'anchor.json').write_text(json.dumps(anchors(),indent=2),encoding='utf8')
    else:run(Path(sys.argv[1]).resolve())
