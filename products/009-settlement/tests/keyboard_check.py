"""Focus, selection, handoff and responsive grid. Only public fixtures."""

import os, tempfile, threading
from scale import build
from pathlib import Path
from test_app import setup, create, call, put
from test_rules import files
from playwright.sync_api import sync_playwright
from waitress import create_server


def inspect(page, key, line="001", item="정밀 베어링"):
    chosen = page.locator("#list tr.chosen")
    assert key in chosen.inner_text(), ("row", key, chosen.inner_text())
    assert key in page.inner_text("#detail"), ("detail", key)
    page.get_by_role("button", name="배정", exact=True).click()
    for selector in ("#list tr.chosen", "#detail", "dialog .subject"):
        detail = " ".join(page.inner_text(selector).split())
        assert f"{key} / {line}" in detail and item in detail, (selector, detail)
    page.keyboard.press("Escape")
    page.wait_for_selector("dialog", state="hidden")
    page.wait_for_selector("#list tr.chosen:focus", state="attached")


def run():
    folder = Path(os.environ.get("MATCHDESK_EVIDENCE", "private"))
    folder.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        path = Path(tmp) / "desk.sqlite"
        password = setup(path)
        app = create(path)
        buyer = app.test_client()
        assert call(buyer, "login", name="buy", password=password).status_code == 200
        assert put(buyer, files()).status_code == 200
        server = create_server(app, host="127.0.0.1", port=0)
        threading.Thread(target=server.run, daemon=True).start()
        browser = pw.chromium.launch(
            executable_path=os.environ.get("CHROMIUM_PATH") or None
        )
        try:
            page = browser.new_page(
                viewport={"width": 1440, "height": 970}, locale="ko-KR"
            )
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.set_default_timeout(14000)
            page.goto(f"http://127.0.0.1:{server.effective_port}")
            page.fill("#name", "buy")
            page.fill("#pw", password)
            page.click("form button")
            page.wait_for_selector("#list tr.chosen")
            dims = page.locator(".grid").evaluate("x=>[x.clientWidth,x.scrollWidth]")
            target = page.locator("#list tr[data-id]", has_text="PO-1042")
            target.focus()
            page.keyboard.press("Enter")
            print(
                "MD009-03 enter PO-1042, selected",
                page.locator("tr.chosen").inner_text().splitlines()[0],
            )
            print("MD009-05 width", dims)
            page.set_viewport_size({"width": 1440, "height": 1060})
            page.mouse.move(1, 1)
            page.evaluate("window.scrollTo(0,0)")
            page.screenshot(path=folder / "selection.png")
            inspect(page, "PO-1042")
            assert dims[0] >= dims[1]
            assert "청구 초과 5" in page.inner_text("#detail")
            assert "이월" in page.inner_text("#metrics")
            assert "미확정 7" in page.inner_text("#list")
            page.fill("#query", "PO-2013")
            both = page.locator("#list tr[data-id]")
            assert both.count() == 2
            both.first.click()
            inspect(page, "PO-2013", "001", "클램프")
            page.keyboard.press("ArrowDown")
            inspect(page, "PO-2013", "002", "클램프")
            page.keyboard.press("ArrowUp")
            inspect(page, "PO-2013", "001", "클램프")
            page.keyboard.press("Tab")
            assert both.last.evaluate("r=>r===document.activeElement")
            page.keyboard.press("Enter")
            inspect(page, "PO-2013", "002", "클램프")
            page.fill("#query", "PO-1042")
            page.set_viewport_size({"width": 390, "height": 844})
            page.locator("#list tr.chosen").click()
            page.get_by_role("button", name="RT1", exact=True).click()
            assert "RT1" in page.inner_text("dialog")
            page.keyboard.press("Escape")
            page.wait_for_selector("dialog", state="hidden")
            page.set_viewport_size({"width": 1440, "height": 970})
            fs = build(115)
            name, raw = fs["invoices"]
            fs["invoices"] = (name, raw.replace(b",100,100,10", b",101,101,10"))
            assert put(buyer, fs).status_code == 200
            page.reload()
            page.wait_for_selector("#list tr.chosen")
            page.fill("#query", "부품")
            page.click("#next")
            assert "2 / 3" in page.inner_text("#list")
            r = page.locator("#list tr[data-id]").nth(4)
            key = r.locator("td").nth(3).inner_text().split()[0]
            r.focus()
            page.keyboard.press("Enter")
            inspect(page, key, "001", "부품")
            print(
                "PASS click/tab/arrows/enter/esc, same PO and name, page 2, 390px RT1"
            )
            assert not errors, errors
        finally:
            browser.close()
            server.close()


if __name__ == "__main__":
    run()
