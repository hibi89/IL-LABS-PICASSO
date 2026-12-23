"""Developer counterexamples. No expected.csv inputs or scoring-table dependencies."""
import argparse
import concurrent.futures
import copy
import json
import os
from pathlib import Path
import secrets
import shutil
import sqlite3
import tempfile
import time
import traceback
from datetime import datetime, timedelta

from src.accept import HTTP
from src.accounts import IDLE, MAX_FAILURES
from src.contract import sha, unpack, pack, KST
from .selfcheck import (NAMES, ROWS, ORIGINAL, QUERIES, Workspace, by, mutate, encode,
                        change, reorder, quick_save, latest, lookup, shoot, access,
                        restore_fields, backup_info, do_restore, crash_publication,
                        no_changes, approval_pending, media_copy, no_exposure)

C,L,T=NAMES


def tests(w):
    """Each yield records a completed assertion, not a screen count."""
    d=w.copy()
    original=lookup(d)
    altered=encode(ROWS, reverse_columns=True, bom=True)
    result,meta=d.publish(altered)
    assert meta["counts"]["changed"]==0 and lookup(d)["before"]==original["before"]
    yield "reordered columns + BOM + business equality"

    d=w.copy()
    for tag,malformed in [
        ("invalid bytes",b"\xff\xfe"),
        ("missing column",unpack(ORIGINAL[C]).replace(b"lineage,",b"",1)),
        ("duplicate column",unpack(ORIGINAL[C]).replace(b"doc,",b"id,",1)),
        ("bad quotes",unpack(ORIGINAL[C])+b'\n"bad'),
        ("missing cells",unpack(ORIGINAL[C])+b'\nX,Y,Z'),
    ]:
        no_changes(d,ORIGINAL|{C:pack(malformed)},C)
        yield tag
    bads=[
        ("duplicate address",C,lambda c,l,t:c.append(dict(by(c,"T1"),id="COPY"))),
        ("draft typo",C,lambda c,l,t:by(c,"TD").update(state="TYPO")),
        ("same ID changed body",C,lambda c,l,t:by(c,"T1").update(text="수정")),
        ("same count changed fact",C,lambda c,l,t:by(c,"B1").update(value="000123")),
        ("missing value for OK",C,lambda c,l,t:by(c,"F1").update(value="")),
        ("cross-lineage SAME",L,lambda c,l,t:l[0].update(new_id="R2")),
        ("duplicate link",L,lambda c,l,t:l.append(dict(l[1]))),
        ("partial split",L,lambda c,l,t:l.pop(8)),
        ("ADD with previous ID",L,lambda c,l,t:l[2].update(old_id="R1")),
        ("wrong effective boundary",L,lambda c,l,t:l[0].update(effective="2026-12-02")),
        ("ambiguous term",T,lambda c,l,t:t.append({"term":" 국내    출장 ","topic":"BUS"})),
        ("undefined topic",T,lambda c,l,t:t.append({"term":"새 용어","topic":"NONE"})),
    ]
    for title,file,fn in bads:
        no_changes(d,mutate(fn),file)
        yield title
    d=w.copy()
    def unrelated(a,b,v):
        a.append(dict(by(a,"B1"),id="00071",doc="시설",title="리프트",lineage="Z",topic="LIFT",
                      number="제5조 제2항",text="  운전, 내역과 점검을 기록한다.\r\n두 줄 인용을 확인한다.  "))
    d.publish(mutate(unrelated))
    assert lookup(d)["before"]==original["before"]
    assert d.call("original",id="71")["status"]=="NONE"
    assert d.call("original",id="00071")["row"]["text"].startswith("  운전")
    yield "unrelated insertion, leading zero ID, quoted whitespace"
    def ask(key,status,**params):
        got=d.search(QUERIES[key]|params)
        assert got["status"]==status,(key,status,got["status"])
        return got
    for i,(key,expected,params) in enumerate([
        ("Q01","FOUND",{"known":"2026-12-03"}),
        ("Q06","MOVED_EDITED",{"known":"2026-12-03"}),
        ("Q06","INVALID",{"d2":"2026-11-30"}),
        ("Q06","INVALID",{"known":"2026-12-20T15:00"}),
        ("Q01","INVALID",{"d1":"2026-1-02"}),
        ("Q01","INVALID",{"query":"  \t  "}),
        ("Q06","REVIEW",{"known":"2026-11-30"}),
        ("Q01","REVIEW",{"d1":"9999-10-01","known":"9999-10-01"}),
        ("Q01","NONE",{"d1":"2025-12-31"}),
        ("Q01","FOUND",{"query":"국내   출장"}),
        ("Q02","NONE",{"query":"목적 영수증 강의"}),
        ("Q02","REVIEW",{"query":"영수증 7일 목적"}),
        ("Q02","SOURCE",{"mode":"SOURCE","field":"number","doc":"여비","query":"제7조"}),
        ("Q02","NONE",{"mode":"SOURCE","field":"number","doc":"여비","query":"7조"}),
        ("Q02","SOURCE",{"mode":"SOURCE","field":"id","query":"T2"}),
        ("Q02","NONE",{"mode":"SOURCE","field":"id","query":"TD"}),
        ("Q02","NONE",{"mode":"SOURCE","field":"id","query":"T2","doc":"교통"}),
        ("Q02","NONE",{"mode":"SOURCE","query":"7일 3일"}),
        ("Q02","NONE",{"mode":"SOURCE","query":"7일 -목적"}),
    ]):
        verdict=ask(key,expected,**params)
        if verdict["certainty"]=="NO":
            d.reject("citation",{"consent":True,"conditions":verdict.get("conditions"),"proof":verdict.get("proof")},"BLOCK_ISSUE","STALE")
        yield "date and matching boundary "+str(i+1)
    d=w.empty()
    def three(c,l,t):
        r=by(c,"T3")
        r.update(start="2026-12-12",published="2026-12-11",text="후속 원문",number="제9조")
        by(c,"T2").update(end="2026-12-12")
        l[1]["effective"]="2026-12-12"
    d.publish(mutate(three))
    verdict=ask("Q06","MOVED_EDITED",d2="2026-12-13")
    assert len(verdict["links"])==2 and verdict["after_ids"]==["T3"]
    yield "three-revision positive chain"
    record=d.call("save",**d.record_request(verdict))["record"]
    access(d,user="staff",action="deny",scope="version",values={"doc":"여비","version":"B"})
    ask("Q06","REVIEW",d2="2026-12-13")
    d.reject("reopen",{"id":record["id"]},"DENY")
    yield "inaccessible middle revision blocks saved evidence"
    d=w.empty()
    def delayed(c,l,t):
        three(c,l,t)
        by(c,"T2")["published"]="2027-06-15"
    d.publish(mutate(delayed))
    h=ask("Q06","REVIEW",d2="2026-12-13")
    assert not h["links"]
    yield "unannounced intermediate link"
    d=w.empty()
    def equivalent(c,l,t):
        r=by(c,"T2")
        prior=by(c,"T1")
        for k in ("title","text","number","value"):
            r[k]=prior[k]
        by(c,"N1")["number"]="제100조"
    d.publish(mutate(equivalent))
    ask("Q06","UNCHANGED")
    yield "new locator alone is not an edit"
    d=w.empty()
    def different(c,l,t):
        by(c,"H2")["unit"]="POINT"
    d.publish(mutate(different))
    ask("Q14","REVIEW")
    yield "nonconvertible units"
    d=w.copy()
    data,_=d.prepare(ORIGINAL)
    data["notices"]["7"]["published"]="2026-12-20"
    proposal=d.call("submit",**data)
    d.media("backup")
    d.call("review",**d.approval(proposal["id"]))
    ask("Q09","NONE",known="2026-11-30")
    ask("Q09","DELETED")
    yield "deletion announcement boundary"
    d=w.copy()
    d.publish(ORIGINAL,manual=["TRAVEL"])
    ask("Q01","REVIEW")
    ask("Q06","REVIEW")
    yield "organisation-wide review-only topic"
    d=w.copy()
    d.as_user("staff")
    for k in ("Q14","Q19","Q34","Q26","Q28","Q40"):
        hit=d.search(QUERIES[k])
        data=d.record_request(hit)
        d.reject("save",data|{"kind":"CITATION"},"BLOCK_ISSUE")
        rec=d.call("save",**data)["record"]
        d.reject("citation",{"id":rec["id"],"consent":True},"BLOCK_ISSUE")
    yield "unconfirmed cases are notes only"
    rec=quick_save(d,recipient="chief")
    d.as_user("fin")
    missing=d.reject("reopen",{"id":"not-registered"},"DENY")
    assert d.reject("reopen",{"id":rec["id"]},"DENY")==missing
    d.as_user("chief")
    assert d.call("reopen",id=rec["id"])["record"]==rec
    yield "recipient plus current entitlement"
    d=w.copy()
    hit=lookup(d,"Q22","MOVED_EDITED")
    args=d.record_request(hit,"staff")
    d.reject("save",args,"DENY")
    args["recipient"]="fin"
    d.reject("save",args|{"proof":"not-authoritative"},"STALE")
    d.reject("citation",{"proof":hit["proof"],"conditions":hit["conditions"],"consent":False},"BLOCK_ISSUE")
    access(d,action="deny",scope="doc",values={"doc":"위임"})
    d.as_user("fin")
    d.reject("save",args,"STALE")
    assert not d.call("records")["items"]
    assert d.call("original",id="F2")["status"]=="NONE"
    yield "document rejection overrides group and old result"
    d=w.copy()
    old=quick_save(d,"Q21")
    d.publish(change("F2",acl="HR"))
    d.as_user("fin")
    d.reject("reopen",{"id":old["id"]},"DENY")
    assert d.call("records")=={"items":[]}
    yield "latest clause group restricts old snapshot"
    d=w.copy()
    account=d.as_user("ops").call("admin")
    d.reject("access",dict(target="ops",action="grant",group="HR",epoch=account["epoch"],reason="검증"),"DENY")
    ask_id=access(d,user="staff",action="grant",group="FIN")["id"]
    d.reject("authorize",dict(id=ask_id,confirm=True,memo="검증"),"DENY")
    ask("Q20","NONE")
    d.as_user("chief").call("authorize",id=ask_id,confirm=True,memo="두 번째 담당 확인")
    ask("Q20","FOUND")
    access(d,user="staff",action="disable")
    d.reject("login",dict(id="staff",password=d.user("staff")["password"]),"AUTH")
    yield "grant approval and account suspension"
    d=w.copy()
    d.as_user("staff")
    token=d.token
    d.reject("review",{},"DENY")
    d.reject("queue",{},"DENY")
    d.reject("admin",{},"DENY")
    assert d.call("original",id="F1",role="approver",groups=["ALL","FIN"])["status"]=="NONE"
    d.service.clock=lambda:time.monotonic()+IDLE+5
    assert d.post("records",{},token)[0]==401
    yield "session idle expiry and ignored client role"
    d=w.copy()
    for _ in range(MAX_FAILURES):
        d.reject("login",dict(id="staff",password="not-the-correct-password"),"AUTH")
    d.restart()
    d.reject("login",dict(id="staff",password=d.user("staff")["password"]),"AUTH")
    yield "login limit persists on restart"
    d=w.copy()
    code=d.as_user("staff").token
    d.as_user("staff",force=True)
    assert code!=d.token and d.post("search",QUERIES["Q01"],code)[0]==401
    for url,headers in [("http://127.0.0.1:17841",{}),("http://127.0.0.1:17841",{"Origin":"http://untrusted.invalid","X-RuleLens":"1"}),
                        ("http://untrusted.invalid",{"Origin":"http://untrusted.invalid","X-RuleLens":"1"})]:
        r=d.api.post("/api/state",base_url=url,json={},headers=headers)
        assert r.status_code==403 and "Access-Control-Allow-Origin" not in r.headers
    assert d.api.get("/api/search",base_url="http://127.0.0.1:17841").status_code>=400
    yield "session rotation and loopback request boundary"
    d=w.copy()
    r=lookup(d)
    args=d.record_request(r)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        replies=[f.result() for f in [pool.submit(d.call,"save",**args) for _ in (0,1)]]
    assert {v["status"] for v in replies}=={"IDEMPOTENT","SAVED"} and latest(d)[1]==1
    d.reject("save",args|{"memo":"수정"},"STALE")
    yield "concurrent save and changed replay"
    d=w.copy()
    args,_=d.prepare(reorder())
    req=d.call("submit",**args)
    payload=d.approval(req["id"])
    d.reject("review",payload,"BACKUP_REQUIRED")
    d.reject("review",payload|{"action":"reject","memo":""},"FORMAT")
    assert d.call("review",**(payload|{"action":"reject"}))["status"]=="REJECTED"
    req=d.as_user("writer").call("submit",**args)
    assert d.call("review",id=req["id"],action="cancel")["status"]=="CANCELLED"
    assert latest(d)[2]==1
    yield "backup required, rejection, resubmit and cancellation"

    for point in ("source_saved","approving","before_publication"):
        yield point,crash_publication(w.copy(),point)
    d=w.copy()
    saved=quick_save(d)
    args=d.record_request(lookup(d))
    instant=shoot(d,"save",args,"record_write","staff")
    d.as_user("staff")
    assert d.call("reopen",id=saved["id"])["record"]==saved and latest(d)[1]==1
    assert d.call("save",**args)["status"]=="SAVED" and latest(d)[1]==2
    elapsed=round((time.perf_counter()-instant)*1000)
    assert elapsed<300000
    yield "record_write",{"ms":elapsed}
    d=w.copy()
    args=d.record_request(lookup(d))
    con=sqlite3.connect(d.service.vault.path, isolation_level=None)
    try:
        con.execute("BEGIN IMMEDIATE")
        d.reject("save",args,"STORAGE")
    finally:
        con.rollback()
        con.close()
    assert latest(d)[1]==0
    assert d.call("save",**args)["status"]=="SAVED"
    yield "separate SQLite writer lock"
    d=w.copy()
    args=d.record_request(lookup(d))
    def capacity(checkpoint, tx):
        if checkpoint=="record_write":
            used=tx.db.execute("PRAGMA page_count").fetchone()[0]
            tx.db.execute("PRAGMA max_page_count="+str(used))
            tx.db.execute("INSERT INTO objects VALUES ('probe','limit',zeroblob(4194304))")
    d.service._checkpoint=capacity
    d.reject("save",args,"STORAGE")
    d.restart()
    assert latest(d)[1]==0
    d.as_user("staff")
    assert d.call("save",**args)["status"]=="SAVED"
    yield "SQLITE_FULL via database page ceiling, not physical disk exhaustion"

    d=w.copy()
    kept=[quick_save(d,k,"chief",s) for k,s in (("Q06","MOVED_EDITED"),("Q14","CONFLICT"),("Q19","REVIEW"))]
    blank=w.empty(setup=False)
    backup=media_copy(d)
    roster=media_copy(d,"roster")
    latest_id=d.call("admin")["roster_id"]
    start=time.perf_counter()
    summary=do_restore(blank,backup_info(d,backup))
    fields=restore_fields(d,roster,latest_id)
    blank.restart()
    assert blank.call("state")["state"]=="LOCKED"
    blank.reject("unlock",fields|{"access_id":"unknown"},"LOCKED")
    checks=blank.call("unlock",**fields)["stats"]
    assert checks["events"]==summary["stats"]["events"]+2
    blank.restart()
    for rec in kept:
        assert blank.as_user("chief").call("reopen",id=rec["id"])["record"]==rec
    ms=round((time.perf_counter()-start)*1000)
    assert ms<3600000
    yield "fresh path restore, new device key, reopen three record kinds",{"ms":ms,"reopened":3,"events_added":2}
    other=HTTP(w.folder/"another",w.roster).setup()
    other.as_user("ops")
    other.reject("restore",backup_info(d,backup),"BACKUP")
    for receiver in (d,w.empty(setup=False)):
        info=backup_info(d,backup)
        bad=bytearray(unpack(backup));bad[-1]^=1
        for tweak in ({"org":"wrong-org"},{"file":pack(bad)},{"key":secrets.token_hex(32)}):
            state=receiver.call("state")
            receiver.reject("restore",info|tweak,"BACKUP","KEY")
            assert receiver.call("state")==state
    yield "foreign organisation, wrong key, modified file in empty and live contexts"
    for checkpoint in ("restore_replace","restore_checked"):
        d.as_user("ops")
        params=backup_info(d,backup)
        meta=d.call("restore",**params)
        payload=params|dict(hash=meta["hash"],apply=True,confirm=True,revision=meta["current"]["revision"])
        state=latest(d)
        shoot(d,"restore",payload,checkpoint,"ops")
        assert d.call("state")["state"]=="READY" and latest(d)==state
        assert d.as_user("chief").call("reopen",id=kept[0]["id"])["record"]==kept[0]
        yield checkpoint
    d=w.copy()
    media_copy(d)
    with d.service.vault.session() as tx:
        tx.s["backup"]["at"]=(datetime.now(KST)-timedelta(hours=25)).isoformat()
    assert d.call("admin")["due"]
    yield "24-hour backup warning"
    d=w.copy()
    r=quick_save(d)
    for path in d.folder.glob("*"):
        if path.is_file():
            raw=path.read_bytes()
            for fragment in ("국내 출장","청람열쇠",r["memo"],d.user("staff")["password"],d.token):
                assert fragment.encode() not in raw
    yield "plaintext markers absent from stored files"

    d=w.copy()
    _, meta=d.prepare(reorder())
    assert len(meta["prior_notices"])==2
    for key,note in meta["prior_notices"].items():
        assert note["locator"]==f"links.csv #{key}" and note["reason"]
    yield "approved ADD and DROP notices follow logical record reorder"

    d=w.empty()
    d.publish(change("R2",review="MANUAL",text="재택 근무는 주 2회까지 허용하지 않는다."))
    result=lookup(d,"Q12","REVIEW")
    diff=result["parts"][0]["diff"]["text"]
    assert result["certainty"]=="NO" and "허용하지 않는다" in "".join(word for word,_ in diff[1])
    assert "않" in "".join(word for word,edited in diff[1] if edited)
    d.reject("citation",dict(conditions=result["conditions"],proof=result["proof"],consent=True),"BLOCK_ISSUE")
    yield "manual 1:1 comparison shows negation while blocking copy"

    d=w.copy()
    access(d,user="chief",action="disable")
    p=d.call("admin")
    d.reject("access",dict(target="chief",action="enable",epoch=p["epoch"],reason="권한 확인"),"NO_REVIEWER")
    yield "no orphan self-approval after sole approver suspension"

    d=w.copy().as_user("staff")
    for _ in range(MAX_FAILURES):
        d.reject("password",dict(current="wrong",new=secrets.token_urlsafe(15)),"AUTH")
    d.reject("password",dict(current=d.user("staff")["password"],new=secrets.token_urlsafe(15)),"AUTH")
    d.restart()
    d.reject("login",dict(id="staff",password=d.user("staff")["password"]),"AUTH")
    yield "reauthentication lock survives restart"

    d=w.copy()
    b=media_copy(d)
    r=media_copy(d,"roster")
    fields=restore_fields(d,r,d.call("admin")["roster_id"])
    target=w.empty(setup=False)
    do_restore(target,backup_info(d,b))
    for _ in range(MAX_FAILURES):
        target.reject("unlock",fields|{"password":"wrong"},"LOCKED")
    target.restart()
    target.reject("unlock",fields,"LOCKED")
    assert target.call("state")["state"]=="LOCKED"
    yield "recovery password lock survives process replacement"

    from src.contract import Fault
    from src.vault import Vault
    damaged=w.folder/"missing-catalog"
    damaged.mkdir()
    shutil.copy2(d.folder/"device.dat",damaged/"device.dat")
    try:
        Vault(damaged)
    except Fault as err:
        assert err.code=="INTEGRITY" and not (damaged/"rules.db").exists()
    else:
        raise AssertionError("absent database treated as an unused seat")
    yield "no new organisation on partial device loss"


def main():
    if not __debug__:
        raise SystemExit("assertions required")
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    args.out.parent.mkdir(parents=True,exist_ok=True)
    results=[]
    with tempfile.TemporaryDirectory() as folder:
        w=Workspace(folder)
        for test in tests(w):
            title,meta=test if isinstance(test,tuple) else (test,{})
            item={"name":title,"status":"PASS",**meta}
            results.append(item)
            args.out.write_text(json.dumps(results,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
            if len(results)%10==0:
                print(len(results),title,flush=True)
    print("PASS",len(results),flush=True)


if __name__=="__main__":
    main()
