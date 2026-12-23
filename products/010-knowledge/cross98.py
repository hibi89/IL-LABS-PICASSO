import time,sys,secrets,subprocess,json,hashlib,base64,tempfile,http.client,os
from pathlib import Path as P
from contextlib import contextmanager
def digest(obj):
 return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
def save(f,x): f.write_text(json.dumps(x,ensure_ascii=False),encoding='utf8')
def load(f):return json.loads(f.read_text(encoding='utf8'))
@contextmanager
def instance(exe,home):
 global port,token
 token=''
 assert hashlib.sha256(exe.read_bytes()).hexdigest()=='d8ce958bc8e2e3e23871ee98f40ae5df0243601e97e691ecdec91453216ee2ad'
 marker=home/'local.port';old=marker.stat().st_mtime_ns if marker.exists() else None
 p=subprocess.Popen([str(exe),'--test-home',str(home)],cwd=exe.parent,creationflags=subprocess.CREATE_NO_WINDOW)
 try:
  for i in range(600):
   if p.poll()!=None:raise RuntimeError('launch '+str(p.returncode))
   if marker.exists() and marker.stat().st_mtime_ns!=old and marker.read_text().strip().isdigit():break
   time.sleep(.1)
  port=int(marker.read_text())
  yield
 finally:
  if p.poll()==None:p.terminate()
  p.wait(timeout=30)
def api(action,/,refuse=False,**args):
 global token
 c=http.client.HTTPConnection('127.0.0.1',port,timeout=45)
 c.request('POST','/api/'+action,json.dumps(args),{'Origin':'http://127.0.0.1:'+str(port),'Authorization':'Bearer '+token,'X-RuleLens':'1','Content-Type':'application/json'})
 r=c.getresponse();value=json.loads(r.read());c.close()
 if refuse:assert r.status>=400 and value.get('error')=='LOCKED',(action,r.status)
 else:assert r.status==200,(action,r.status,value.get('error'))
 if action=='login':token=value['token']
 return value
def produce(exe,media,keys):
 from tests.selfcheck import quick_save,HTTP,ORIGINAL,FIX,test_roster
 class Client(HTTP):
  def restart(self):self.uid=self.token=''
  def call(self,op,**kwargs):return api(op,**kwargs)
 with tempfile.TemporaryDirectory() as d,instance(exe,P(d)/'source'):
  x=Client(P(d),test_roster(FIX)).setup()
  x.publish(ORIGINAL)
  rows=[quick_save(x,i,'chief',s) for i,s in [('Q06','MOVED_EDITED'),('Q14','CONFLICT'),('Q19','REVIEW')]]
  backup=x.media('backup')[0];roster=x.media('roster')[0]
  save(media/'sample.json',dict(backup=backup['file'],sha=backup['hash'],roster=roster['file'],proof={r['id']:digest(r) for r in rows}))
  save(keys/'synthetic.json',dict(key=x.key,org=x.org,access=x.call('admin')['roster_id'],ops=x.user('ops')['password'],chief=x.user('chief')['password']))
 print('Synthetic package prepared')
def consume(exe,media,keys,dest):
 start=time.monotonic();m=load(media/'sample.json');s=load(keys/'synthetic.json')
 assert hashlib.sha256(base64.b64decode(m['backup'])).hexdigest()==m['sha']
 with tempfile.TemporaryDirectory() as d:
  home=P(d)/'new'
  with instance(exe,home):
   assert api('state')['state']=='NEW'
   fields=dict(file=m['backup'],org=s['org'],key=s['key'])
   preview=api('restore',**fields)
   assert preview['hash']==m['sha']
   assert api('restore',**fields,hash=m['sha'],confirm=True,apply=True)['status']=='LOCKED'
  with instance(exe,home):
   assert api('state')['state']=='LOCKED'
   info=dict(file=m['roster'],key=s['key'],id='ops',password=s['ops'],confirm=True)
   api('unlock',True,access_id='wrong-test-roster',**info)
   assert api('state')['state']=='LOCKED'
   stats=api('unlock',access_id=s['access'],**info)['stats']
   assert stats['events']==preview['stats']['events']+2
  with instance(exe,home):
   api('login',id='chief',password=s['chief'])
   proof={i:digest(api('reopen',id=i)['record']) for i in m['proof']}
   assert proof==m['proof'] and len(proof)==3
   duration=round(time.monotonic()-start,2)
   save(dest,dict(seconds=duration,within_hour=duration<=3600,matched=len(proof),locked_on_restart=True,wrong_roster_refused=True,events_verified=True,backup=m['sha'],os=sys.getwindowsversion().build))
if __name__=='__main__':
 if not __debug__:raise RuntimeError('assertions required')
 mode, *args=sys.argv[1:]
 try:
  {'produce':produce,'consume':consume}[mode](*map(P,args))
 except Exception as e:
  if mode=='consume':
   import traceback
   save(P(args[-1]),dict(error=type(e).__name__,line=traceback.extract_tb(e.__traceback__)[-1].lineno))
  raise
