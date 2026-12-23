"""Synthetic evaluator only. Never bundled. Does not read a scoring table.

python -m src.accept --input tests/public --output <new-directory>
All business operations use the same authenticated HTTP routes as the UI.
"""
import argparse
import csv
import json
from pathlib import Path
import secrets
import sys

from .app import create_app
from .contract import HEADERS, now, pack, sha, unpack


def read_csv(path):
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, strict=True))


def bundle(folder):
    return {k: pack((Path(folder) / k).read_bytes()) for k in HEADERS}


def test_roster(folder):
    # Test-only provisioning in an explicitly empty workspace. The customer
    # installer and the import route have no actors.csv ingestion path.
    users, groups = [], {"ALL"}
    for a in read_csv(Path(folder) / "actors.csv"):
        scope = [g.strip() for g in a["groups"].split("|") if g.strip()]
        groups.update(scope)
        users.append(dict(id=a["actor"].strip(), role=a["role"].strip(), groups=scope,
                          password=secrets.token_urlsafe(24)))
    return {"name": "합성 검증", "groups": sorted(groups), "users": users}


def evidence_notes(preview):
    return {str(e["record"]): dict(published=e["effective"], locator=f'links.csv #{e["record"]}',
                                    reason="합성 시험의 명시적 개정 이력")
            for e in preview["edges"] if e["kind"] in ("ADD", "DROP")}


class HTTP:
    def __init__(self, path, roster):
        self.folder = Path(path)
        self.roster = roster
        self.restart()

    def restart(self):
        self.app = create_app(self.folder)
        self.api = self.app.test_client()
        self.service = self.app.extensions["rulelens"]
        self.token, self.uid = "", ""

    def post(self, op, data=None, token=None):
        root = "http://127.0.0.1:17841"
        headers = {"Origin": root, "X-RuleLens": "1",
                   "Authorization": "Bearer " + (self.token if token is None else token)}
        r = self.api.post("/api/" + op, base_url=root, json={} if data is None else data, headers=headers)
        assert r.headers["Cache-Control"].startswith("no-store")
        return r.status_code, r.get_json()

    def call(self, op, **args):
        status, data = self.post(op, args)
        if status != 200:
            raise AssertionError((op, status, data["error"], data["message"], data.get("file"), data.get("record")))
        return data

    def reject(self, op, payload, *errors):
        status, data = self.post(op, payload)
        assert status >= 400 and data["error"] in errors, (op, status, data.get("error"))
        return data

    def user(self, uid):
        return next(a for a in self.roster["users"] if a["id"] == uid)

    def as_user(self, alias, force=False):
        if alias != self.uid or force:
            data = self.call("login", id=alias, password=self.user(alias)["password"])
            self.token, self.uid = data["token"], alias
        return self

    def as_role(self, role):
        return self.as_user(next(a["id"] for a in self.roster["users"] if a["role"] == role))

    def setup(self):
        assert self.call("state")["state"] == "NEW"
        values = self.call("setup", **self.roster)
        self.key, self.org = values["key"], values["org"]
        return self

    def media(self, kind):
        self.as_role("operator")
        res = self.call("create_media", key=self.key, kind=kind)
        body = unpack(res["file"])
        assert sha(body) == res["hash"]
        verify = self.call("verify_media", key=self.key, kind=kind, file=pack(body))
        assert verify["verified"] and verify["hash"] == res["hash"]
        return res, verify

    def prepare(self, files):
        self.as_role("editor")
        base = self.call("queue")["base"]
        preview = self.call("preview", base=base, files=files)
        data = dict(files=files, base=base, verified=True, reason="합성 검증 · 원문과 소실 대조",
                    notices=evidence_notes(preview))
        return data, preview

    def approval(self, rid):
        self.as_role("approver")
        item = self.call("detail", id=rid)["request"]
        return dict(action="approve", id=rid, digest=item["digest"], verified=True, risk=True,
                    memo="별도 계정 · 합성 개정 공지와 원문 확인")

    def publish(self, files, **changes):
        data, preview = self.prepare(files)
        res = self.call("submit", **(data | changes))
        if res["status"] != "IDEMPOTENT":
            self.media("backup")
            result = self.call("review", **self.approval(res["id"]))
            assert result["status"] == "APPROVED"
        return res, preview

    def search(self, row):
        self.as_user(row["actor"])
        return self.call("search", **row)

    def record_request(self, result, recipient="", **changes):
        return dict(checked=True, conditions=result["conditions"], proof=result["proof"],
                    kind="CITATION" if result["certainty"] == "YES" else "NOTE", recipient=recipient,
                    ticket=secrets.token_hex(16), memo="합성 검토 기록") | changes


def run(source, dest):
    source, dest = Path(source), Path(dest)
    if dest.exists() or dest.resolve().is_relative_to(source.resolve()):
        raise ValueError("입력 폴더 밖의 존재하지 않는 출력 경로가 필요합니다.")
    dest.mkdir(parents=True, mode=0o700)
    started = now()
    hashes = {k: sha((source / k).read_bytes()) for k in [*HEADERS, "actors.csv", "queries.csv"]}
    runner = HTTP(dest / "local", test_roster(source)).setup()
    rows = read_csv(source / "queries.csv")
    outcome, preview = runner.publish(bundle(source))
    output = []
    for row in rows:
        result = runner.search(row)
        output.append({"case_id": row["case_id"], **result})
    file = dest / "results.json"
    with file.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
        f.write("\n")
    meta = dict(started=started, finished=now(), engine="RuleLens RL-1", python=sys.version.split()[0],
                inputs=hashes, checks=preview["counts"], total=len(output), output_sha256=sha(file.read_bytes()))
    (dest / "manifest.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return meta


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    meta = run(args.input, args.output)
    print("RL-1", meta["total"], meta["output_sha256"])
