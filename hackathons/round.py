"""Create local hackathon notes and keep numbered pre-result snapshots."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("PICASSO_ROUNDS", HERE.parent / "private" / "hackathons"))
FILES = sorted((HERE / "templates").glob("*.md"))
PRE = FILES[:-1]
FIELDS = {"03-holmes.md": "사용자 결정", "04-build.md": "기술 근거", "05-test.md": "도입 검토"}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def copy_once(source, destination):
    with destination.open("xb") as out:
        out.write(source.read_bytes())


def pending(path):
    if not path.is_file():
        return ["missing"]
    text = path.read_text(encoding="utf-8")
    lines = [line for line in text.splitlines() if re.match(r"^- \[[ xX]\] ", line)]
    template = (HERE / "templates" / path.name).read_text(encoding="utf-8")
    if len(lines) < template.count("- [ ] "):
        return ["missing checklist"]
    todo = [line for line in lines if not line.lower().startswith("- [x] ")]
    field = FIELDS.get(path.name)
    if field and (path.parent / ".workflow").is_file():
        prefix = field + " |"
        if not any(line.startswith(prefix) and line[len(prefix):].strip()
                   for line in text.splitlines()):
            todo.append("missing: " + field)
    return todo


def run(action, name):
    if not ROOT.is_absolute() or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
        raise SystemExit("Use an absolute root and a lowercase slug like 2027-example.")
    if [p.name[:2] for p in FILES] != [f"{i:02}" for i in range(1, 8)]:
        raise SystemExit("Missing or unexpected template.")
    folder = ROOT / name
    if action in ("new", "review"):
        if folder.exists():
            raise SystemExit("Already exists. Existing notes preserved.")
        folder.mkdir(parents=True)
        if action == "new":
            (folder / ".workflow").write_text("1.1\n", encoding="utf-8")
        for source in FILES if action == "new" else FILES[-1:]:
            copy_once(source, folder / source.name)
        if not (ROOT / "pilot.md").exists():
            copy_once(HERE / "pilot.md", ROOT / "pilot.md")
        print(folder)
        return
    if not folder.is_dir():
        raise SystemExit("Unknown round.")
    snapshots = folder / "snapshots"
    versions = sorted((int(p.name), p) for p in snapshots.glob("*") if p.name.isdigit())
    if action == "freeze":
        todo = [f"{p.name} {item}" for p in PRE for item in pending(folder / p.name)]
        if todo:
            raise SystemExit("Check first: " + ", ".join(todo))
        number = versions[-1][0] + 1 if versions else 1
        target = snapshots / f"{number:03}"
        target.mkdir(parents=True)
        for source in PRE:
            shutil.copyfile(folder / source.name, target / source.name)
        manifest = {p.name: digest(target / p.name) for p in PRE}
        (target / "sha256.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        print(target)
        return
    review_only = not versions and not any((folder / p.name).exists() for p in PRE)
    for source in FILES[-1:] if review_only else FILES:
        todo = pending(folder / source.name)
        print(source.name, "OPEN" if todo else "CHECKED", *todo)
    if versions:
        last = versions[-1][1]
        try:
            manifest = json.loads((last / "sha256.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise SystemExit("Missing or unreadable snapshot manifest.")
        if manifest != {p.name: digest(last / p.name) for p in PRE} or any(
            not (last / p.name).is_file() for p in PRE
        ):
            raise SystemExit("Snapshot damaged: " + last.name)
        changed = [p.name for p in PRE if digest(folder / p.name) != manifest[p.name]]
        print("Snapshot", last.name, "changed:" if changed else "matches", *changed)
    else:
        print("No snapshot.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["new", "status", "freeze", "review"])
    parser.add_argument("name")
    args = parser.parse_args()
    run(args.action, args.name)
