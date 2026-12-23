"""Repackage the verified per-user 1.1.0 build for machines with the x64 VC runtime."""
from pathlib import Path
import sys,shutil,hashlib,json,zipfile,subprocess
import msi
image,kit,screen,out=map(Path,sys.argv[1:])
assert not out.exists()
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert digest(kit/'RuleLens-1.1.0-x64.msi')=='45c1d89d70fc380092abd3aecf294b7ab66055b82504c226a5c850aef64c4ae6'
assert digest(image/'RuleLens.exe')=='d8ce958bc8e2e3e23871ee98f40ae5df0243601e97e691ecdec91453216ee2ad'
tree=out/'program';media=out/'media'
skip=lambda name:name.lower() in ('ucrtbase.dll','vcruntime140.dll') or name.lower().startswith(('api-ms-win-core-','api-ms-win-crt-'))
shutil.copytree(image,tree,ignore=lambda path,names:[n for n in names if skip(n)])
shutil.copytree(kit,media,ignore=shutil.ignore_patterns('*.msi'))
pre='Windows 11 Pro x64와 Microsoft Visual C++ v14 x64 런타임이 필요합니다. 설치 전 조직 관리자가 최신 지원 버전과 기존 설치 여부를 확인하세요. 런타임이 없다면 Microsoft 공식 배포처를 통해 준비하세요. 개별 DLL을 내려받지 마세요. 이전 시험판과 중복 설치하지 마세요.'
(media/'START.txt').write_text(pre+'\n\n'+(kit/'START.txt').read_text(encoding='utf-8-sig').replace('R2는','R4는').replace('앱 내부에는 기본 안내가 있습니다.','앱 내부에도 같은 설명서가 있습니다.'),encoding='utf-8-sig')
subprocess.run([sys.executable,Path(__file__).with_name('field_guide.py'),screen,out/'illustrated.html'],check=True)
html=(out/'illustrated.html').read_text(encoding='utf8').replace('<h2 id="install">','<aside>'+pre+'</aside><h2 id="install">')
for path in (tree,media):
 (path/'Guide.html').write_text(html,encoding='utf8')
 with (path/'Notices/SOURCES.txt').open('a',encoding='utf8') as f:f.write('\nR4 uses Windows system UCRT and separately installed Microsoft VC++ v14 x64. No Microsoft runtime DLL package included.\n')
msi.PRODUCT='{62F473EA-282A-4DC1-A65B-50EDA95E3A0F}'
msi.make_msi(tree,media/'RuleLens-1.1.0-x64.msi')
files=sorted(p for p in media.rglob('*') if p.is_file() and p.name!='SHA256.txt')
(media/'SHA256.txt').write_text(''.join(digest(p)+'  '+p.relative_to(media).as_posix()+'\n' for p in files),encoding='utf8')
with zipfile.ZipFile(out/'Delivery.zip','x',8) as z:
 for f in files+[media/'SHA256.txt']:z.write(f,f.relative_to(media).as_posix())
manifest={p.relative_to(tree).as_posix():digest(p) for p in tree.rglob('*') if p.is_file()}
assert not any(skip(Path(n).name) for n in manifest)
(out/'installed.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
print(len(manifest),digest(media/'RuleLens-1.1.0-x64.msi'))
