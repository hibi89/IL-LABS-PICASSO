from flask import Flask, request, session, jsonify, send_file
from werkzeug.security import check_password_hash
from pathlib import Path
import secrets, json, sqlite3, uuid, tempfile, time, getpass, sys, io
from engine import FIELDS, reconcile, digest
from store import (
    db,
    init,
    one,
    now,
    account,
    backup,
    restore,
    load_items,
    review,
    dump,
    log,
    fail,
)
from report import report
from datetime import timedelta

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "private" / "desk.sqlite"


def create(path=DB):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=secrets.token_hex(32),
        MAX_CONTENT_LENGTH=24000000,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Strict",
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
        TRUSTED_HOSTS=["127.0.0.1", "localhost"],
    )
    from threading import Lock

    lock = Lock()
    cache = {}
    attempts = []
    login_lock = Lock()

    @app.after_request
    def headers(r):
        r.headers.update(
            {
                "Cache-Control": "no-store",
                "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'self'",
                "X-Content-Type-Options": "nosniff",
            }
        )
        return r

    @app.get("/")
    def index():
        return app.send_static_file("index.html")

    @app.errorhandler(PermissionError)
    def denied(e):
        return jsonify(error="요청 권한이 없습니다."), 403

    @app.errorhandler(RuntimeError)
    def conflict(e):
        return jsonify(error=str(e)), 409

    @app.errorhandler(ValueError)
    def bad(e):
        return jsonify(error=str(e)), 400

    @app.errorhandler(KeyError)
    @app.errorhandler(TypeError)
    @app.errorhandler(AttributeError)
    def invalid(e):
        return jsonify(error="입력 필드와 형식을 확인하세요."), 400

    @app.errorhandler(sqlite3.Error)
    @app.errorhandler(OSError)
    def disk(e):
        return jsonify(error="저장 실패. 디스크와 잠금을 확인하세요."), 503

    @app.post("/api/<op>")
    def api(op):
        if request.headers.get("X-Desk") != "1" or request.headers.get(
            "Origin", request.host_url.rstrip("/")
        ) != request.host_url.rstrip("/"):
            raise PermissionError
        p = request.get_json(silent=True) or {}
        if op == "logout":
            session.clear()
            return {}
        with db(path, op not in ("login", "state", "view", "events", "preview")) as c:
            if op == "login":
                t = time.monotonic()
                with login_lock:
                    attempts[:] = [i for i in attempts if t - i < 60]
                    if len(attempts) >= 10:
                        return jsonify(error="잠시 후 다시 로그인하세요."), 429
                    attempts.append(t)
                u = one(c, "select * from users where name=?", p["name"])
                if not u or not check_password_hash(u["pw"], p["password"]):
                    return jsonify(error="계정 또는 비밀번호 확인"), 401
                with login_lock:
                    if t in attempts:
                        attempts.remove(t)
                session.clear()
                session.permanent = True
                session.update(name=u["name"], stamp=digest(u["pw"].encode()))
            user = session.get("name")
            u = one(c, "select * from users where name=?", user)
            if not u or session.get("stamp") != digest(u["pw"].encode()):
                return jsonify(error="로그인이 필요합니다."), 401
            role = u["role"]
            wh = role == "warehouse"

            def allow(*a):
                if role not in a:
                    raise PermissionError

            policy = one(
                c, "select * from policies where reviewer is not null order by id desc"
            )
            latest = one(c, "select coalesce(max(id),0) from batches")[0]
            if op in ("state", "login"):
                batches = [
                    dict(r)
                    for r in c.execute(
                        "select id,cut,policy,user,t,previous from batches order by id desc"
                    )
                    if not wh
                    or one(
                        c, "select 1 from items where bid=? and owner=?", r["id"], user
                    )
                ]
                return dict(
                    name=user,
                    role=role,
                    batches=batches,
                    latest=latest,
                    users=[]
                    if wh
                    else [dict(r) for r in c.execute("select name,role from users")],
                    policy=dict(policy),
                    drafts=[
                        dict(r)
                        for r in c.execute(
                            "select * from policies where reviewer is null"
                        )
                    ]
                    if role in ("admin", "finance")
                    else [],
                )
            if op == "account":
                allow("admin")
                if one(c, "select 1 from users where name=?", p["name"]) and not p.get(
                    "replace"
                ):
                    fail("기존 계정입니다. 변경 여부를 명시하세요.")
                account(c, p["name"], p["role"], p["password"], user)
                return {}
            if op == "backup":
                allow("admin")
                log(c, user, "백업 요청")
                c.commit()
                file, h, counts = backup(path)
                return dict(name=file.name, sha=h, counts=counts)
            if op == "policy":
                allow("admin")
                if (
                    not p["reason"].strip()
                    or not 1 <= int(p["box"]) <= 10000
                    or one(c, "select 1 from policies where reviewer is null")
                ):
                    fail("미검토 초안 또는 계수·사유 확인")
                c.execute(
                    "insert into policies(box,author,reason) values(?,?,?)",
                    (int(p["box"]), user, p["reason"]),
                )
                log(c, user, "정책 초안", box=p["box"], reason=p["reason"])
                return {}
            if op == "activate":
                allow("finance")
                if not c.execute(
                    "update policies set reviewer=? where author!=? and id=? and reviewer is null",
                    (user, user, p["id"]),
                ).rowcount:
                    raise PermissionError
                log(c, user, "정책 승인", version=p["id"])
                return {}
            if op in ("preview", "import"):
                allow("buyer")
                form = request.form
                fs = {}
                for k in FIELDS:
                    if len(request.files.getlist(k)) != 1:
                        fail(k + " 파일 1개 필요")
                    f = request.files[k]
                    if not f.filename.lower().endswith(".csv"):
                        fail(k + " CSV 필요")
                    fs[k] = (Path(f.filename).name, f.read())
                mapping = json.loads(form.get("mapping", "{}"))
                data = reconcile(fs, form["cut"], policy["box"], mapping)
                if not any(m["count"] for m in data["meta"].values()):
                    fail("빈 배치")
                sig = digest(
                    dump(
                        [
                            data["cut"],
                            policy["id"],
                            [
                                (m["sha256"], m["mapping"])
                                for m in data["meta"].values()
                            ],
                        ]
                    ).encode()
                )
                if op == "preview":
                    last = (
                        json.loads(
                            one(c, "select meta from batches where id=?", latest)[0]
                        )
                        if latest
                        else {}
                    )
                    return dict(
                        meta=data["meta"],
                        changed=[
                            k
                            for k, m in last.items()
                            if m["mapping"] != data["meta"][k]["mapping"]
                        ],
                        signature=sig,
                        total=data["total"],
                        previous=latest,
                    )
                if form.get("confirmed") != "yes" or sig != form.get("signature"):
                    fail("누적 이력과 미리보기를 확인하세요.")
                prev = one(c, "select id from batches where signature=?", sig)
                if prev:
                    return dict(id=prev[0], duplicate=True)
                if int(form["previous"]) != latest:
                    raise RuntimeError("새 배치가 있습니다. 다시 미리보기하세요.")
                bid = c.execute(
                    "insert into batches(signature,cut,policy,user,t,meta,totals,excluded,previous) values(?,?,?,?,?,?,?,?,?)",
                    (
                        sig,
                        data["cut"],
                        policy["id"],
                        user,
                        now(),
                        dump(data["meta"]),
                        dump(data["total"]),
                        dump(data["excluded"]),
                        latest,
                    ),
                ).lastrowid
                for k, (n, raw) in fs.items():
                    c.execute("insert into originals values(?,?,?)", (bid, k, raw))
                for x in data["results"]:
                    stage = {"MATCH": "일치", "PARTIAL": "이월", "OPEN": "이월"}.get(
                        x["decision"], "미검토"
                    )
                    c.execute(
                        "insert into items values(?,?,?,?,'','',0)",
                        (bid, x["id"], dump(x), stage),
                    )
                log(
                    c,
                    user,
                    "배치 확정",
                    bid,
                    previous=latest,
                    policy=policy["id"],
                    signature=sig,
                )
                return dict(id=bid)
            bid = int(p["bid"])
            b = one(c, "select * from batches where id=?", bid)
            if not b:
                fail("배치 없음")
            allow("buyer", "finance", "warehouse")
            version, saved = one(
                c, "select seq,t from events where bid=? order by seq desc limit 1", bid
            )
            if op == "view":
                if wh:
                    rows = list(load_items(c, bid, user))
                    if not rows:
                        raise PermissionError
                    return dict(rows=rows, version=version)
                # Only buyer and finance share identical read scope. Version changes with each event.
                with lock:
                    key = (bid, version)
                    if key not in cache:
                        old = {
                            r["id"]: [r["delta"], r["stage"], r["decision"]]
                            for r in load_items(c, b["previous"])
                        }
                        payload = dict(
                            rows=list(load_items(c, bid)),
                            version=version,
                            previous=old,
                            saved=saved,
                            excluded=json.loads(b["excluded"]),
                            total=json.loads(b["totals"]),
                            meta=json.loads(b["meta"]),
                        )
                        cache.clear()
                        cache[key] = dump(payload).encode()
                    return app.response_class(cache[key], mimetype="application/json")
            if op == "events":
                if wh and not one(
                    c,
                    "select 1 from items where bid=? and id=? and owner=?",
                    bid,
                    p["id"],
                    user,
                ):
                    raise PermissionError
                return dict(
                    events=[
                        dict(r)
                        for r in c.execute(
                            "select * from events where bid=? and item=? order by seq desc",
                            (bid, p["id"]),
                        )
                        if not wh or r["user"] == user
                    ]
                )
            if op == "review":
                review(c, b, user, role, p)
                return {}
            if op == "export":
                allow("finance")
                if p["version"] != version:
                    raise RuntimeError("검토 변경 발생. 새로고침 후 확인하세요.")
                name = f"MatchDesk-{bid}-{uuid.uuid4().hex[:12]}.xlsx"
                with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
                    target = Path(tmp) / name
                    report(c, b, target)
                    data = target.read_bytes()
                log(
                    c,
                    user,
                    "전체 출력 생성",
                    bid,
                    version=version,
                    scope="전체 5시트",
                    sha=digest(data),
                )
                return send_file(
                    io.BytesIO(data), as_attachment=True, download_name=name
                )
            raise PermissionError

    return app


if __name__ == "__main__":
    if not DB.exists() or DB.stat().st_size == 0:
        init(DB, getpass.getpass("Initial admin password (12-128): "))
    if sys.argv[1:2] == ["restore"]:
        with db(DB) as c:
            if not check_password_hash(
                one(c, "select pw from users where name='admin'")[0],
                getpass.getpass("Admin: "),
            ):
                sys.exit("Access denied")
        src = DB.parent / Path(sys.argv[2]).name
        if src.suffix != ".bak":
            sys.exit("Expected .bak")
        print(restore(DB, src, sys.argv[3]))
        sys.exit()
    from waitress import serve

    print("http://127.0.0.1:8791")
    serve(
        create(), host="127.0.0.1", port=8791, threads=6, max_request_body_size=24000000
    )
