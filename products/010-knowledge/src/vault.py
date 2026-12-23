"""Single-seat persistent store. Authenticated objects, one publication transaction."""
import contextlib
import ctypes
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import sqlite3
import threading
import zlib

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .contract import Fault, canonical, sha, pack, unpack, now

SCHEMA = 1
OBJECTS = ("edition", "source", "request", "record", "audit", "access")
UNHEALTHY = "자료 무결성을 확인할 수 없습니다. 검증이 끝날 때까지 사용을 중지하고 운영자에게 복원을 요청하세요."
MAX_RESTORE = 384 * 1024 * 1024


def corrupt():
    return Fault("INTEGRITY", UNHEALTHY, 409)


def require(value):
    if not value:
        raise corrupt()


def identifier():
    return secrets.token_hex(12)


def password_hash(password, salt=None):
    if not isinstance(password, str) or not (12 <= len(password) <= 128) or not password.strip():
        raise Fault("FORMAT", "개인별 암호는 12~128자로 설정하세요.", 422)
    salt = salt or pack(secrets.token_bytes(16))
    return {"salt": salt, "derived": pack(hashlib.scrypt(password.encode("utf-8"), salt=unpack(salt),
                                                        n=2**15, r=8, p=3, maxmem=64 * 1024 * 1024))}


def authentic(password, stored):
    good_format = isinstance(password, str) and 12 <= len(password) <= 128 and password.strip()
    candidate = password if good_format else "invalid-input" * 2
    v = password_hash(candidate, stored["salt"] if stored else None)
    return bool(stored and good_format and hmac.compare_digest(v["derived"], stored["derived"]))


def win_protect(raw, opening):
    """DPAPI CurrentUser. No recovery keys or readable content in the key file."""
    class Blob(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint32), ("data", ctypes.c_void_p)]
    buf = ctypes.create_string_buffer(raw)
    inp = Blob(len(raw), ctypes.cast(buf, ctypes.c_void_p))
    out = Blob()
    crypt = ctypes.windll.crypt32
    call = crypt.CryptUnprotectData if opening else crypt.CryptProtectData
    if not call(ctypes.byref(inp), None, None, None, None, 1, ctypes.byref(out)):
        raise corrupt()
    try:
        return ctypes.string_at(out.data, out.size)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(out.data))


def local_key(folder):
    fp = folder / "device.dat"
    if fp.exists():
        # A lost database must not silently turn an installed device into a new organisation.
        dbfile = folder / "rules.db"
        require(dbfile.is_file() and dbfile.stat().st_size > 0)
    else:
        require(not (folder / "rules.db").exists())
        key = secrets.token_bytes(32)
        data = win_protect(key, False) if os.name == "nt" else key
        with fp.open("xb") as f:
            if os.name != "nt":
                os.chmod(fp, 0o600)
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
    if fp.is_symlink() or (os.name != "nt" and fp.stat().st_mode & 0o077):
        raise corrupt()
    raw = fp.read_bytes()
    device = win_protect(raw, True) if os.name == "nt" else raw
    require(len(device) == 32)
    return device


def seal(key, tag, plain):
    iv = secrets.token_bytes(12)
    return iv + AESGCM(key).encrypt(iv, plain, tag)


def open_sealed(key, tag, cipher):
    try:
        return AESGCM(key).decrypt(cipher[:12], cipher[12:], tag)
    except (InvalidTag, ValueError, TypeError):
        raise corrupt() from None


def portable_key(code):
    if not isinstance(code, str):
        raise Fault("KEY", "복구키가 맞지 않습니다.", 403)
    try:
        raw = bytes.fromhex(code.strip().replace("-", ""))
    except ValueError:
        raw = b""
    if len(raw) != 32:
        raise Fault("KEY", "복구키가 맞지 않습니다.", 403)
    return raw


def portable_pack(key, kind, body):
    header = ("RuleLens/1/" + kind + "\n").encode()
    return header + seal(key, header, zlib.compress(canonical(body), 4))


