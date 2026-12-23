"""Browser acceptance, with only synthetic users and CSV data. No live organisation."""
import argparse
import contextlib
import csv
import hashlib
import json
import os
from pathlib import Path
import platform
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "tests" / "public"


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def roster():
    return {r["actor"]:secrets.token_urlsafe(18) for r in rows(PUBLIC / "actors.csv")}


def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


@contextlib.contextmanager
def live(home, python=sys.executable, exe=None):
    command = ([str(exe), "--test-home", str(home)] if exe else
               [python, "-B", "-X", "utf8", "-m", "src.app", "--home", str(home)])
    env = os.environ.copy()
    if os.name == "nt" and not exe and (Path(python).parents[1]/"pyvenv.cfg").exists():
        # Avoid a redirector process keeping the temporary instance alive.
        env["PYTHONPATH"] = str(Path(python).parents[1]/"Lib/site-packages")
        command[0] = sys.executable
    if exe:
        env.pop("PYTHONPATH",None)
        marker = home/"local.port"
        prior = marker.stat().st_mtime_ns if marker.is_file() else -1
    proc = subprocess.Popen(command, env=env, cwd=ROOT if not exe else Path(exe).parent,
                            stdout=subprocess.PIPE, encoding="utf-8",
                            creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    try:
        if exe:
            limit=time.monotonic()+35
            while proc.poll() is None and time.monotonic()<limit:
                if marker.is_file() and marker.stat().st_mtime_ns!=prior:
                    port=marker.read_text("ascii").strip()
                    if port.isdecimal():
                        break
                time.sleep(.05)
            else:
                raise RuntimeError(f"packaged app startup failed (exit {proc.poll()})")
            line=f"RULELENS http://127.0.0.1:{int(port)}/"
        else:
            line = proc.stdout.readline().strip()
        if not line.startswith("RULELENS http://127.0.0.1:"):
            raise RuntimeError("could not start test instance")
        yield line.split()[1]
    finally:
        if proc.poll() is None:
            proc.terminate()
        proc.wait(timeout=10)
        proc.stdout.close()


class Desk:
    def __init__(self, page, url, output, accounts):
        self.p, self.url, self.out, self.accounts = page, url, output, accounts
        self.destinations, self.errors, self.failures = set(), [], []
        self.q = {r["case_id"]:r for r in rows(PUBLIC/"queries.csv")}
        self.p.set_default_timeout(6000)
        self.p.on("pageerror", lambda err:self.errors.append(str(err)))
        self.p.on("request",lambda req:self.destinations.add(urlparse(req.url).netloc))
        self.p.on("response",lambda res:self.failures.append([urlparse(res.url).path, res.status]) if res.status>=400 else None)
        self.p.goto(url,timeout=30000)

    def snap(self, filename):
        self.p.evaluate("document.fonts.ready")
        self.p.screenshot(path=self.out/(filename+".png"), animations="disabled")

    def hit(self, action):
        self.p.locator('[data-act="'+action+'"]').first.click()

    def submit(self, form):
        self.p.locator("#"+form+' [type=submit]').click()

    def provision(self):
        p = self.p
        p.locator("#setup").wait_for()
        self.snap("00-setup")
        p.locator("[name=name]").fill("IL LABS 검증 조직")
        for idx,(uid,pw) in enumerate(self.accounts.items()):
            p.locator(f"[name=uid{idx}]").fill(uid)
            p.locator(f"[name=pw{idx}]").fill(pw)
        p.locator("[name=ready]").check()
        self.submit("setup")
        p.locator("#recovery-key").wait_for(timeout=15000)
        self.key=p.locator("#recovery-key").inner_text()
        self.org=p.locator("#org-id").inner_text()
        p.locator("[name=suffix]").fill(self.key[-8:])
        p.locator("[name=ready]").check()
        self.submit("confirm-setup")
        p.locator("#login").wait_for()
        self.snap("01-login")

    def login(self, uid):
        p=self.p
        if p.locator("#shell").count():
            self.hit("logout")
        p.locator("#login [name=id]").fill(uid)
        p.locator("#login [name=password]").fill(self.accounts[uid])
        self.submit("login")
        p.locator("#shell").wait_for(timeout=12000)
        p.locator('[data-act="media"]' if uid=="ops" else "#query").first.wait_for()

    def fill(self, key, row=None):
        p=self.p
        q=row or self.q[key]
        p.locator('.tabs button[data-id="'+q["mode"]+'"]').click()
        for name in ["event","scope"]:
            p.locator("#query [name="+name+"]").select_option(q[name])
        for name in ["d1","d2","known"]:
            if q[name]:
                p.locator("#query [name="+name+"]").fill(q[name])
        p.locator("#query [name=query]").fill(q["query"])

    def query(self,key,row=None):
        self.fill(key, row)
        self.submit("query")
        self.p.locator(".decision-label").wait_for()
        return self.p.locator("#result").inner_text()

    def import_data(self, folder=PUBLIC):
        p=self.p;self.login("writer")
        p.locator(".nav-item[data-id=manage]").click()
        p.locator("#upload input").set_input_files([folder/name for name in ("terms.csv","links.csv","clauses.csv")])
        self.submit("upload")
        p.locator("#send").wait_for()
        self.snap("02-preview")
        for locator in p.locator("input[name^=why]").all():
            locator.fill("담당자가 공지한 합성 개정 이력")
        p.locator("[name=verified]").check()
        self.submit("send")
        p.locator("[data-act=open-request]").first.wait_for()

    def media(self,kind,folder):
        p=self.p
        p.locator(f'[data-act=media][data-id={kind}]').click()
        p.locator("#export-media [name=key]").fill(self.key)
        with p.expect_download() as waiting:
            self.submit("export-media")
        d=waiting.value
        file=folder / d.suggested_filename
        d.save_as(file)
        p.locator("#verify-media input[type=file]").set_input_files(file)
        p.locator("#verify-media [name=key]").fill(self.key)
        p.locator("#verify-media input[type=checkbox]").check()
        self.submit("verify-media")
        p.get_by_text("대조 완료",exact=False).first.wait_for()
        assert digest(file) in p.locator("#modal").inner_text()
        if kind=="roster":
            self.roster_id=p.locator("#media-number").inner_text()
        p.keyboard.press("Escape")
        return file

    def approve(self):
        p=self.p;self.login("chief")
        p.locator(".nav-item[data-id=approve]").click()
        self.hit("open-request")
        p.locator("summary").filter(has_text="신규·변경").click()
        p.locator("#delta-filter").fill("국내 출장")
        self.snap("03-review")
        p.locator("#review input[name=verified]").check()
        self.submit("review")
        p.locator("#modal").wait_for(state="hidden")
        p.get_by_text("게시 완료",exact=True).wait_for()

    def save(self, receiver, memo=""):
        p=self.p; self.hit("save-dialog")
        p.locator("[name=recipient]").select_option(receiver)
        if memo:
            p.locator("[name=memo]").fill(memo)
        p.locator("[name=checked]").check()
        self.submit("save-form")
        p.locator("#reference").wait_for()
        ref=p.locator("#reference").inner_text()
        p.keyboard.press("Escape")
        return ref

    def open_by_id(self, ref, allow=True):
        p=self.p
        p.locator(".nav-item[data-id=records]").click()
        p.locator("#find-record input").fill(ref)
        self.submit("find-record")
        p.locator("#reference" if allow else "#error .note").wait_for()
        if allow:
            assert ref==p.locator("#reference").inner_text()
        return p.locator("#main").inner_text()

    def assert_public(self):
        p=self.p
        assert not self.errors, self.errors
        assert self.destinations=={urlparse(self.url).netloc},self.destinations
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert p.evaluate("!sessionStorage.length&&Object.keys(localStorage).every(k=>k==='rl-theme')")
        assert "?" not in p.url

    def lookup_flow(self):
        p=self.p
        self.login("staff")
        self.snap("04-start")
        assert "14일" in self.query("Q01")
        self.snap("05-lookup")
        self.hit("compare-date")
        p.locator(".compare-grid").wait_for()
        assert all(v in p.locator("#result").inner_text() for v in ("제4조","제7조","14","출장 목적","이동"))
        def verify_comparison():
            original=p.locator(".edition").first
            current=p.locator(".edition").last
            assert original.locator(".previous-value").count()>0 and current.locator("ins").count()>0
            assert not p.locator(".edition del, .edition s").count()
            assert original.locator("blockquote").text_content()=="출장 종료 후 14일 안에 영수증을 제출한다."
            assert current.locator("blockquote").text_content()=="출장 종료 후 7일 안에 영수증과 출장 목적을 제출한다."
            assert p.locator(".edition *").evaluate_all("els=>els.every(e=>!getComputedStyle(e).textDecorationLine.includes('line-through'))")
            assert p.locator(".datum .metric").all_text_contents()==["14일","7일"]
            assert p.locator(".ticks").first.locator(".filled").count()==14
            assert p.locator(".ticks").last.locator(".filled").count()==7
        verify_comparison()
        self.snap("06-compare")
        ref=self.save("chief")
        self.hit("theme")
        verify_comparison()
        self.snap("07-dark")
        self.hit("theme")
        conflict=self.query("Q14")
        assert "상충" in conflict and "지점비용" in conflict and "여비" in conflict
        self.snap("08-conflict")
        conflict_id=self.save("chief","양쪽 금액을 대조해 주세요.")
        for i in ("Q20","Q38"):
            result=self.query(i)
            assert "확인 가능한 근거가 없습니다" in result and "청람열쇠" not in result
        assert "확인 필요" in self.query("Q26")
        self.snap("09-split")
        review_id=self.save("chief","분할된 두 조항을 확인해 주세요.")
        self.login("fin")
        assert "청람열쇠" in self.query("Q21")
        self.login("chief")
        assert "14" in self.open_by_id(ref)
        verify_comparison()
        self.snap("10-reopen")
        self.assert_public()
        return [ref,conflict_id,review_id]

    def diagnostics(self):
        print("PAGE", self.p.url, self.errors, self.failures, flush=True)
        for name in ("#modal-error","#error","#notice"):
            if self.p.locator(name).count():
                print(name, self.p.locator(name).inner_text()[:250], flush=True)
        if not self.p.locator("#recovery-key").count() and not self.p.locator(".secret").count():
            self.snap("failure")


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--server-python",default=sys.executable)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    out=args.out;out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp,sync_playwright() as pw:
        folder=Path(tmp)
        users=roster()
        browser=pw.chromium.launch(headless=True)
        with live(folder/"store",args.server_python) as url:
            p=browser.new_page(viewport={"width":1440,"height":900},locale="ko-KR",timezone_id="Asia/Seoul")
            app=Desk(p,url,out,users)
            try:
                app.provision()
                app.import_data()
                app.login("ops")
                app.media("backup",folder)
                app.approve()
                refs=app.lookup_flow()
                print("PASS wizard, accounts, backup media, four-eyes, query, records",browser.version,flush=True)
            except Exception:
                app.diagnostics()
                raise
            p.close()
        browser.close()


if __name__=="__main__":
    main()
