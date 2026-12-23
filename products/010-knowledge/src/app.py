"""Loopback-only application. Run python -m src.app --home <empty-directory>."""
import argparse
import contextlib
import logging
import os
from pathlib import Path
import sqlite3
import sys
import webbrowser

from flask import Flask, jsonify, request, send_from_directory
from waitress import create_server
from werkzeug.exceptions import HTTPException

from .contract import Fault
from .service import Service

ASSETS = Path(__file__).resolve().parent / "static"
STATIC = {"app.js", "app.css", "icons.js", "view.js", "inquiry.js", "manage.js", "ops.js", "il-prism.svg", "PretendardVariable.woff2", "OFL.txt"}
MAX_HTTP = 128 * 1024 * 1024


def response_error(code, message, status, **extra):
    return jsonify({"error": code, "message": message, **extra}), status


def create_app(home, port=17841):
    app = Flask(__name__, static_folder=None)
    app.config.update(MAX_CONTENT_LENGTH=MAX_HTTP, PROPAGATE_EXCEPTIONS=False,
                      SEND_FILE_MAX_AGE_DEFAULT=0)
    app.json.ensure_ascii = False
    app.extensions["rulelens"] = Service(home)
    app.config["PORT"] = port

    @app.before_request
    def boundary():
        host = "127.0.0.1:" + str(app.config["PORT"])
        if (request.host != host or request.remote_addr != "127.0.0.1"
                or request.query_string or request.headers.get("Sec-Fetch-Site", "none") not in ("same-origin", "none")):
            raise Fault()
        if request.method == "POST" and (
                request.headers.get("Origin") != "http://" + host or
                request.headers.get("X-RuleLens") != "1" or request.mimetype != "application/json"):
            raise Fault()

    @app.after_request
    def harden(response):
        response.headers.update({
            "Cache-Control": "no-store, max-age=0, private", "Pragma": "no-cache",
            "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY", "X-Content-Type-Options": "nosniff",
            "Cross-Origin-Resource-Policy": "same-origin", "Cross-Origin-Opener-Policy": "same-origin",
            "Permissions-Policy": "geolocation=(), microphone=(), camera=(), payment=(), usb=()",
            "Content-Security-Policy": ("default-src 'none'; script-src 'self'; style-src 'self'; "
                                        "img-src 'self'; connect-src 'self'; font-src 'self'; "
                                        "form-action 'none'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        })
        return response

    @app.get("/")
    def index():
        return send_from_directory(ASSETS, "index.html", conditional=False, etag=False)

    @app.get("/static/<name>")
    def asset(name):
        if name not in STATIC:
            raise Fault()
        return send_from_directory(ASSETS, name, conditional=False, etag=False)

    @app.post("/api/<op>", provide_automatic_options=False)
    def api(op):
        bearer = request.headers.get("Authorization", "")
        token = bearer[7:] if bearer.startswith("Bearer ") and bearer.isascii() else ""
        return jsonify(app.extensions["rulelens"].execute(op, request.get_json(), token))

    @app.errorhandler(Fault)
    def denied(exc):
        return response_error(exc.code, exc.message, exc.status, **exc.details)

    @app.errorhandler(Exception)
    def failed(exc):
        if isinstance(exc, HTTPException):
            return response_error("FORMAT", "잘못된 경로 또는 입력 크기입니다.", exc.code)
        if isinstance(exc, (OSError, sqlite3.Error)):
            return response_error("STORAGE", "저장소가 잠겼거나 쓸 수 없습니다. 공간과 권한 확인 후 같은 요청을 다시 시도하세요.", 503)
        return response_error("ERROR", "작업을 완료하지 못했습니다. 다시 시도하거나 운영자에게 문의하세요.", 500)
    return app


@contextlib.contextmanager
def one_seat(folder):
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (folder / "seat.lock").open("a+b") as lock:
        lock.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def serve(home, port, launch=False, notify=None):
    with one_seat(home):
        app = create_app(home, port)
        server = create_server(app, host="127.0.0.1", port=port, threads=4, expose_tracebacks=False,
                               max_request_body_size=MAX_HTTP, inbuf_overflow=MAX_HTTP + 4096,
                               outbuf_overflow=MAX_HTTP + 4096, channel_timeout=35, ident="RuleLens")
        app.config["PORT"] = server.effective_port
        url = f"http://127.0.0.1:{server.effective_port}/"
        if notify:
            notify(url, server)
        if sys.stdout:
            print("RULELENS " + url, flush=True)
        if launch:
            webbrowser.open(url)
        try:
            server.run()
        finally:
            server.close()


def main():
    root = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "IL-LABS" / "RuleLens" / "data"
    parser = argparse.ArgumentParser(description="IL LABS RuleLens")
    parser.add_argument("--home", type=Path, default=root)
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--open", action="store_true")
    args = parser.parse_args()
    logging.getLogger("waitress").disabled = True
    try:
        serve(args.home, args.port, args.open)
    except (OSError, Fault, sqlite3.Error):
        raise SystemExit("저장소 또는 실행 상태를 확인하세요. 기존 창이 열려 있으면 그 창을 사용하세요.")


if __name__ == "__main__":
    main()
