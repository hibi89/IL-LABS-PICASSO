"""Disposable offline demo with synthetic ledgers only."""

import secrets, tempfile, webbrowser, io
from pathlib import Path
from waitress import create_server
from app import ROOT, create
from store import init, account, db
from engine import FIELDS


def seed(path):
    password = secrets.token_urlsafe(12)
    init(path, password)
    with db(path, True) as c:
        for user, role in [
            ("buy", "buyer"),
            ("buyer2", "buyer"),
            ("stock", "warehouse"),
            ("fin", "finance"),
        ]:
            account(c, user, role, password, "admin")
    app = create(path)
    c = app.test_client()

    def post(op, **kw):
        r = c.post("/api/" + op, headers={"X-Desk": "1"}, **kw)
        if r.status_code != 200:
            raise RuntimeError(r.status_code)
        return r.json

    post("login", json={"name": "buy", "password": password})

    def fixture():
        return {
            k: (
                io.BytesIO((ROOT / "tests" / "public" / (k + ".csv")).read_bytes()),
                k + ".csv",
            )
            for k in FIELDS
        }

    cut = "2026-12-20"
    sig = post("preview", data=dict(cut=cut, **fixture()))["signature"]
    post(
        "import",
        data=dict(cut=cut, previous="0", confirmed="yes", signature=sig, **fixture()),
    )
    return app, password


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        app, pw = seed(Path(d) / "demo.sqlite")
        server = create_server(app, host="127.0.0.1", port=0)
        url = f"http://127.0.0.1:{server.effective_port}"
        print("SYNTHETIC DEMO ONLY | buy / buyer2 / stock / fin / admin")
        print("Session password:", pw)
        print(url, flush=True)
        webbrowser.open(url)
        server.run()