def portable_open(key, kind, data):
    header = ("RuleLens/1/" + kind + "\n").encode()
    try:
        if not data.startswith(header):
            raise corrupt()
        compressed = open_sealed(key, header, data[len(header):])
        z = zlib.decompressobj()
        content = z.decompress(compressed, MAX_RESTORE)
        require(z.eof and not z.unused_data)
        obj = json.loads(content)
        require(obj["schema"] == SCHEMA and obj["kind"] == kind)
        return obj
    except (ValueError, Fault, KeyError, TypeError, zlib.error):
        raise Fault("BACKUP", "형식·지문·복구키 검증에 실패했습니다. 실제 원본과 매체를 확인하세요.", 422) from None


class Unit:
    def __init__(self, vault, connection):
        self.store, self.db = vault, connection
        self.books = {}  # one transaction sees a consistent read of each immutable edition
        self.s = self.get("system", "state", required=False)
        self.original_state = sha(self.s)
        if self.s:
            require(self.s["schema"] == SCHEMA)
        elif self.db.execute("SELECT 1 FROM objects LIMIT 1").fetchone():
            raise corrupt()

    def flush(self):
        if self.s and self.original_state != sha(self.s):
            self.put("system", "state", self.s, replace=True)

    def aad(self, kind, key):
        return canonical(["RuleLens", SCHEMA, kind, key])

    def raw(self, kind, key):
        row = self.db.execute("SELECT body FROM objects WHERE kind=? AND k=?", (kind, key)).fetchone()
        return row[0] if row else None

    def decode(self, kind, key, body):
        return json.loads(open_sealed(self.store.key, self.aad(kind, key), body))

    def get(self, kind, key, required=True):
        body = self.raw(kind, key)
        if body is None:
            if required:
                raise corrupt()
            return None
        return self.decode(kind, key, body)

    def put(self, kind, key, value, replace=False):
        if kind in ("source","edition"):
            self.books.pop(key, None)
        body = seal(self.store.key, self.aad(kind, key), canonical(value))
        sql = ("INSERT OR REPLACE" if replace else "INSERT") + " INTO objects(kind,k,body) VALUES (?,?,?)"
        self.db.execute(sql, (kind, key, body))

    def all(self, kind, reverse=False, limit=-1):
        query = ("SELECT k,body FROM objects WHERE kind=? ORDER BY rowid " +
                 ("DESC" if reverse else "ASC") + " LIMIT ?")
        for key, body in self.db.execute(query, (kind, limit)):
            yield key, self.decode(kind, key, body)

    def log(self, action, uid, obj=""):
        self.s["events"] += 1
        seq = self.s["events"]
        event = dict(seq=seq, action=action, actor=uid, at=now(), obj=obj, previous=self.s["chain"])
        self.put("audit", str(seq), event)
        self.s["chain"] = sha(event)

    def mark(self, policy=False):
        self.s["revision"] += 1
        if policy:
            self.s["epoch"] += 1
            self.s["access_id"] = identifier()
            self.s["roster_at"] = ""

    def book(self, sid=None, verify=False):
        sid = sid or self.s["active"]
        if not sid:
            return None
        if not verify and sid in self.books:
            return self.books[sid]
        entry, source = self.raw("edition", sid), self.raw("source", sid)
        require(entry and source)
        cache_key = (sid, sha(entry), sha(source))
        pair = self.store.cache.get(cache_key)
        if pair and not verify:
            self.books[sid] = pair
            return pair
        book = self.decode("edition", sid, entry)
        fs = self.decode("source", sid, source)
        require(book["approval"]["id"] == sid and book["approval"]["org"] == self.s["org"])
        require(book["hashes"] == {k: sha(unpack(v)) for k, v in fs.items()})
        require(book["approval"]["digest"] == sha({k: v for k, v in book.items() if k != "approval"}))
        require(book["approval"]["author"] != book["approval"]["reviewer"])
        if verify:
            from .contract import parse, notices
            rebuilt = parse({k: unpack(v) for k, v in fs.items()}, self.s["groups"])
            notice_map = {str(e["record"]): e["notice"] for e in book["edges"] if "notice" in e}
            notices(rebuilt, notice_map, book["manual"])
            require(sha(rebuilt) == book["approval"]["digest"])
        if len(self.store.cache) >= 3:
            self.store.cache.pop(next(iter(self.store.cache)))
        self.store.cache[cache_key] = self.books[sid] = book
        return book

    def manifest(self):
        """Re-parse every approved source, check reference sets and chained events."""
        from .contract import fingerprint
        items, identities = [], {}
        for sid, b in self.all("edition"):
            book = self.book(sid, verify=True)
            for i, row in book["rows"].items():
                require(identities.setdefault(i, fingerprint(row)) == fingerprint(row))
            items.append(dict(id=sid, digest=book["approval"]["digest"],
                              approval=sha(book["approval"]), hashes=book["hashes"],
                              rows=len(book["rows"]), lineage=len({(r["doc"], r["lineage"]) for r in book["rows"].values()}),
                              versions=len({(r["doc"], r["version"]) for r in book["rows"].values()}),
                              locations=sha([[r["locator"], r["record"]] for r in book["rows"].values()])))
        require(len(items) == self.s["editions"] and
                (not items or self.s["active"] == items[-1]["id"]) and self.s["seen"] == identities)
        require(sum(1 for _ in self.all("source")) == len(items))
        records = []
        for rid, rec in self.all("record"):
            verify_record(self, rid, rec)
            records.append([rid, sha(rec)])
        require(len(records) == self.s["records"])
        link, count = "", 0
        for key, event in self.all("audit"):
            count += 1
            require(key == str(count) and event["seq"] == count and event["previous"] == link)
            link = sha(event)
        require(count == self.s["events"] and link == self.s["chain"])
        return dict(editions=items, records=len(records), record_signature=sha(records), events=count, chain=link,
                    state=sha(self.s), objects={k: sha(list(self.all(k))) for k in ("access", "request")})


