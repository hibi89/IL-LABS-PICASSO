"""Exercise a buyer and an accountant in Chromium with public Korean CSV headers."""

import os, tempfile, threading
from pathlib import Path
from openpyxl import load_workbook
from test_app import setup, create
from test_rules import files
from test_acceptance import without_return
from playwright.sync_api import sync_playwright, expect
from waitress import create_server


def sign_in(page, who, password):
    page.fill("#name", who)
    page.fill("#pw", password)
    page.click("form button")
    page.wait_for_selector("#exit")


def attach(page, fs, day):
    page.click("#new")
    page.fill("[name=cut]", day)
    for kind, (name, data) in fs.items():
        if kind == "orders":
            data = data.replace(b",po,", ",발주번호,".encode(), 1)
        page.set_input_files(
            f"[name={kind}]", dict(name=name, mimeType="text/csv", buffer=data)
        )
    page.click("#map")
    expect(page.locator("#orders-po")).to_have_value("발주번호")
    expect(page.locator("#orders-po-sample")).to_have_text("PO-1042")


def confirm(page):
    page.check("#yes")
    page.click("#confirm")
    page.wait_for_selector("dialog", state="hidden")


def gate(page, button, proof):
    page.click(button)
    assert "PO-1042 / 001" in page.inner_text("dialog .subject")
    if button == "#gate1":
        assert "TEST-R1" in page.inner_text("dialog")
    page.fill("#gateReason", "합성 사례 · 반품 정정 확인")
    page.fill("#gateProof", proof)
    page.click("#gateSave")
    page.wait_for_selector("dialog", state="hidden")


def run():
    folder = Path(os.environ.get("MATCHDESK_EVIDENCE", "private"))
    folder.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        path = Path(tmp) / "desk.sqlite"
        password = setup(path)
        app = create(path)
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
            sign_in(page, "buy", password)
            attach(page, files(), "2026-11-01")
            page.select_option("#orders-po", "line")
            assert "중복" in page.inner_text("#warnings")
            page.select_option("#orders-po", "")
            assert "누락" in page.inner_text("#warnings")
            page.select_option("#orders-po", "발주번호")
            page.set_viewport_size({"width": 1440, "height": 1120})
            page.fill("#profileName", "월말 매입")
            page.locator("#mapping").evaluate("el=>el.scrollIntoView({block:'start'})")
            page.mouse.move(0, 0)
            page.screenshot(path=folder / "mapping.png")
            page.click("#peek")
            expect(page.locator("#preview .warn")).to_contain_text(
                "포함된 거래가 없습니다"
            )
            assert not page.locator("#confirm").count()
            page.screenshot(path=folder / "empty.png")
            page.fill("[name=cut]", "2026-12-20")
            page.click("#peek")
            confirm(page)
            expect(page.locator("#metrics")).to_contain_text("110,801")
            attach(page, without_return(), "2026-12-20")
            page.select_option("#profileSelect", "0")
            assert "월말 매입" in page.inner_text("#profileSelect")
            page.select_option("#orders-po", "")
            assert "발주번호 → 미연결" in page.inner_text("#mappingDiff")
            page.select_option("#profileSelect", "last")
            assert "같습니다" in page.inner_text("#mappingDiff")
            page.select_option("#profileSelect", "0")
            page.click("#peek")
            expect(page.locator("#preview .warn")).to_contain_text("PO-1042")
            confirm(page)
            expect(page.locator("#detail .checkPanel")).to_contain_text("RT1")
            page.click("#gateList")
            expect(page.locator("#list .foot").first).to_contain_text("1건")
            gate(page, "#gate0", "TEST-R1")
            expect(page.locator("#proofHistory")).to_contain_text("TEST-R1")
            page.click("#exit")
            sign_in(page, "fin", password)
            expect(page.locator("#proofHistory")).to_contain_text("TEST-R1")
            page.mouse.move(0, 0)
            page.evaluate("window.scrollTo(0,0)")
            page.screenshot(path=folder / "accounting.png")
            page.click("#excel")
            assert "원장 확인 미결 1건" in page.inner_text("dialog")
            with page.expect_download() as download:
                page.click("#download")
            book = Path(tmp) / "workbook.xlsx"
            download.value.save_as(book)
            wb = load_workbook(book)
            assert len(wb.sheetnames) == 5 and wb["판정"].max_row == 26
            assert "RT1" in str(list(wb["요약"].values))
            assert sum(r[2] or 0 for r in list(wb["판정"].values)[1:]) == -9199
            gate(page, "#gate1", "TEST-F1")
            expect(page.locator("#gateList")).to_have_count(0)
            page.select_option("#scope", "all")
            page.fill("#query", "PO-1042")
            expect(page.locator("#detail .pill")).to_have_text("일치")
            expect(page.locator("#proofHistory")).to_contain_text("TEST-F1")
            print(
                "PASS Korean mapping, warnings, reuse, all excluded, disappearance, independent confirmation, 25 rows -9199 KRW"
            )
            assert not errors, errors
        except Exception:
            print(
                "UI",
                page.locator("#err").all_text_contents(),
                page.locator("#notice").all_text_contents(),
            )
            page.screenshot(path=folder / "diagnostic.png")
            raise
        finally:
            browser.close()
            server.close()


if __name__ == "__main__":
    run()
