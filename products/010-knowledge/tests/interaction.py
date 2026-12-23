"""Desktop browser tasks. Use a disposable loopback instance, never a running account."""
import argparse
import json
from pathlib import Path
import tempfile
import sys
import time
from urllib.parse import urlparse

from .browser import Desk, PUBLIC, live, roster, rows, sync_playwright, digest
from .selfcheck import TAG, change, unpack


def stable(p):
    p.evaluate("()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))")


def check_frame(p, locator=None):
    stable(p)
    info=p.evaluate("""()=>{
      const visible=el=>el.getBoundingClientRect().width>0 && !el.closest('details:not([open])');
      const targets=[...document.querySelectorAll('#query .btn,.decision .btn,.bar-start,.bar-end,.tabs button')].filter(visible);
      const overlap=targets.some((el,i)=>{
        const a=el.getBoundingClientRect();
        return targets.slice(i+1).some(other=>{
          const b=other.getBoundingClientRect();
          return a.left<b.right-1 && a.right>b.left+1 && a.top<b.bottom-1 && a.bottom>b.top+1
        })
      });
      return {width:innerWidth,height:innerHeight,scroll:document.documentElement.scrollWidth,overlap,
        view:[...document.querySelectorAll('.decision, #query [name=d1], .decision .btn, blockquote')].filter(visible)
          .map(el=>[el.tagName,Math.round(el.getBoundingClientRect().top), Math.round(el.getBoundingClientRect().bottom)])}
    }""")
    assert info["scroll"]<=info["width"]+1 and not info["overlap"],info
    if locator:
        rect=p.locator(locator).first.bounding_box()
        assert rect and rect["y"]>=0 and rect["y"]+rect["height"]<=info["height"],(locator,rect,info)
    return info


def keyboard(d):
    p=d.p
    def focus(selector, steps=55):
        for _ in range(steps):
            if p.evaluate("(s)=>document.activeElement?.matches(s)",selector):
                return
            p.keyboard.press("Tab")
        raise AssertionError("not reachable by Tab: "+selector)
    d.login("staff")
    focus('#query [name=event]')
    p.keyboard.press("ArrowDown")
    assert p.locator("select[name=event]").input_value()=="TRIP_END"
    focus('#query [name=d1]')
    # Korean Chromium date fields use year, month, day.
    p.keyboard.type("2026")
    p.keyboard.press("Tab")
    p.keyboard.type("1130")
    if p.locator("[name=d1]").input_value()!="2026-11-30":
        raise AssertionError("date entry: "+p.locator("[name=d1]").input_value())
    focus('select[name=scope]')
    p.keyboard.press("ArrowDown")
    focus('input[name=query]')
    p.keyboard.insert_text("국내 출장")
    p.keyboard.press("Enter")
    p.locator(".row-link").wait_for()
    p.keyboard.press("ArrowDown")
    assert p.evaluate("document.activeElement.matches('.row-link')")
    p.keyboard.press("Enter")
    focus('[data-act="compare-date"]')
    p.keyboard.press("Enter")
    p.locator("ins").first.wait_for()
    focus('[data-act="save-dialog"]')
    p.keyboard.press("Enter")
    p.locator("#save-form").wait_for()
    focus("#save-form input[type=checkbox]")
    p.keyboard.press("Space")
    focus("#save-form button[type=submit]")
    p.keyboard.press("Enter")
    p.locator("#reference").wait_for()
    ref=p.locator("#reference").inner_text()
    focus('[data-act="open-record"]')
    p.keyboard.press("Enter")
    p.locator(".record-meta").wait_for()
    assert p.locator("#reference").inner_text()==ref
    focus('[data-act="recheck"]')
    p.keyboard.press("Enter")
    p.locator("#modal[open]").wait_for()
    p.keyboard.press("Escape")
    assert not p.locator("#modal[open]").count()


def no_trace(d):
    p=d.p
    assert "청람열쇠" not in p.content()+p.locator("body").aria_snapshot()
    assert "위임" not in p.locator("body").inner_text()
    d.assert_public()


