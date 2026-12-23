"""Self-audit from a separate standard-library client. Synthetic workspace only."""
from pathlib import Path
import sys,time,subprocess,tempfile,secrets,base64,json,hashlib,http.client
exe,example,target=map(Path,sys.argv[1:])
assert hashlib.sha256(exe.read_bytes()).hexdigest()=='d8ce958bc8e2e3e23871ee98f40ae5df0243601e97e691ecdec91453216ee2ad'
roles=[('view','reader',['ALL']),('acct','reader',['ALL','FIN']),('author','editor',['ALL','HR','FIN']),('verify','approver',['ALL','HR','FIN']),('backup','operator',[])]
users=[dict(id=i,role=r,groups=g,password=secrets.token_urlsafe(22)) for i,r,g in roles]
report=[]
def call(op,**obj):
 conn=http.client.HTTPConnection('127.0.0.1',port,timeout=20)
 conn.request('POST','/api/'+op,json.dumps(obj),{'Origin':'http://127.0.0.1:'+str(port),'Content-Type':'application/json','X-RuleLens':'1','Authorization':'Bearer '+token})
 response=conn.getresponse();raw=response.read();conn.close()
 assert 'no-store' in response.headers['Cache-Control']
 result=json.loads(raw)
 assert response.status==200,(op,response.status,result.get('error'),result.get('message'))
 return result
def switch(n):
 global token
 a=users[n];token=call('login',id=a['id'],password=a['password'])['token']
def check(label,test):
 assert test,label
 report.append(label)
def find(text,event,date,second=''):
 return call('search',mode='COMPARE' if second else 'LOOKUP',query=text,event=event,scope='HQ',d1=date,d2=second,known='2026-12-20')
with tempfile.TemporaryDirectory() as tmp:
 home=Path(tmp)/'audit';token=''
 p=subprocess.Popen([str(exe),'--test-home',str(home)],cwd=exe.parent,creationflags=subprocess.CREATE_NO_WINDOW)
 try:
  for _ in range(600):
   if (home/'local.port').exists():break
   time.sleep(.1)
  port=int((home/'local.port').read_text())
  check('blank',call('state')['state']=='NEW')
  key=call('setup',name='합성 사무실',groups=['ALL','FIN','HR'],users=users)['key']
  switch(2)
  files={}
  for f in example.glob('*.csv'):
   text=f.read_text(encoding='utf-8-sig').replace('국내 출장','현장 파견').replace('14일','19일').replace(',14,DAY',',19,DAY').replace('7일 안에','9일 안에').replace(',7,DAY',',9,DAY').replace('청람열쇠','검산용한정자료')
   files[f.name]=base64.b64encode(text.encode()).decode()
  base=call('queue')['base'];preview=call('preview',files=files,base=base)
  notes={str(e['record']):dict(published=e['effective'],locator='원본 행 '+str(e['record']),reason='개정 공지와 조항 확인') for e in preview['edges'] if e['kind'] in ('ADD','DROP')}
  rid=call('submit',base=base,files=files,verified=True,reason='별도 합성 자료 승인 검토',notices=notes)['id']
  switch(4);m=call('create_media',key=key,kind='backup')
  check('backup digest',hashlib.sha256(base64.b64decode(m['file'])).hexdigest()==m['hash'])
  check('backup verify',call('verify_media',key=key,kind='backup',file=m['file'])['verified'])
  switch(3);digest=call('detail',id=rid)['request']['digest']
  check('publish',call('review',id=rid,action='approve',digest=digest,verified=True,risk=True,memo='수정한 원문 별도 대조')['status']=='APPROVED')
  switch(0)
  for date,val,other in [('2026-11-29','19일','9일 안에 영수증과'),('2026-11-30','19일','9일 안에 영수증과'),('2026-12-01','9일 안에 영수증과','19일'),('2026-12-02','9일 안에 영수증과','19일')]:
   r=find('현장 파견','TRIP_END',date)
   check(date,r['certainty']=='YES' and val in str(r) and other not in str(r))
  both=str(find('현장 파견','TRIP_END','2026-11-30','2026-12-01'))
  check('revision',all(x in both for x in ['19일','9일 안에 영수증과','제4조','제7조']))
  for n in [0,1,0]:
   switch(n)
   for until in ['','2026-12-01']:
    r=find('결재 한도','ORDER','2026-11-30',until)
    check('finance '+str(n)+' '+until,('검산용한정자료' in str(r))==bool(n) and (bool(n) or r['certainty']!='YES'))
  target.write_text(json.dumps(dict(passed=report,sha=hashlib.sha256(exe.read_bytes()).hexdigest(),client='stdlib',synthetic=True),indent=2))
  print(report)
 finally:
  p.terminate();p.wait(timeout=20)
