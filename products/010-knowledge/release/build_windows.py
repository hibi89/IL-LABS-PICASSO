"""Offline customer release build. Use an isolated Windows x64 Python 3.11 build environment."""
import argparse
from hashlib import sha256
from importlib.metadata import distributions
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

RELEASE=Path(__file__).resolve().parent
ROOT=RELEASE.parent


def checksum(path):
    return sha256(path.read_bytes()).hexdigest()


def payload(work, icon):
    target=work/"dist"/"RuleLens"
    if target.exists():
        raise FileExistsError(target)
    work.mkdir(parents=True,exist_ok=True)
    env=dict(os.environ, PYINSTALLER_CONFIG_DIR=str(work/"cache"))
    subprocess.run([
        sys.executable,"-B","-m","PyInstaller","--onedir","--windowed","--noupx",
        "--name","RuleLens","--icon",str(icon),"--paths",str(ROOT),
        "--add-data",str(icon)+";.","--add-data",str(ROOT/"src"/"static")+";src/static",
        "--distpath",str(work/"dist"),"--workpath",str(work/"build"),"--specpath",str(work/"spec"),
        "--exclude-module","unittest","--exclude-module","pydoc",
        "--log-level","WARN",str(RELEASE/"desktop.py")
    ],check=True,cwd=ROOT,env=env)
    print("Payload",checksum(target/"RuleLens.exe"),flush=True)


def notices(target):
    target.mkdir(parents=True, exist_ok=True)
    items=[]
    for d in sorted(distributions(),key=lambda it:it.name.lower()):
        tag=d.name+"-"+d.version
        files=[p for p in d.files if ".dist-info/" in str(p)
               and any(k in p.name.lower() for k in ("license","copying","notice"))]
        if not files:
            raise RuntimeError("review licensing for "+tag)
        for file in files:
            shutil.copyfile(file.locate(),target/(tag+"-"+file.name+".txt"))
        items.append(tag)
    base=Path(sys.base_prefix)
    shutil.copyfile(base/"LICENSE.txt",target/"Python.txt")
    shutil.copyfile(base/"tcl/tk8.6/license.terms",target/"Tk.txt")
    shutil.copyfile(ROOT/"src/static/OFL.txt",target/"Pretendard.txt")
    for document in (RELEASE/"notices").glob("*.txt"):
        shutil.copyfile(document, target/document.name)
    (target/"COMPONENTS.txt").write_text("RuleLens 1.1.0 | IL LABS\nPython "+sys.version.split()[0]+
        " | Tcl/Tk 8.6 | SQLite | Pretendard Variable\nBuild and runtime packages\n"+"\n".join(items)+"\n",encoding="utf-8")


def package(work, out):
    from msi import make_msi
    if out.exists():
        raise FileExistsError(out)
    target=work/"dist"/"RuleLens"
    assert (target/"RuleLens.exe").is_file()
    out.mkdir(parents=True)
    media=out/"media"
    media.mkdir()
    shutil.copyfile(RELEASE/"Guide.html",target/"Guide.html")
    notices(target/"Notices")
    for p in target.rglob("*"):
        if p.is_file() and (p.suffix.lower() in {".py",".sqlite",".sqlite3",".db",".rbl",".rrl",".log",".env"} or p.is_symlink()):
            raise RuntimeError("unexpected payload file "+p.name)
    manifest={p.relative_to(target).as_posix():checksum(p) for p in sorted(target.rglob("*")) if p.is_file()}
    (out/"installed.json").write_text(json.dumps(manifest,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    setup=media/"RuleLens-1.1.0-x64.msi"
    make_msi(target,setup)
    shutil.copyfile(RELEASE/"Guide.html",media/"Guide.html")
    shutil.copyfile(RELEASE/"START.txt",media/"START.txt")
    shutil.copytree(target/"Notices",media/"Notices")
    for name in ("clauses.csv","links.csv","terms.csv"):
        for folder in ("Templates","Example"):
            (media/folder).mkdir(exist_ok=True)
        src=ROOT/"tests"/"public"/name
        head=src.read_text(encoding="utf-8-sig").splitlines()[0]
        (media/"Templates"/name).write_text(head+"\n",encoding="utf-8-sig")
        shutil.copyfile(src,media/"Example"/name)
    files=sorted(p for p in media.rglob("*") if p.is_file())
    (media/"SHA256.txt").write_text("".join(f"{checksum(p)}  {p.relative_to(media).as_posix()}\n" for p in files),encoding="utf-8")
    with ZipFile(out/"Delivery.zip","x",compression=ZIP_DEFLATED) as z:
        for file in files+[media/"SHA256.txt"]:
            z.write(file,file.relative_to(media).as_posix())
    print("MSI",checksum(setup),"files",len(manifest),"ZIP",checksum(out/"Delivery.zip"))


if __name__=="__main__":
    if os.name!="nt" or sys.version_info[:2]!=(3,11) or sys.maxsize<2**32:
        raise SystemExit("Use Windows x64 Python 3.11")
    p=argparse.ArgumentParser()
    p.add_argument("stage",choices=["payload","package"])
    p.add_argument("--work",type=Path,required=True)
    p.add_argument("--icon",type=Path)
    p.add_argument("--out",type=Path)
    a=p.parse_args()
    if a.stage=="payload" and a.icon:
        payload(a.work.resolve(),a.icon.resolve())
    elif a.stage=="package" and a.out:
        package(a.work.resolve(),a.out.resolve())
    else:
        p.error("--icon required for payload, --out required for package")