def verify_record(unit, rid, rec):
    book = unit.book(rec["sid"])
    require(rec["id"] == rid and rec["org"] == unit.s["org"] and rec["result"]["approval"] == book["approval"])
    result = rec["result"]
    require(rec["seal"] == sha({k: v for k, v in rec.items() if k != "seal"}))
    for r in result["before"] + result["after"]:
        require(book["rows"].get(r["id"]) == r)
    for link in result["links"]:
        require(link in book["edges"])
    for reuse in result.get("reuse", []):
        require(book["rows"].get(reuse["row"]["id"]) == reuse["row"] and reuse["edge"] in book["edges"])
    return book


class Vault:
    def __init__(self, home):
        folder = Path(home).expanduser().absolute()
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        if folder.is_symlink() or (folder / "rules.db").is_symlink():
            raise Fault("STORAGE", "데이터 폴더는 로컬 일반 경로로 지정하세요.", 409)
        if not (folder / "device.dat").exists() and any(p.name != "seat.lock" for p in folder.iterdir()):
            raise Fault("STORAGE", "비어 있는 전용 데이터 경로가 필요합니다.", 409)
        if os.name != "nt":
            os.chmod(folder, 0o700)
        self.home = folder
        self.path = folder / "rules.db"
        self.key = local_key(folder)
        self.mutex = threading.RLock()
        self.cache = {}
        with self.session(create=True):
            pass

    @contextlib.contextmanager
    def session(self, create=False):
        with self.mutex:
            if not create and not self.path.is_file():
                raise corrupt()
            conn = sqlite3.connect(self.path, timeout=0.9, isolation_level=None)
            try:
                conn.execute("PRAGMA synchronous=FULL")
                conn.execute("PRAGMA secure_delete=ON")
                conn.execute("PRAGMA temp_store=MEMORY")
                conn.execute("PRAGMA trusted_schema=OFF")
                conn.execute("BEGIN IMMEDIATE")
                if create:
                    conn.execute("CREATE TABLE IF NOT EXISTS objects(kind TEXT NOT NULL,k TEXT NOT NULL,"
                                 "body BLOB NOT NULL,PRIMARY KEY(kind,k))")
                tx = Unit(self, conn)
                yield tx
                tx.flush()
                conn.commit()
            except BaseException:
                conn.rollback()
                raise
            finally:
                conn.close()
