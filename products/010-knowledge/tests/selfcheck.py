"""Run scripted HTTP mutations. Browser-only steps are reported by tests.browser."""
import argparse
import copy
import csv
from datetime import datetime,timedelta
import io
import json
import os
from pathlib import Path
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import traceback

from src.accept import HTTP, bundle, read_csv, test_roster
from src.contract import HEADERS, KST, canonical, now, pack, sha, unpack
from src.accounts import IDLE, MAX_FAILURES

FIX=Path(__file__).resolve().parent/"public"
ROWS={k:read_csv(FIX/k) for k in HEADERS}
QUERIES={v["case_id"]:v for v in read_csv(FIX/"queries.csv")}
ORIGINAL=bundle(FIX)
NAMES=("clauses.csv","links.csv","terms.csv")
TAG='=<규정 표시 "원문">, <a href="https://example.invalid/">일반 텍스트</a>\r\n두 번째 줄과 \'<표식>\''


def encode(tables, reverse_columns=False, bom=False):
    out={}
    for file,data in tables.items():
        stream=io.StringIO(newline="")
        cols=HEADERS[file]
        writer=csv.DictWriter(stream,fieldnames=cols[::-1] if reverse_columns else cols)
        writer.writeheader()
        writer.writerows(data)
        out[file]=pack(stream.getvalue().encode("utf-8-sig" if bom else "utf-8"))
    return out


def mutate(fn):
    tables=copy.deepcopy(ROWS)
    fn(*(tables[name] for name in NAMES))
    return encode(tables)


def by(table, ident):
    return next(r for r in table if r.get("id")==ident)


def change(ident, **details):
    return mutate(lambda c,l,t:by(c,ident).update(details))


def reorder():
    return mutate(lambda c,l,t:[group.reverse() for group in (c,l,t)])


def access(d, user="fin", action="remove", **rest):
    d.as_role("operator")
    epoch=d.call("admin")["epoch"]
    return d.call("access",target=user,action=action,epoch=epoch,reason="합성 검증",**rest)


def lookup(d,key="Q01",status="FOUND"):
    result=d.search(QUERIES[key])
    assert result["status"]==status,(key,result["status"])
    return result


def quick_save(d,key="Q01",recipient="",status="FOUND"):
    payload=d.record_request(lookup(d,key,status),recipient)
    return d.call("save",**payload)["record"]


def latest(d):
    with d.service.vault.session() as tx:
        return [tx.s[k] for k in ("active","records","editions")]


def media_copy(d, kind="backup"):
    return d.media(kind)[0]["file"]


def backup_info(d, body):
    return {"file":body, "org":d.org, "key":d.key}


def do_restore(d, fields):
    preview=d.call("restore",**fields)
    post={**fields,"hash":preview["hash"],"confirm":True,"apply":True,
          "revision":(preview.get("current") or {}).get("revision")}
    assert d.call("restore",**post)["status"]=="LOCKED"
    d.uid=d.token=""
    return preview


def restore_fields(d, body, active):
    operator=next(v for v in d.roster["users"] if v["role"]=="operator")
    return dict(file=body,access_id=active,key=d.key,id=operator["id"],password=operator["password"],confirm=True)


def shoot(d, operation, args, stage, uid):
    data=dict(folder=str(d.folder),roster=d.roster,actor=uid,stage=stage,operation=operation,payload=args)
    start=time.perf_counter()
    r=subprocess.run([sys.executable,"-B","-m","tests.fault"],input=canonical(data),
                     stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=80)
    assert r.returncode==83,(r.returncode,r.stderr.decode("utf-8","replace")[-300:])
    d.restart()
    with d.service.vault.session() as tx:
        assert tx.db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
        assert tx.db.execute("SELECT count(*) FROM objects WHERE kind='probe'").fetchone()[0]==0
    return start


def approval_pending(d, files):
    args, _=d.prepare(files)
    item=d.call("submit",**args)
    d.media("backup")
    return d.approval(item["id"])


def crash_publication(d, point):
    saved=quick_save(d)
    args=approval_pending(d,change("R2",owner="다른 부서"))
    original=latest(d)
    since=shoot(d,"review",args,point,"chief")
    assert latest(d)==original
    assert lookup(d,"Q12","EDITED")["after"][0]["owner"]==by(ROWS[NAMES[0]],"R2")["owner"]
    assert d.call("reopen",id=saved["id"])["record"]==saved
    ms=round(1000*(time.perf_counter()-since))
    assert ms<300000
    d.as_role("approver")
    assert d.call("review",**args)["status"]=="APPROVED"
    assert d.call("review",**args)["status"]=="IDEMPOTENT"
    assert latest(d)[2]==original[2]+1
    assert lookup(d,"Q12","EDITED")["after"][0]["owner"]=="다른 부서"
    return {"restart_including_fault_ms":ms, "exit":83}


