"""Prepare two matched synthetic buyer trials before reading any product responses."""
import argparse
import csv
import json
from pathlib import Path
from shutil import copyfile
import tempfile


def table(path, rows):
    with path.open("x",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)


def prepare(root,tag):
    folder=root/tag
    folder.mkdir(parents=True)
    copyfile(Path(__file__).parent/"public/actors.csv",folder/"actors.csv")
    topics=("부품 발주|설비 보수|샘플 구매|물류 위탁|체험 행사|자재 인수|부품 반품|정비 계약|대체 납품|교환 신청"
            if tag=="A" else "사내 강좌|교재 구입|공간 대여|교육 신청|강의 검수|행사 취소|수강 변경|시험 지원|학습 지원|외부 강연").split("|")
    doc=("조달" if tag=="A" else "교육")+" 운영 규정"
    a,b=("2025-03-31","2025-04-01") if tag=="A" else ("2025-06-30","2025-07-01")
    known="2025-10-31"
    rules=[]; edges=[]; terms=[]; tickets=[]; expected=[]
    for i,topic in enumerate(topics):
        key=f"{tag}{i:03}"
        terms.append(dict(term=topic,topic=key))
        for rev in range(2):
            if i in (5,6) and rev:
                continue
            days=3+i+(4 if tag=="A" else 6)+2*rev
            rid=key+str(rev)
            conflict=i==7
            rules.append(dict(id=rid,doc="지역 세칙" if conflict and rev else doc,version="개정" if rev else "초판",
              lineage=key,number="제"+str(20+i+rev*10)+"조",title=topic,
              text=f"{topic} 결과를 {days}일 안에 제출한다.",owner="운영팀",locator=f"{i+1}쪽 제1항",
              published=b if rev else "2024-12-01",start=b if rev else "2025-01-01",
              end="" if rev or conflict else b,state="APPROVED",acl="FIN" if i>=8 else "ALL",
              topic=key,event="CLAIM",scope="BUSAN" if conflict and rev else "ALL",fact="period",value=str(days),unit="DAY",review="OK"))
        if not conflict:
            edges.append(dict(old_id=key+"0",new_id="" if i in (5,6) else key+"1",
                              kind="DROP" if i in (5,6) else "SAME",effective=b,review="CONFIRMED"))
    def item(i,kind,status,old="",new="",actor="staff"):
        ref=tag+str(len(tickets)+1).zfill(2)
        tickets.append(dict(case_id=ref,actor=actor,mode="COMPARE" if kind==2 else "LOOKUP",
            query=topics[i],event="CLAIM",scope="BUSAN",d1=b if kind==0 else a,d2=b if kind==2 else "",known=known))
        expected.append([ref,status,[f"{tag}{i:03}{j}" for j in old],[f"{tag}{i:03}{j}" for j in new]])
    for kind in (0,1):
        for i in range(4):
            item(i,kind,"FOUND","1" if kind==0 else "0")
    for i in (1,4):
        item(i,2,"MOVED_EDITED","0","1")
    for i in (5,6):
        item(i,2,"DELETED","0")
    item(7,0,"CONFLICT","01")
    item(7,2,"CONFLICT","0","01")
    for i in (5,6):
        item(i,0,"NONE")
    for i in (8,9):
        item(i,0,"NONE")
        item(i,0,"FOUND","1",actor="fin")
    for name,rows in zip(("clauses","links","terms","queries"),(rules,edges,terms,tickets)):
        table(folder/(name+".csv"),rows)
    (folder/"oracle.json").write_text(json.dumps(expected,indent=1),encoding="utf-8")
    for role in ("staff","fin"):
        allowed=[r for r in rules if r["acl"]=="ALL" or role=="fin"]
        table(folder/(role+"-register.csv"),allowed)
        (folder/(role+"-Word.txt")).write_text("\n\n".join(" · ".join(r[k] for k in ("id","doc","version","number","locator","text")) for r in allowed),encoding="utf-8-sig")
        ids={r["id"] for r in allowed}
        table(folder/(role+"-links.csv"),[r for r in edges if r["old_id"] in ids])
    table(folder/"timing.csv",[dict(case_id=t["case_id"],method=m,search_s="",review_s="",false_hit_s="",redo_s="",approval_s="",handoff_s="",first_error="",false_issue="",over_hold="",missing_source="",leak="",reopened="") for t in tickets for m in ["Word","RuleLens"]])


def verify(root):
    from src.accept import run
    for tag in "AB":
        folder=root/tag
        frozen=json.loads((folder/"oracle.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"result"
            run(folder,out)
            data=json.loads((out/"results.json").read_text(encoding="utf-8"))
            assert len(data)==len(frozen)==20
            for r,(ref,status,old,new) in zip(data,frozen):
                assert r["case_id"]==ref and r["status"]==status,ref
                assert sorted(r["before_ids"])==old and sorted(r["after_ids"])==new,ref
                assert (r["certainty"]=="YES")==(status in ("FOUND","DELETED","MOVED_EDITED"))
        print(tag,"PASS 20")


def benefit(n,minutes,maintenance,years):
    return 12*years*3*(n*minutes/60-maintenance)-178-24*(years-1)


if __name__=="__main__":
    if not __debug__: raise RuntimeError("assertions required")
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--verify",action="store_true")
    opts=p.parse_args()
    if opts.verify:
        verify(opts.out)
        assert [benefit(n,3,1,y) for n in (120,60) for y in (1,3)]==[2,314,-106,-10]
        assert benefit(120,3,2,1)==-34
        print("P3 PASS")
    else:
        for tag in "AB":
            prepare(opts.out,tag)
