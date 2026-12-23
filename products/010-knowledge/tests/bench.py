"""RL-1 performance protocol. Collect all samples, including timeouts and errors."""
import argparse
import csv
import json
import math
from pathlib import Path
import platform
import random
import sys
import tempfile
import time

from .browser import Desk, live, roster, sync_playwright, digest, PUBLIC
from .selfcheck import encode, NAMES, unpack
from src.contract import now


def material(path, lineages):
    """Mixed dates, owners, lengths, evidence, amounts and terms, generated from a fixed seed."""
    path.mkdir(exist_ok=True,parents=True)
    randomizer=random.Random(749+lineages)
    c,l,t=NAMES
    books={k:[] for k in NAMES}
    pool={"single":[],"many":[],"restricted":[],"absent":[]}
    nouns=["사업장 방문","교육 등록","기기 대여","출입 통제","방문차 등록","월말 보고","비품 신청","대금 정산","부품 반품","명세서 발행"]
    objects=["신청서","검증표","회계 전표","접수 일지","원장 사본","월별 한도","검수 기록","보관 위치","일정 변경","비용 명세"]
    actions=["앞선 결재와 대조한다","담당 부서에 보관한다","반려 사유를 기록한다","실제 날짜를 검산한다","누락 내용을 확인한다","이관 대장에 기록한다","사전 통지를 확인한다"]
    clauses=["갱신 이전", "신청 즉시", "전산 오류가 발생한 경우", "기간이 만료되면", "금액 수정 시", "내부 감사 전", "정산을 마친 뒤"]
    term_ids=set()
    for i in range(lineages):
        team=["운영지원","총무","재무"][i%3]
        multi=i%10 in (1,2,3,4)
        limited=i%10 in (0,9)
        task="조직 공통 증빙" if multi else nouns[i%len(nouns)]
        num=i//10 if multi else i
        keyword=f"{task} {num:04}"
        topic=("GROUP" if multi else "TASK")+str(num)
        field="many" if multi else "restricted" if limited else "single"
        if topic not in term_ids:
            books[t].append(dict(term=keyword,topic=topic));pool[field].append(keyword)
            pool["absent"].append("미등록 묶음 "+str(i))
            term_ids.add(topic)
        lineage=f"L{i:05}"
        starts=["2024-01-01","2025-01-01","2027-02-01" if (i%17==0) else "2026-02-01"]
        retired=i%19==3 and i%17!=0
        for version,start in enumerate(starts):
            val=(num%23+1)*2000+version*500
            label=f"{task} {num:04} 업무 안내"
            limit=randomizer.randint(432,511)
            text=f"{task}의 검토 한도는 {val:,}원이다. {team}에서 담당한다."
            while len(text)<limit:
                text+=" "+randomizer.choice(clauses)+" "+randomizer.choice(objects)+" 관련 "+randomizer.choice(objects)+"을 "+randomizer.choice(actions)+"."
            ending=starts[version+1] if version<2 else "2026-10-01" if retired else ""
            code=f"{lineage}V{version+1}"
            row=dict(id=code,doc=nouns[i%10]+" 운영지침 "+str(i%15),version=str(version+1),
                     lineage=lineage,number="제"+str(10+i+version*lineages)+"조",title=label,
                     text=text,owner=team,locator=f"{team} {version+1}판 / p{i+1}",
                     published=start,start=start,end=ending,state="APPROVED",
                     acl=("FIN" if i%2 else "HR") if limited else "ALL",topic=topic,event="CLAIM",
                     scope="ALL" if i%7 else "HQ",fact="cost",value=str(val),unit="KRW",review="OK")
            books[c].append(row)
            if version:
                books[l].append(dict(old_id=f"{lineage}V{version}",new_id=code,kind="SAME",effective=start,review="CONFIRMED"))
            if version==2 and retired:
                books[l].append(dict(old_id=code,new_id="",kind="DROP",effective=ending,review="CONFIRMED"))
    for name,data in encode(books).items():
        (path/name).write_bytes(unpack(data))
    rows=books[c]
    metrics=dict(rows=len(rows),lineages=lineages,mean_chars=round(sum(len(r["text"]) for r in rows)/len(rows),1),
                 owners=len({r["owner"] for r in rows}),restricted=sum(r["acl"]!="ALL" for r in rows),
                 retired=sum(r["kind"]=="DROP" for r in books[l]),
                 future=sum(r["start"]>"2026-12-23" for r in rows),sha256={k:digest(path/k) for k in NAMES})
    return metrics,pool


