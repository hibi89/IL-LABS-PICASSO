"""Portable MD009-07 exercise. Only run on a fixture created by this test.

The test generates synthetic accounts and two known public batches. Keep the
temporary test password, archive and manifest out of Git, even for this drill.
"""

import argparse
import io
import json
import platform
import shutil
import tempfile
from pathlib import Path
from openpyxl import load_workbook

from test_app import call, create, put, setup, upload
from test_acceptance import purchase, without_return
from test_units import cut, expected, from_meta, workbook_units, files
from store import authenticated_restore, db, inspect_db, digest


def runtime_id():
    root = Path(__file__).resolve().parents[1]
    files = [
        p
        for p in (root / "src").rglob("*")
        if p.suffix in {".py", ".html", ".js", ".css", ".svg"}
    ]
    files.append(root / "requirements.txt")
    return {
        p.relative_to(root).as_posix(): digest(p.read_bytes().replace(b"\r\n", b"\n"))
        for p in sorted(files)
    }


def login(app, name, password):
    client = app.test_client()
    assert call(client, "login", name=name, password=password).status_code == 200
    return client


def make_fixture(folder, secret):
    folder.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "origin.sqlite"
        password = setup(p)
        app = create(p)
        b = login(app, "buy", password)
        a = login(app, "admin", password)
        args = {"profile": "월말 양식"}
        preview = upload(b, files(), **args).json
        resp = upload(
            b,
            files(),
            op="import",
            confirmed="yes",
            previous="0",
            signature=preview["signature"],
            **args,
        )
        assert resp.status_code == 200 and resp.json["id"] == 1
        assert put(b, without_return()).json["id"] == 2
        r = purchase(call(b, "view", bid=2).json)
        assert (
            call(
                b,
                "control",
                bid=2,
                id=r["id"],
                revision=0,
                action="요청",
                reason="반품 확인",
                proof="취소전표",
            ).status_code
            == 200
        )
        result = call(a, "backup")
        assert result.status_code == 200
        (src,) = p.parent.glob("*.bak")
        sha = digest(src.read_bytes())
        counts = inspect_db(src)
        assert counts["layouts"][0] == 1 and counts["guards"][0] == 1
        assert sha in result.get_data(as_text=True)
        shutil.copyfile(src, folder / "synthetic.bak")
        (folder / "manifest.json").write_text(
            json.dumps(dict(runtime=runtime_id(), tables=counts, digest=sha)),
            encoding="utf-8",
        )
        with secret.open("x", encoding="ascii") as f:
            f.write(password)
        print("PREPARED public data only", {k: v[0] for k, v in counts.items()})


def verify(folder, secret):
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    assert runtime_id() == manifest["runtime"], "Different source files"
    password = secret.read_text(encoding="ascii").strip()
    sha = manifest["digest"]
    source = folder / "synthetic.bak"
    assert digest(source.read_bytes()) == sha
    with tempfile.TemporaryDirectory() as tmp:
        local = Path(tmp) / "private"
        local.mkdir()
        target = local / "desk.sqlite"
        copied = local / "synthetic.bak"
        shutil.copyfile(source, copied)
        counts = inspect_db(copied)
        assert counts == manifest["tables"]
        altered = local / "corrupt.bak"
        altered.write_bytes(copied.read_bytes()[:-1])
        for src, key, pw, exc in (
            (copied, sha, "wrong", PermissionError),
            (copied, "0" * 64, password, ValueError),
            (altered, sha, password, ValueError),
        ):
            try:
                authenticated_restore(target, src, key, pw)
            except exc:
                assert not target.exists()
            else:
                raise AssertionError("Expected restore rejection")
        assert authenticated_restore(target, copied, sha, password) is None
        after = inspect_db(target)
        assert set(after) == set(counts) and len(counts) == 9
        for name in counts:
            if name != "events":
                assert counts[name] == after[name], name
        with db(target) as c, db(copied) as old:

            def events(conn):
                return [
                    tuple(r) for r in conn.execute("select * from events order by seq")
                ]

            history = events(c)
            assert events(old) == history[:-1] and history[-1][3] == "오프라인 복원"
            assert sha in history[-1][-1]
        print(
            "PASS digest, rejected wrong password, wrong digest, truncation, 8 unchanged tables and events +1",
            {k: v[0] for k, v in after.items()},
        )
        app = create(target)
        for user, role in (
            ("admin", "admin"),
            ("stock", "warehouse"),
            ("buy", "buyer"),
            ("other", "buyer"),
            ("fin", "finance"),
        ):
            c = login(app, user, password)
            assert call(c, "state").json["role"] == role
            if user != "admin":
                assert call(c, "backup").status_code == 403
            if user == "stock":
                assert call(c, "view", bid=2).status_code == 403
                continue
            if user == "admin":
                continue
            for bid, fs, net in ((1, files(), 110801), (2, without_return(), -9199)):
                v = call(c, "view", bid=bid).json
                assert v["total"]["net"] == net
                assert from_meta(v["meta"]) == expected(fs, cut)
                if bid == 2:
                    assert purchase(v)["stage"] == "확인 요청"
                res = call(c, "export", bid=bid, version=v["version"])
                if user != "fin":
                    assert res.status_code == 403
                    continue
                assert res.status_code == 200
                book = load_workbook(io.BytesIO(res.data))
                assert len(book.sheetnames) == 5 and book["판정"].max_row == 26
                assert sum(x[2] or 0 for x in list(book["판정"].values)[1:]) == net
                assert workbook_units(book) == expected(fs, cut)
        assert digest(source.read_bytes()) == sha and digest(copied.read_bytes()) == sha
        print(
            "PASS 5 accounts, restricted views/exports/backup, pending request, finance 2 workbooks with 5 sheets, 25 rows, totals +110801 / -9199, source units"
        )
        restarted = create(target)
        stale = restarted.test_client()
        stale.set_cookie("session", c.get_cookie("session").value)
        assert call(stale, "state").status_code == 401
        assert (
            purchase(call(login(restarted, "fin", password), "view", bid=2).json)[
                "stage"
            ]
            == "확인 요청"
        )
        print("PASS new application rejects previous session and reloads saved review")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("create", "verify"))
    parser.add_argument("folder", type=Path)
    parser.add_argument("secret", type=Path)
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Run with assertions enabled.")
    if args.secret.resolve().is_relative_to(args.folder.resolve()):
        raise SystemExit("Keep test credentials separate.")
    print(platform.platform(), platform.python_version())
    (make_fixture if args.mode == "create" else verify)(args.folder, args.secret)