def controls(d,browser,report):
    p=d.p
    d.login("staff")
    for key,marker in [("Q06","기념품"),("Q07","신설"),("Q08","이동"),("Q09","폐지"),
                       ("Q15","같은 값"),("Q19","부칙"),("Q27","연결 미확정"),("Q28","겹칩니다")]:
        assert marker in d.query(key),key
        if key=="Q09":
            assert "links.csv" in p.locator("#result").inner_text()
            d.snap("11-deletion")
    d.query("Q14")
    assert p.locator(".conflicting article").count()==2
    assert "9만원" in p.locator("#detail").inner_text() and "11만원" in p.locator("#detail").inner_text()
    p.locator(".row-link").first.focus()
    p.keyboard.press("ArrowDown")
    assert "지점비용" in p.locator("tr.selected").inner_text()
    assert "11만원" in p.locator('[data-active=true]').inner_text()
    assert not p.locator('[data-act=copy-dialog]').count()
    p.locator("#query [name=scope]").select_option("HQ")
    assert not p.locator("#result").inner_text()
    d.submit("query")
    p.locator(".row-link").wait_for()
    assert "11만원" not in p.locator("#result").inner_text()
    d.fill(None,dict(d.q["Q02"],mode="SOURCE",query="제7조"))
    p.locator("select[name=field]").select_option("number")
    p.locator("[name=doc]").fill("여비")
    d.submit("query")
    p.locator(".row-link").wait_for()
    assert "T2" in p.locator("#detail").inner_text()
    assert not p.locator("[data-act=save-dialog]").count()
    d.hit("history");p.locator("#modal[open]").wait_for()
    assert "14일" in p.locator("#modal").inner_text()
    p.keyboard.press("Escape")
    p.locator(".tabs [data-id=LOOKUP]").click()
    d.fill("Q01")
    p.locator("#query [name=query]").fill("국내")
    p.locator("#suggestions button").first.wait_for()
    p.locator("#query [name=query]").press("ArrowDown")
    p.keyboard.press("Enter");p.locator(".row-link").wait_for()
    assert "14일" in p.locator("#detail").inner_text()
    assert "직접 날짜" in d.query("Q36")
    d.hit("swap");d.submit("query")
    p.locator(".edition").first.wait_for()
    assert "문구 변경" in p.locator("#result").inner_text()
    report["filters"]="movement, reuse, deletion, two-way amounts, arrow selection, full-text, alias, swap"
    # Reorder two real requests, without altering payloads or the response.
    d.fill("Q01")
    p.evaluate("""() => {
      const orig=window.fetch;
      window.fetch=async (url,init)=>{
        const answer=await orig(url,init);
        if(url==='/api/search' && JSON.parse(init.body).d1==='2026-11-30') await new Promise(r=>setTimeout(r,650));
        return answer;
      };window.restoreFetch=()=>window.fetch=orig
    }""")
    d.submit("query");p.locator("[name=d1]").fill("2026-12-01")
    d.submit("query");p.locator(".row-link").wait_for()
    p.wait_for_timeout(750)
    p.evaluate("window.restoreFetch()")
    assert "7일" in p.locator("#detail").inner_text() and "14일" not in p.locator("#detail").inner_text()
    report["overtaken"]="older response delayed 650 ms, T2 retained"
    d.login("fin")
    assert "청람열쇠" in d.query("Q22")
    p.emulate_media(media="print")
    assert not p.locator("#detail, .compare-grid").first.is_visible()
    p.emulate_media(media="screen")
    d.hit("logout")
    no_trace(d)
    d.login("staff");d.query("Q20");no_trace(d)
    p.goto(d.url+"static/OFL.txt")
    p.go_back()
    p.locator("#login").wait_for()
    no_trace(d)
    report["M15"]="logout, change account, restricted query, back, DOM, ARIA, Web Storage"
    d.login("fin")
    assert "청람열쇠" in d.query("Q22")
    other=browser.new_page(viewport={"width":1366,"height":768})
    admin=Desk(other,d.url,d.out,d.accounts)
    admin.login("ops")
    start=time.perf_counter()
    other.locator('[data-act=change-access][data-id=fin]').click()
    other.locator("#access [name=reason]").fill("합성 회수 시나리오")
    admin.submit("access")
    other.get_by_text("권한을 회수했습니다.",exact=False).wait_for()
    p.locator("#login").wait_for(timeout=5000)
    ms=round((time.perf_counter()-start)*1000)
    assert ms<=5000,ms
    no_trace(d)
    admin.assert_public()
    other.close()
    d.login("fin");d.query("Q22");no_trace(d)
    report["M13"]={"cleared_ms_after_new_session_including_revoke":ms,"subsequent":"NONE"}
    d.login("staff");d.query("Q01")
    p.context.set_offline(True)
    p.locator("#login").wait_for(timeout=4200)
    assert "영수증" not in p.content()
    p.context.set_offline(False)
    report["disconnect"]="browser offline event cleared protected screen"