def stamp_ms(fn):
    begin=time.perf_counter()
    fn()
    return round(1000*(time.perf_counter()-begin),2)


def load(d, source):
    p=d.p
    d.login("writer")
    p.locator(".nav-item[data-id=manage]").click()
    p.locator("#upload input").set_input_files([source/n for n in NAMES])
    def validation():
        d.submit("upload")
        p.locator("#send").wait_for(timeout=60000)
    validate_ms=stamp_ms(validation)
    p.locator("input[name^=why]").evaluate_all("""els=>els.forEach(el=>el.value='합성 종료 공지')""")
    p.locator("[name=verified]").check()
    def send():
        d.submit("send")
        p.locator("[data-act=open-request]").first.wait_for(timeout=60000)
    submit_ms=stamp_ms(send)
    d.login("ops")
    media_ms=stamp_ms(lambda:d.media("backup",source))
    d.login("chief")
    p.locator(".nav-item[data-id=approve]").click()
    def preview():
        d.hit("open-request")
        p.locator("#review input[name=verified]").wait_for(timeout=60000)
    preview_ms=stamp_ms(preview)
    p.locator("#review input[name=verified]").check()
    def publish():
        d.submit("review")
        p.get_by_text("게시 완료",exact=True).wait_for(timeout=60000)
    activation_ms=stamp_ms(publish)
    fields=dict(validation=validate_ms,submission=submit_ms,prepublication_backup=media_ms,
                approval_preview=preview_ms,activation=activation_ms)
    fields["total_ms"]=round(sum(fields.values()),2)
    return fields


MEASURE=r"""
async p => {
 const wait=ms=>new Promise(r=>setTimeout(r,ms));
 const afterPaint=()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
 const set=(el,value)=>{el.value=value;el.dispatchEvent(new Event('input',{bubbles:true}))};
 let error=false;
 const reopen=p.kind==='reopen';
 const submit=(selector)=>document.querySelector(selector).requestSubmit();
 const until=async(fn,start)=>{
   while(!fn()){
     if(document.querySelector('#error .note,#login')||performance.now()-start>15000)return false;
     await wait(5)
   }
   await afterPaint();
   return true
 };
 let samples=[];
 for(let [category,query] of p.batch){
   if(!reopen){
     const f=document.getElementById('query');
     if(!f){samples.push({category,ms:15000,error:'query missing'});continue}
     set(f.elements.event,'CLAIM');set(f.elements.scope,'HQ');
     set(f.elements.d1,p.kind==='compare'?'2024-12-31':'2025-08-01');
     if(p.kind==='compare')set(f.elements.d2,'2025-01-01');
     set(f.elements.known,'2026-12-10');set(f.elements.query,query)
   }
   const start=performance.now();
   if(reopen)document.querySelector('[data-act="open-record"][data-id="'+query+'"]').click();
   else submit('#query');
   const done=await until(()=>document.querySelector(reopen?'.record-meta #reference':'.decision-label'),start);
   const ms=performance.now()-start;
   let ok=done;
   if(done){
     const n=document.querySelectorAll('.results tbody tr').length;
     const expected=(category==='single'?1:category==='many'?4:0);
     ok=reopen?(document.querySelector('#reference').textContent===query && !!document.querySelector('blockquote')):
       (p.kind==='compare'?(document.querySelectorAll('.edition blockquote').length===2 && !!document.querySelector('ins')):
       (n===expected && (n?!!document.querySelector('#detail blockquote'):document.querySelector('.decision-label').textContent.includes("근거 부족"))));
   }
   samples.push({category,ms:Math.round(ms*10)/10,error:ok?'':'timeout or wrong final view'});
   if(reopen){
     document.querySelector('[data-act=records]')?.click();
     await until(()=>document.querySelector('[data-act=open-record]'),performance.now())
   }
 }
 return samples;
}
"""


