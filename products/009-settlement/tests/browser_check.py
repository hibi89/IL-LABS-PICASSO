from test_app import setup
from test_rules import base
from app import create
from playwright.sync_api import sync_playwright
import tempfile, threading, os
from pathlib import Path
from waitress import create_server
from openpyxl import load_workbook

with tempfile.TemporaryDirectory() as td, sync_playwright() as pw:
    path = Path(td) / "desk.sqlite"
    password = setup(path)
    server = create_server(create(path), host="127.0.0.1", port=0)
    threading.Thread(target=server.run, daemon=True).start()
    browser = pw.chromium.launch(
        executable_path=os.environ.get("CHROMIUM_PATH") or None
    )
    page = browser.new_page(viewport={"width": 1440, "height": 940})
    page.set_default_timeout(12000)
    errors = []
    requests = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: requests.append(r.url))
    url = f"http://127.0.0.1:{server.effective_port}"
    page.goto(url)

    def login(name):
        page.fill("#name", name)
        page.fill("#pw", password)
        page.click("form button")

    login("buy")
    page.click("#new")
    page.fill("[name=cut]", "2026-12-20")
    for k in ("orders", "receipts", "invoices"):
        page.set_input_files(f"[name={k}]", base / "public" / (k + ".csv"))
    page.click("#peek")
    page.check("#yes")
    page.click("#confirm")
    page.fill("#query", "RT1")
    page.get_by_role("button", name="RT1", exact=True).click()
    assert "R1003" in page.inner_text("dialog")
    page.click("#close")
    page.fill("#query", "R13")
    assert page.locator("#detail button", has_text="R13").count() == 2
    page.fill("#query", "")
    page.locator("tr[data-id]", has_text="PO-1042").click()
    page.wait_for_selector("#notice", state="hidden", timeout=8000)
    assert "120,000" in page.inner_text("#detail")
    out = Path(os.environ.get("MATCHDESK_EVIDENCE", base.parent / "private"))
    out.mkdir(exist_ok=True)
    page.screenshot(path=out / "desk.png")
    for width in [1280, 1100, 390]:
        page.set_viewport_size({"width": width, "height": 850})
        assert page.evaluate("document.body.scrollWidth<=innerWidth"), width
    page.click("#exit")
    login("fin")
    page.fill("#query", "RT1")
    page.click("#excel")
    with page.expect_download() as dl:
        page.click("#download")
    wb = load_workbook(dl.value.path().open("rb"))
    assert wb["판정"].max_row == 26
    assert not errors, errors
    assert all(u.startswith(url + "/") for u in requests)
    print(
        "PASS RT1 R13 1440 1280 1100 390 filtered export 25 / requests",
        len(requests),
        "external 0",
    )
    browser.close()
    server.close()
