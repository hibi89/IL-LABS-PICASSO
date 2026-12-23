"""Operational scenarios on an actual UI, including two simultaneous sets of review data."""
import argparse
import csv
import json
from pathlib import Path
import tempfile
import time

from .browser import Desk, PUBLIC, live, roster, rows, sync_playwright


def prepare(path):
    path.mkdir()
    for name in ("clauses.csv","links.csv","terms.csv"):
        contents=rows(PUBLIC/name)
        if name=="links.csv":
            contents.reverse()
        elif name=="clauses.csv":
            next(r for r in contents if r["id"]=="T2")["locator"]="B 3쪽 · 정정 위치"
        else:
            contents.append(dict(term="국내 출장 정정 용어",topic=contents[0]["topic"]))
        with (path/name).open("w",encoding="utf-8-sig",newline="") as f:
            writer=csv.DictWriter(f, fieldnames=contents[0].keys())
            writer.writeheader()
            writer.writerows(contents)


def panel_isolation(d,path):
    p=d.p
    d.login("writer")
    p.locator(".nav-item[data-id=manage]").click()
    p.locator("#upload input").set_input_files([path/name for name in ("terms.csv","links.csv","clauses.csv")])
    d.submit("upload")
    p.locator("#send").wait_for()
    opening=p.locator("#preview .changes")
    p.locator("#preview summary").filter(has_text="신규·변경").click()
    assert "정정 위치" in opening.inner_text()
    d.hit("open-request")
    p.locator("#modal summary").filter(has_text="신규·변경").click()
    p.locator("#modal .paginator input").fill("제4조")
    p.wait_for_timeout(100)
    old=p.locator("#modal .changes").inner_text()
    preview=opening.inner_text()
    assert "제4조" in old and "정정 위치" not in old, "existing review shows a different preview"
    assert "정정 위치" in preview and "제4조" not in preview, "review modal changed the underlying proposal"
    p.keyboard.press("Escape")
    for field in p.locator("#send [name^=why]").all():
        field.fill("정정 위치 검증")
    p.locator("#send [name=reason]").fill("입력 묶음 대조")
    p.locator("#send [name=verified]").check()
    d.submit("send")
    p.get_by_text("승인 대기",exact=True).first.wait_for()
    d.login("ops")
    d.media("backup",path)
    d.login("chief")
    p.locator(".nav-item[data-id=approve]").click()
    d.hit("open-request")
    p.locator("#review input[name=verified]").check()
    if p.locator("#review input[name=risk]").count():
        p.locator("#review input[name=risk]").check()
    p.locator("#review [name=memo]").fill("위치 정정 대조")
    d.submit("review")
    p.locator("#modal").wait_for(state="hidden")
    d.login("staff")
    assert "정정 위치" in d.query("Q02")


def main():
    if not __debug__:
        raise SystemExit("assertions required")
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--exe",type=Path)
    args=ap.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory() as temp,sync_playwright() as pw:
        folder=Path(temp)
        prepare(folder/"delta")
        browser=pw.chromium.launch()
        with live(folder/"sample",exe=args.exe) as url:
            p=browser.new_page(viewport={"width":1440,"height":900},locale="ko-KR",timezone_id="Asia/Seoul")
            d=Desk(p,url,args.out,roster())
            d.provision()
            d.import_data()
            d.login("ops")
            d.media("backup",folder)
            d.approve()
            try:
                panel_isolation(d,folder/"delta")
                d.assert_public()
                print("PASS review panel isolation and publication")
            except Exception:
                d.diagnostics()
                raise
            finally:
                p.close()
        browser.close()


if __name__=="__main__":
    main()
