import json, sqlite3, os, uuid, datetime as dt, shutil, hashlib
from contextlib import contextmanager
from werkzeug.security import generate_password_hash
from engine import digest, parse, source_profile


def now():
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).isoformat(
        timespec="seconds"
    )


def dump(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def fail(msg):
    raise ValueError(msg)


@contextmanager
def db(path, write=False):
    c = sqlite3.connect(path, timeout=20)
    c.row_factory = sqlite3.Row
    try:
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield c
        c.commit()
    finally:
        c.close()


def one(c, q, *a):
    return c.execute(q, a).fetchone()


def log(c, user, action, bid=0, item="", **kw):
    c.execute(
        "insert into events(t,user,action,bid,item,details) values(?,?,?,?,?,?)",
        (now(), user, action, bid, item, dump(kw)),
    )


roles = ("admin", "buyer", "warehouse", "finance")


def account(c, name, role, pw, by):
    import re

    if (
        not re.fullmatch("[가-힣a-zA-Z0-9_-]{2,32}", name)
        or role not in roles
        or len(pw) < 12
        or len(pw) > 128
    ):
        fail("ID 2~32자, 유효한 역할과 비밀번호 12~128자 필요")
    prior = one(c, "select role from users where name=?", name)
    if prior and prior[0] == "admin" and role != "admin":
        fail("관리자 계정 고정")
    c.execute(
        "insert into users values(?,?,?) on conflict(name) do update set role=excluded.role,pw=excluded.pw",
        (name, role, generate_password_hash(pw)),
    )
    log(c, by, "계정 설정", account=name, old=prior[0] if prior else None, role=role)


def init(path, pw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with db(path, True) as c:
        for stmt in [
            "create table users(name text primary key,role text,pw text)",
            "create table policies(id integer primary key,box integer,author text,reviewer text,reason text)",
            "create table batches(id integer primary key,signature text unique,cut text,policy integer,user text,t text,meta text,totals text,excluded text,previous integer)",
            "create table originals(bid integer,kind text,data blob,primary key(bid,kind))",
            "create table items(bid integer,id text,body text,stage text,owner text,due text,revision integer,primary key(bid,id))",
            "create table events(seq integer primary key,t text,user text,action text,bid integer,item text,details text)",
            "create index audit on events(bid,item)",
            "insert into policies values(1,10,'MD-1','MD-1','합성 정책')",
        ]:
            c.execute(stmt)
        from continuity import setup_controls

        setup_controls(c)
        account(c, "admin", "admin", pw, "setup")


def inspect_db(path):
    if not path.is_file():
        fail("DB 없음")
    with db(path) as c:
        if one(c, "pragma integrity_check")[0] != "ok":
            fail("DB 무결성 오류")
        hashes = {}
        for t in ("users", "policies", "batches", "items", "originals", "events"):
            h = hashlib.sha256()
            count = 0
            for r in c.execute("select * from " + t + " order by rowid"):
                count += 1
                h.update(repr(tuple(r)).encode())
            hashes[t] = [count, h.hexdigest()]
        for t in ("comparisons", "guards", "layouts"):
            if one(c, "select 1 from sqlite_master where type='table' and name=?", t):
                h = hashlib.sha256()
                count = 0
                for r in c.execute("select * from " + t + " order by rowid"):
                    h.update(repr(tuple(r)).encode())
                    count += 1
                hashes[t] = [count, h.hexdigest()]
        from engine import summary

        for b in c.execute("select * from batches"):
            rows = [
                json.loads(x[0])
                for x in c.execute("select body from items where bid=?", (b["id"],))
            ]
            if summary(rows) != json.loads(b["totals"]):
                fail("합계 불일치")
            for k, m in json.loads(b["meta"]).items():
                if (
                    digest(
                        one(
                            c,
                            "select data from originals where bid=? and kind=?",
                            b["id"],
                            k,
                        )[0]
                    )
                    != m["sha256"]
                ):
                    fail("원장 불일치")
        return hashes


def backup(path):
    out = path.with_name(uuid.uuid4().hex + ".bak")
    with db(path) as c:
        dest = sqlite3.connect(out)
        try:
            c.backup(dest)
        finally:
            dest.close()
    return out, digest(out.read_bytes()), inspect_db(out)


def authenticated_restore(path, src, sha, password):
    """Authenticate against the live admin, or the verified backup on a clean installation."""
    from werkzeug.security import check_password_hash

    if src.suffix.lower() != ".bak" or not src.is_file() or src.is_symlink():
        fail("지정한 백업 파일을 확인하세요.")
    if digest(src.read_bytes()) != sha:
        fail("백업 지문 불일치")
    authority = path if path.exists() else src
    if authority.stat().st_size == 0:
        fail("빈 DB를 덮어쓸 수 없습니다.")
    with db(authority) as c:
        row = one(c, "select pw from users where name='admin' and role='admin'")
        if not row or not check_password_hash(row[0], password):
            raise PermissionError("관리자 인증 실패")
    return restore(path, src, sha)


def restore(path, src, sha):
    if digest(src.read_bytes()) != sha:
        fail("백업 지문 불일치")
    path.parent.mkdir(parents=True, exist_ok=True)
    if any(
        path.with_name(path.name + s).exists() for s in ("-wal", "-shm", "-journal")
    ):
        fail("실행 중인 DB 또는 복구할 저널이 있습니다. 서버 상태를 확인하세요.")
    temp = path.with_name(uuid.uuid4().hex + ".sqlite")
    try:
        shutil.copyfile(src, temp)
        if digest(temp.read_bytes()) != sha or inspect_db(temp) != inspect_db(src):
            fail("복원 검증 실패")
        with db(temp, True) as c:
            log(c, "admin", "오프라인 복원", sha=sha)
        inspect_db(temp)
        old = backup(path) if path.exists() else None
        os.replace(temp, path)
        return old
    finally:
        temp.unlink(missing_ok=True)


def source_meta(c, b):
    """Provide one view for the UI and XLSX without changing historical records."""
    meta = json.loads(b["meta"])
    for kind, m in meta.items():
        m.pop("qty", None)
        if "quantities" in m:
            continue
        # Never infer units from the mixed legacy scalar or a five-row preview.
        m["quantities"] = None
        original = one(
            c, "select data from originals where bid=? and kind=?", b["id"], kind
        )
        if original is None:
            continue
        try:
            data = original["data"]
            if digest(data) != m["sha256"]:
                continue
            rows, _ = parse(kind, m["file"], data, m["mapping"])
            if len(rows) != m["count"]:
                continue
            m.update(source_profile(rows, b["cut"]))
        except (ValueError, KeyError, TypeError):
            # An unreadable source is unknown, not zero.
            continue
    return meta


def load_items(c, bid, warehouse=None):
    sql = "select * from items where bid=?"
    args = [bid]
    if warehouse:
        sql += " and owner=?"
        args.append(warehouse)
    for r in c.execute(sql, args):
        x = json.loads(r["body"])
        x.update(
            stage=r["stage"], owner=r["owner"], due=r["due"], revision=r["revision"]
        )
        if warehouse:
            x = {
                s: x[s]
                for s in (
                    "id",
                    "key",
                    "item",
                    "stage",
                    "owner",
                    "due",
                    "revision",
                    "rows",
                )
            }
            x["rows"] = [v for v in x["rows"] if v["source"] == "receipts"]
        yield x


def review(c, b, user, role, p):
    bid = b["id"]
    item = p["id"]
    act = p["action"]
    r = one(c, "select * from items where bid=? and id=?", bid, item)
    if not r or role not in roles[1:] or (role == "warehouse" and user != r["owner"]):
        raise PermissionError
    x = json.loads(r["body"])
    stage = r["stage"]
    owner = r["owner"]
    due = r["due"]
    if (
        r["revision"] != p["revision"]
        or bid != one(c, "select max(id) from batches")[0]
    ):
        raise RuntimeError("새 버전이 있습니다. 새로고침 후 변경 이력을 확인하세요.")
    if one(
        c,
        "select 1 from guards where bid=? and item=? and status!=?",
        bid,
        item,
        "확인 완료",
    ):
        fail("원장 변경을 구매와 회계가 먼저 확인하세요.")
    reason = p["reason"].strip()
    proof = p.get("proof", "").strip()
    if not reason or max(len(reason), len(proof)) > 500:
        fail("사유 필수 · 각 500자 이내")
    if stage in ["종결", "이월"] or x["decision"] == "MATCH":
        fail("변경할 수 없는 행")
    if act == "배정" and role == "buyer" and stage != "검토 요청":
        from engine import day

        owner = p["owner"]
        due = day(p["due"])
        if not one(c, "select name from users where name=? and role!='admin'", owner):
            fail("담당 확인")
        after = "담당 확인"
    elif act == "회신" and role == "warehouse" and stage == "담당 확인":
        after = "회신 완료"
    elif (
        act == "검토 요청"
        and role == "buyer"
        and stage in ("담당 확인", "회신 완료", "반려")
    ):
        if not proof:
            fail("근거 전표번호 필요")
        if (
            one(c, "select role from users where name=?", owner)[0] == "warehouse"
            and stage == "담당 확인"
        ):
            fail("창고 회신 대기")
        after = act
    elif role == "finance" and act in ("반려", "종결") and stage == "검토 요청":
        if (
            user == b["user"]
            or user
            == one(
                c,
                "select user from events where bid=? and item=? and action='검토 요청' order by seq desc",
                bid,
                item,
            )[0]
        ):
            raise PermissionError
        if act == "종결" and (
            x["decision"] != "REVIEW" or "VAT_ERROR" in x["reasons"] or not proof
        ):
            fail(
                "근거가 있는 검토 차이만 종결 가능. 보류 및 세액 오류는 정정 재수입 필요"
            )
        after = act
    else:
        raise PermissionError
    c.execute(
        "update items set stage=?,owner=?,due=?,revision=revision+1 where bid=? and id=?",
        (after, owner, due, bid, item),
    )
    log(
        c,
        user,
        act,
        bid,
        item,
        before=stage,
        after=after,
        previousOwner=r["owner"],
        previousDue=r["due"],
        owner=owner,
        due=due,
        version=r["revision"] + 1,
        reason=reason,
        proof=proof,
    )