def layouts(d):
    report={}
    p=d.p
    d.login("staff")
    for width,height in [(1440,900),(1366,768),(1280,720),(1024,576)]:
        p.set_viewport_size({"width":width,"height":height})
        report[str(width)]=mode={}
        for query in ("Q01","Q06","Q14","Q26"):
            d.query(query)
            mode[query]=check_frame(p,"blockquote" if width>1300 and query in ("Q01","Q06") else ".decision")
            if width==1366 or (query=="Q06" and width<1366):
                d.snap("screen-"+str(width)+"-"+query)
    p.set_viewport_size({"width":1440,"height":900})
    return report


def literal_test(d, folder):
    p=d.p
    d.provision()
    source=folder/"inert";source.mkdir()
    for name,content in change("T2",text=TAG).items():
        (source/name).write_bytes(unpack(content))
    d.import_data(source)
    d.login("ops");d.media("backup",folder);d.approve()
    d.login("staff");d.query("Q02")
    def verify():
        assert p.locator("blockquote").text_content()==TAG
        assert not p.locator("blockquote a,blockquote script").count()
        d.assert_public()
    verify()
    ref=d.save("chief")
    d.login("chief")
    d.open_by_id(ref);verify()


def main():
    if not __debug__:
        raise SystemExit("assertions required")
    parser=argparse.ArgumentParser()
    parser.add_argument("--server-python",default=sys.executable)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--only",default="")
    parser.add_argument("--exe",type=Path)
    args=parser.parse_args()
    out=args.out;out.mkdir(parents=True,exist_ok=True)
    report={}
    with tempfile.TemporaryDirectory() as tmp,sync_playwright() as pw:
        folder=Path(tmp)
        browser=pw.chromium.launch(headless=True)
        report.update(browser=browser.version)
        for scenario in ("flow","literal"):
            if args.only and scenario!=args.only:
                continue
            with live(folder/scenario,args.server_python,args.exe) as url:
                shots=out if scenario=="flow" else out/"literal"
                shots.mkdir(exist_ok=True)
                p=browser.new_page(viewport={"width":1440,"height":900},locale="ko-KR",timezone_id="Asia/Seoul")
                d=Desk(p,url,shots,roster())
                try:
                    if scenario=="literal":
                        literal_test(d,folder)
                        report["M28"]="literal source, CRLF preserved in DOM and reopen, loopback only"
                    else:
                        d.provision();d.import_data();d.login("ops");d.media("backup",folder);d.approve()
                        refs=d.lookup_flow()
                        report["layouts"]=layouts(d)
                        print("PASS browser layouts",flush=True)
                        keyboard(d)
                        report["keyboard"]="Tab/arrows/date entry/Enter/record/reopen/Esc"
                        print("PASS browser keyboard",flush=True)
                        controls(d,browser,report)
                        print("PASS browser auth",flush=True)
                    d.assert_public()
                    report[scenario]={"destinations":["127.0.0.1"],"page_errors":len(d.errors)}
                except Exception:
                    d.diagnostics()
                    raise
                finally:
                    p.close()
                    (out/"ui.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
        browser.close()
    print("PASS",list(report),flush=True)


if __name__=="__main__":
    main()