def no_exposure(obj):
    s=json.dumps(obj,ensure_ascii=False)
    assert not any(secret in s for secret in ["청람열쇠","결재 한도","전결","은하표식","5000000"])


def no_changes(d, body, source, record=None):
    initial=latest(d)
    d.as_role("editor")
    request={"base":d.call("queue")["base"],"files":body,"verified":True}
    for op in ("preview","submit"):
        result=d.reject(op,request,"REJECT")
        assert result["file"]==source and (not record or result["record"]==record),result
    assert latest(d)==initial
    assert lookup(d)["before_ids"]==["T1"]
    return {"file":result["file"],"record":result["record"]}


def signatures(d):
    out={}
    for case,row in QUERIES.items():
        res=d.search(row)
        out[case]=(res["status"],res["before_ids"],res["after_ids"],res["certainty"])
    return out


def mutate_case(n,d,empty):
    c,l,t=NAMES
    if n==1:
        d=empty()
        for when in ("initial","preview","pending"):
            if when=="preview":
                args,_=d.prepare(ORIGINAL)
            elif when=="pending":
                d.as_role("editor").call("submit",**args)
            lookup(d,"Q01","NONE")
            assert not d.call("suggest",**QUERIES["Q01"])["terms"]
            assert d.call("original",id="T1")["status"]=="NONE"
    elif n==2:
        original=latest(d)
        for _ in range(2):
            result,_=d.publish(ORIGINAL)
            assert result["status"]=="IDEMPOTENT" and latest(d)==original
    elif n==3:
        saved=quick_save(d)
        first=signatures(d)
        _, p=d.publish(reorder())
        assert p["counts"]["changed"]==0
        assert first==signatures(d)
        assert lookup(d)["before"][0]["record"]!=saved["result"]["before"][0]["record"]
        assert d.call("reopen",id=saved["id"])["record"]==saved
        return {"queries":len(first),"business_changes":0}
    elif n==4:
        return no_changes(d,mutate(lambda a,b,v:a.append({**by(a,"T2"),"text":"다른 본문"})),c,31)
    elif n==5:
        return no_changes(d,change("R2",start="2026-02-29"),c,8)
    elif n==6:
        return no_changes(d,change("T1",end=by(ROWS[c],"T1")["start"]),c,2)
    elif n==7:
        return no_changes(d,mutate(lambda a,b,v:b[1].update(new_id="Z-404")),l,3)
    elif n==8:
        return no_changes(d,mutate(lambda a,b,v:b.append(dict(b[0],old_id="T3",new_id="T1"))),l,12)
    elif n==9:
        return no_changes(d,change("F2",acl="UNDEFINED"),c)
    elif n==10:
        return no_changes(d,mutate(lambda a,b,v:a.remove(by(a,"F2"))),l)
    elif n==11:
        record=quick_save(d)
        files=mutate(lambda a,b,v:(a.remove(by(a,"T1")),b.pop(0)))
        data,_=d.prepare(files)
        d.reject("submit",data|{"reason":""},"BLOCK_PUBLISH")
        request=d.call("submit",**data)
        d.media("backup")
        approval=d.approval(request["id"])
        d.reject("review",approval|{"risk":False},"BLOCK_PUBLISH")
        d.reject("review",approval|{"memo":""},"BLOCK_PUBLISH")
        assert lookup(d)["before_ids"]==["T1"]
        assert record==d.call("reopen",id=record["id"])["record"]
    elif n==12:
        args,_=d.prepare(reorder())
        proposal=d.call("submit",**args)
        detail=d.call("detail",id=proposal["id"])["request"]
        req=dict(id=proposal["id"],verified=True,risk=True,action="approve",digest=detail["digest"])
        before=latest(d)
        d.reject("review",req,"DENY")
        # Isolated test-only role reassignment cannot bypass author ID binding.
        with d.service.vault.session() as tx:
            tx.s["users"]["writer"]["role"]="approver"
        d.reject("review",req,"DENY")
        assert latest(d)==before
    elif n==13:
        record=quick_save(d,"Q22",status="MOVED_EDITED")
        old=d.token
        access(d,group="FIN")
        assert d.post("reopen",{"id":record["id"]},old)[0]==401
        d.as_user("fin")
        for op in ("reopen","citation"):
            e=d.reject(op,{"id":record["id"],"consent":True},"DENY")
            no_exposure(e)
        assert d.call("records")=={"items":[]}
        no_exposure(lookup(d,"Q22","NONE"))
    elif n==14:
        assert lookup(d,"Q20","NONE")==lookup(d,"Q38","NONE")
        blank=d.post("original",{"id":"not-registered"})
        for ident in ("F1","F2","S1","TD"):
            assert d.post("original",{"id":ident})==blank
        for key in ("Q20","Q38"):
            a=d.call("suggest",**QUERIES[key]);assert a=={"terms":[]}
        no_exposure(blank)
    elif n==15:
        lookup(d,"Q21")
        prior=d.token
        d.call("logout")
        d.as_user("staff")
        no_exposure(lookup(d,"Q20","NONE"))
        assert d.post("original",{"id":"F1"},prior)[0]==401
        return {"http":"logout/new-user/pass","browser":"see browser report"}
    elif n==16:
        for _ in range(4):
            assert set(lookup(d,"Q14","CONFLICT")["before_ids"])=={"H1","H2"}
            assert lookup(d,"Q13")["before_ids"]==["H1"]
    elif n==17:
        a,_=d.prepare(reorder());req=d.call("submit",**a)
        stale=d.approval(req["id"])
        d.publish(change("B2",owner="교통 담당"))
        snapshot=latest(d)
        d.reject("review",stale,"STALE")
        assert latest(d)==snapshot
    elif n==18:
        return crash_publication(d,"index_write")
    elif n==19:
        args=d.record_request(lookup(d))
        state=latest(d)
        def block(name,tx):
            if name=="record_write":
                tx.db.execute("PRAGMA query_only=ON")
        d.service._checkpoint=block
        d.reject("save",args,"STORAGE")
        assert latest(d)==state
        d.restart();d.as_user("staff")
        new=d.call("save",**args)
        assert new["status"]=="SAVED" and d.call("save",**args)["status"]=="IDEMPOTENT"
        assert d.call("records")["items"][0]["id"]==new["record"]["id"]
        assert latest(d)[1]==state[1]+1
        return {"injection":"SQLite PRAGMA query_only after record insert"}
    elif n==20:
        body=media_copy(d)
        blank=empty(setup=False)
        for target in (blank,d):
            before=target.call("state")
            source=target.service.vault.path
            digest=sha(source.read_bytes())
            target.reject("restore",backup_info(d,pack(unpack(body)[:-16]))|{"apply":True,"confirm":True},"BACKUP")
            assert digest==sha(source.read_bytes()) and target.call("state")==before
        lookup(d)
    elif n==21:
        old=media_copy(d)
        roster=media_copy(d,"roster")
        before=d.call("admin")
        access(d,group="FIN")
        latest_list=media_copy(d,"roster")
        latest_id=d.call("admin")["roster_id"]
        token=d.token
        preview=do_restore(d,backup_info(d,old))
        d.reject("login",{"id":"fin","password":d.user("fin")["password"]},"LOCKED")
        d.reject("unlock",restore_fields(d,roster,before["roster_id"]),"LOCKED")
        assert d.call("state")["state"]=="LOCKED"
        result=d.call("unlock",**restore_fields(d,latest_list,latest_id))
        assert result["stats"]["events"]==preview["stats"]["events"]+2
        assert d.post("admin",{},token)[0]==401
        assert d.as_user("fin").call("original",id="F1")["status"]=="NONE"
        lookup(d,"Q21","NONE")
    elif n==22:
        record=quick_save(d,"Q22",status="MOVED_EDITED")
        access(d,action="deny",scope="clause",values={"id":"F1"})
        no_exposure(lookup(d,"Q22","NONE"))
        assert lookup(d,"Q21")["before_ids"]==["F2"]
        d.reject("reopen",{"id":record["id"]},"DENY")
    elif n==23:
        altered=empty()
        def strip(a,b,v):
            a[:]=[r for r in a if r["acl"]!="FIN"]
            b[:]=[r for r in b if r["old_id"]!="F1"]
            v[:]=[r for r in v if r["topic"]!="AUTH"]
        altered.publish(mutate(strip))
        for key in ("Q20","Q23"):
            assert lookup(d,key,"NONE")==lookup(altered,key,"NONE")
            assert d.call("suggest",**QUERIES[key])==altered.call("suggest",**QUERIES[key])
    elif n==24:
        d=empty()
        d.publish(change("R2",text=by(ROWS[c],"R2")["text"].replace("허용한다","허용하지 않는다"),review="MANUAL"))
        hit=lookup(d,"Q12","REVIEW")
        assert "하지 않는다" in hit["after"][0]["text"] and hit["certainty"]=="NO"
        d.reject("citation",{"conditions":hit["conditions"],"proof":hit["proof"],"consent":True},"BLOCK_ISSUE")
    elif n==25:
        d=empty()
        d.publish(change("B2",text=by(ROWS[c],"B2")["text"].replace("지급한다","지급하지 않는다"),value="DENIED"))
        hit=lookup(d,"Q08","MOVED_EDITED")
        assert "하지 않는다" in hit["after"][0]["text"] and hit["parts"][0]["diff"]["text"]
        assert any(t for t,changed in hit["parts"][0]["diff"]["text"][1] if changed)
    elif n==26:
        return no_changes(d,change("T2",locator=""),c,3)
    elif n==27:
        saved=quick_save(d,"Q12",status="EDITED")
        def fix(a,b,v):
            r=by(a,"R2")
            r.update(id="RC",text=r["text"].replace("2회","4회"),value="4")
            next(e for e in b if e["new_id"]=="R2")["new_id"]="RC"
        d.publish(mutate(fix))
        d.restart()
        latest_result=lookup(d,"Q12","EDITED")
        assert "4회" in latest_result["after"][0]["text"]
        assert saved==d.call("reopen",id=saved["id"])["record"]
        assert "2회" in saved["result"]["after"][0]["text"]
    elif n==28:
        d=empty()
        d.publish(change("T2",text=TAG))
        result=quick_save(d,"Q02")
        assert d.call("reopen",id=result["id"])["record"]["result"]["before"][0]["text"]==TAG
        return {"http":"literal text and CRLF preserved","browser":"see browser report"}
    elif n==29:
        d.as_role("operator")
        for op,p in (("original",{"id":"T1"}),("search",QUERIES["Q01"]),("suggest",QUERIES["Q01"]),
                     ("citation",{"consent":True}),("records",{}),("save",{}),("queue",{}),("review",{})):
            d.reject(op,p,"DENY")
        no_exposure(d.call("admin"))
    elif n==30:
        saved=quick_save(d)
        with d.service.vault.session() as tx:
            raw=tx.get("source",saved["sid"])
            raw[c]=pack(unpack(raw[c])+b" ")
            tx.put("source",saved["sid"],raw,True)
        d.restart();d.as_user("staff")
        for op in ("reopen","citation","records","search"):
            d.reject(op,{"id":saved["id"],"consent":True},"INTEGRITY")
    else:
        raise AssertionError(n)
    return {}