def summarize(samples):
    values=sorted(float("inf") if x["error"] else x["ms"] for x in samples)
    def quantile(v):
        result=values[math.ceil(len(values)*v)-1]
        return result if result!=float("inf") else "FAIL"
    return dict(count=len(values),errors=sum(bool(v["error"]) for v in samples),p50=quantile(.50),
                p95=quantile(.95),max=quantile(1))


def bench(d, pool):
    p=d.p
    d.login("staff")
    def measure(kind,batch):
        return p.evaluate(MEASURE,dict(kind=kind,batch=batch))
    result={}
    result["first"]=measure("query",[("single",pool["single"][0])])
    result["warmup"]=measure("query",[("single",pool["single"][i]) for i in range(1,6)])
    result["query"]=measure("query",[(k,pool[k][i%len(pool[k])]) for i in range(25)
                                     for k in ("single","many","absent","restricted")])
    p.locator(".tabs [data-id=COMPARE]").click()
    result["compare"]=measure("compare",[("single",pool["single"][i%len(pool["single"])]) for i in range(50)])
    refs=[]
    for idx in range(5):
        data={"query":pool["single"][idx],"mode":"LOOKUP","event":"CLAIM","scope":"HQ",
              "d1":"2025-08-01","d2":"","known":"2026-12-10"}
        d.query("",data);refs.append(d.save(""))
    p.locator(".nav-item[data-id=records]").click()
    p.locator("[data-act=open-record]").first.wait_for()
    result["reopen"]=measure("reopen",[("reopen",refs[i%5]) for i in range(50)])
    d.assert_public()
    return result


def run(out, python, scale, exe=None):
    begin=now()
    with tempfile.TemporaryDirectory() as temp,sync_playwright() as pw:
        root=Path(temp)
        metrics,pool=material(root/"csv",scale)
        browser=pw.chromium.launch(headless=True)
        users=roster()
        def fresh(url):
            p=browser.new_page(viewport={"width":1366,"height":768},locale="ko-KR",timezone_id="Asia/Seoul")
            return Desk(p,url,out,users)
        out.mkdir(parents=True,exist_ok=True)
        with live(root/"instance",python,exe) as url:
            d=fresh(url)
            try:
                d.provision()
                load_stats=load(d,root/"csv")
                d.assert_public()
            except Exception:
                d.diagnostics();raise
            d.p.close()
        print("row count",metrics["rows"],"load",load_stats,flush=True)
        with live(root/"instance",python,exe) as url:
            d=fresh(url)
            try:
                samples=bench(d,pool)
            except Exception:
                d.diagnostics();raise
            d.p.close()
        result=dict(start=begin,finished=now(),platform=platform.platform(),drive=root.drive,
                    browser=browser.version,steps_ms=load_stats,input=metrics,
                    host="loopback",samples=samples,statistics={k:summarize(v) for k,v in samples.items()})
        browser.close()
        path=out/"measurements.json"
        path.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        print(scale,result["statistics"],flush=True)
        for key,limit in dict(first=5000,query=2000,compare=3000,reopen=3000).items():
            stat=result["statistics"][key]
            assert stat["errors"]==0 and (scale!=100 or stat["p95"]<=limit)
        assert result["statistics"]["warmup"]["errors"]==0
        assert scale!=100 or load_stats["total_ms"]<=60000


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--server-python",default=sys.executable)
    parser.add_argument("--scale",type=int,choices=(100,1000),default=100)
    parser.add_argument("--exe",type=Path)
    args=parser.parse_args()
    run(args.out,args.server_python,args.scale,args.exe)
