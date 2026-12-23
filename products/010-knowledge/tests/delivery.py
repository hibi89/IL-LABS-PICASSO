"""Exercise a source-free installation through its loopback UI. No access to its DB."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import time
from urllib.parse import urlparse

from .browser import Desk, PUBLIC, digest, live, roster, sync_playwright


def views(app, refs):
    app.login("chief")
    hashes=[]
    for i,(ref,words) in enumerate(zip(refs, (["제4조","제7조","14","출장 목적"],["상충","지점비용"],["확인 필요","분할"]))):
        body=app.open_by_id(ref)
        assert all(word in body for word in words), (i,words)
        assert "읽기 전용" in body and not app.p.locator('[data-act="save-dialog"]').count()
        hashes.append(hashlib.sha256(body.encode()).hexdigest())
    return hashes


def restore(app, binary, rights, org, key, roster_number, backup_stats):
    p=app.p
    p.locator("#setup").wait_for()
    app.hit("fresh-restore")
    p.locator("#restore [name=backup]").set_input_files(binary)
    p.locator("#restore [name=org]").fill(org)
    p.locator("#restore [name=key]").fill(key)
    app.submit("restore")
    p.locator("#restore-summary input").wait_for()
    stats=p.locator("#restore-summary .stats").inner_text()
    assert stats == backup_stats
    p.locator("#restore [name=confirm]").check()
    app.submit("restore")
    p.locator("#unlock").wait_for()
    assert not p.locator("#query,#login").count()
    app.snap("13-locked")
    p.reload()
    p.locator("#unlock").wait_for()
    p.locator("#unlock [name=file]").set_input_files(rights)
    p.locator("#unlock [name=access_id]").fill(roster_number)
    p.locator("#unlock [name=key]").fill(key)
    p.locator("#unlock [name=id]").fill("ops")
    p.locator("#unlock [name=password]").fill(app.accounts["ops"])
    p.locator("#unlock [name=confirm]").check()
    app.submit("unlock")
    p.locator("#login").wait_for(timeout=10000)


def run(exe, out, example):
    if not __debug__:
        raise RuntimeError("assertions required")
    out.mkdir(exist_ok=False,parents=True)
    exe=exe.resolve()
    if (exe.parent/"src").exists() or list(exe.parent.rglob("*.py")):
        raise RuntimeError("use the source-free bundle")
    meta={"started":datetime.now(timezone.utc).isoformat(),"exe":digest(exe)}
    with tempfile.TemporaryDirectory(prefix="RL-test-") as tmp,sync_playwright() as pw:
        base=Path(tmp)
        users=roster()
        browser=pw.chromium.launch()
        meta["browser"]=browser.version
        external=[]
        @contextmanager
        def opened(home,isolated=False):
            with live(base/home,exe=exe) as url:
                ctx=browser.new_context(viewport={"width":1440,"height":900},locale="ko-KR",
                                        accept_downloads=True,timezone_id="Asia/Seoul",service_workers="block")
                if isolated:
                    def intercept(route):
                        if urlparse(route.request.url).netloc!=urlparse(url).netloc:
                            external.append(urlparse(route.request.url).hostname)
                            route.abort()
                        else:
                            route.continue_()
                    ctx.route("**/*",intercept)
                app=Desk(ctx.new_page(),url,out,users)
                try:
                    yield app
                    app.assert_public()
                    assert not app.failures,app.failures
                finally:
                    ctx.close()

        with opened("instance",True) as app:
            app.provision()
            org,key=app.org,app.key
            app.import_data(example)
            app.login("ops")
            app.media("backup",base)
            app.approve()
            refs=app.lookup_flow()
            before=views(app,refs)
            app.login("ops")
            app.snap("12-ops")
            backup=app.media("backup",base)
            rights=app.media("roster",base)
            rid=app.roster_id
            assert all(word not in backup.read_bytes() for word in (key.encode(),"국내 출장".encode()))
            # Reopen the actual downloaded backup in preview and freeze its inventory.
            app.hit("restore")
            p=app.p
            p.locator("#restore [name=backup]").set_input_files(backup)
            p.locator("#restore [name=org]").fill(org)
            p.locator("#restore [name=key]").fill(key)
            app.submit("restore")
            stats=p.locator("#restore-summary .stats").inner_text()
            p.keyboard.press("Escape")
            app.hit("logout")
            p.locator("#login").wait_for()
        tick=time.perf_counter()
        with opened("instance") as app:
            assert views(app,refs)==before
            restart=time.perf_counter()-tick
            assert restart<300
        tick=time.perf_counter()
        with opened("empty",True) as app:
            restore(app,backup,rights,org,key,rid,stats)
            assert views(app,refs)==before
            elapsed=time.perf_counter()-tick
            app.snap("14-recovered")
            app.login("ops")
            app.snap("15-verified")
        with opened("empty") as app:
            assert views(app,refs)==before
        assert external==[]
        meta.update(status="PASS",started_instances=4,backup_statistics=stats.splitlines(),
            comparisons={"restarts":2,"states":3,"hashes_match":True},browser_external_requests=0,
            restart_s=round(restart,2),fresh_folder_restore_s=round(elapsed,2),
            scope="same PC, separate empty folder, automated UI; no physical equipment replacement")
        browser.close()
    meta["finished"]=datetime.now(timezone.utc).isoformat()
    (out/"result.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(meta,flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--exe",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--example",type=Path,default=PUBLIC)
    args=parser.parse_args()
    run(args.exe,args.out,args.example)