class Workspace:
    def __init__(self, folder):
        self.folder=Path(folder)
        (self.folder/"disposable").touch()
        self.roster=test_roster(FIX)
        self.seed=HTTP(self.folder/"seed",self.roster).setup()
        self.base=self.copy("seed")
        self.base.publish(ORIGINAL)

    def copy(self, origin=None, setup=True):
        target=self.folder/secrets.token_hex(6)
        if setup:
            shutil.copytree(self.folder/origin if origin else self.base.folder,target)
        desk=HTTP(target,self.roster)
        if setup:
            desk.key,desk.org=self.seed.key,self.seed.org
        return desk

    def empty(self, setup=True):
        return self.copy("seed",setup)


def main():
    if not __debug__:
        raise SystemExit("assertions required")
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--cases",default="")
    args=parser.parse_args()
    results=[]
    selected=[int(v) for v in args.cases.split(",")] if args.cases else list(range(1,31))
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        w=Workspace(tmp)
        for n in selected:
            case=f"M{n:02}"
            start=time.perf_counter()
            try:
                rest=mutate_case(n,w.copy(),w.empty)
                item={"case":case,"status":"PASS_HTTP",**rest}
            except Exception as exc:
                traceback.print_exc()
                item={"case":case,"status":"FAIL","type":type(exc).__name__}
            item["elapsed_ms"]=round((time.perf_counter()-start)*1000)
            results.append(item)
            print(case,item["status"],item["elapsed_ms"],flush=True)
            args.out.write_text(json.dumps(results,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    if any(i["status"]=="FAIL" for i in results):
        raise SystemExit(1)


if __name__=="__main__":
    main()
