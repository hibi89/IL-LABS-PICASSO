"""Reproduce MD009-09 through real local HTTP, download both workbooks, compare CSVs."""

from pathlib import Path
from decimal import Decimal
import io, os, tempfile, threading

from test_app import setup, create
from test_units import changed, expected, files, cut, workbook_units
from openpyxl import load_workbook
from playwright.sync_api import sync_playwright
from waitress import create_server


def visible(page, selector):
    groups = page.locator(selector + " [data-unit-kind]").evaluate_all(
        "rows => rows.map(r=>[r.dataset.unitKind,...[...r.cells].map(c=>c.innerText)])"
    )
    out = {k: {} for k in ("orders", "receipts", "invoices")}
    for k, _, u, *numbers in groups:
        assert u not in out[k]
        out[k][u] = [Decimal(n.replace(",", "")) for n in numbers]
    return out


def run():
    out = Path(os.environ.get("MATCHDESK_EVIDENCE", "private"))
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td, sync_playwright() as pw:
        path = Path(td) / "synthetic.sqlite"
        password = setup(path)
        server = create_server(create(path), host="127.0.0.1", port=0)
        worker = threading.Thread(target=server.run, daemon=True)
        worker.start()
        browser = pw.chromium.launch(
            executable_path=os.environ.get("CHROMIUM_PATH") or None
        )
        url = f"http://127.0.0.1:{server.effective_port}"
        issues = []
        page = browser.new_page(
            viewport={"width": 1440, "height": 1060}, locale="ko-KR"
        )
        page.set_default_timeout(18000)
        page.on("pageerror", lambda e: issues.append(str(e)))
        page.on(
            "request",
            lambda r: (
                issues.append("external request")
                if not r.url.startswith(url + "/")
                else None
            ),
        )

        def login(name):
            page.fill("#name", name)
            page.fill("#pw", password)
            page.click("form button")
            page.wait_for_selector("#exit")

        try:
            page.goto(url)
            for label, fs, total in [
                ("original", files(), 110801),
                ("edited", changed(), 133551),
            ]:
                login("buy")
                page.click("#new")
                page.fill("[name=cut]", cut)
                for k, (file, raw) in fs.items():
                    page.set_input_files(
                        f"[name={k}]", dict(name=file, buffer=raw, mimeType="text/csv")
                    )
                page.click("#peek")
                page.wait_for_selector("#yes")
                page.mouse.move(1, 1)
                page.locator("#preview").evaluate(
                    "e=>e.scrollIntoView({block:'start'})"
                )
                page.screenshot(path=out / f"{label}.png")
                ui = visible(page, "#preview")
                preview = page.inner_text("#preview")
                page.set_viewport_size({"width": 390, "height": 844})
                if page.locator(".unitSummary").count():
                    assert page.locator(".unitSummary").evaluate(
                        "s=>s.scrollWidth<=s.clientWidth"
                    )
                    assert visible(page, "#preview") == ui
                    page.locator(".unitSummary").evaluate(
                        "s=>s.scrollIntoView({block:'start'})"
                    )
                    page.screenshot(path=out / f"mobile-{label}.png")
                page.set_viewport_size({"width": 1440, "height": 1060})
                page.check("#yes")
                page.click("#confirm")
                page.wait_for_selector("dialog", state="hidden")
                page.wait_for_selector("#list tr.chosen")
                page.click("#exit")
                login("fin")
                page.click("#sources")
                saved = visible(page, "dialog")
                page.click("#close")
                page.click("#excel")
                with page.expect_download() as download:
                    page.click("#download")
                x = out / f"{label}.xlsx"
                download.value.save_as(x)
                wb = load_workbook(io.BytesIO(x.read_bytes()))
                key = next(r for r in wb["요약"].values if r[0] == "receipts")
                net = sum(r[2] or 0 for r in list(wb["판정"].values)[1:])
                assert net == total and wb["판정"].max_row == 26
                old = [
                    s
                    for s in preview.splitlines()
                    if "원수량" in s and "receipts.csv" in s
                ]
                print(
                    label,
                    "preview",
                    ui["receipts"] or old,
                    "XLSX E",
                    key[4],
                    "net",
                    net,
                    flush=True,
                )
                oracle = expected(fs, cut)
                if ui != oracle or saved != oracle or "원수량 584" in preview:
                    issues.append(label + " preview / saved source quantities")
                if key[4] == 584:
                    issues.append(label + " XLSX mixed sum")
                else:
                    assert workbook_units(wb) == oracle
                page.click("#exit")
            assert not issues, issues
            print(
                "PASS two imports: signed raw quantities, preview, 390px, saved sources, finance XLSX, external requests 0"
            )
        finally:
            browser.close()
            server.close()


if __name__ == "__main__":
    run()
