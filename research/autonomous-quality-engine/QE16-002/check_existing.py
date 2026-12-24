from pathlib import Path
import tempfile, shutil, sys, subprocess, hashlib, os
root=Path.cwd()
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def shell(python, *args, where):
    subprocess.run([str(python),'-B',*args],check=True,cwd=where)
with tempfile.TemporaryDirectory(dir=root) as folder:
    tmp=Path(folder)
    for product in ('md-now','pilot-now'):
        src,=(root/'source'/product/'products').iterdir()
        before={p:sha(p) for p in src.rglob('*') if p.is_file()}
        stage=tmp/src.name
        for k in ('src','tests'):
            shutil.copytree(src/k,stage/k)
        golden=root/'grader'/src.name
        if product=='md-now':
            shutil.copy2(golden/'public/expected.csv',stage/'tests/public/expected.csv')
            shell(sys.executable,'-m','unittest','discover','-s','tests','-p','test_rules.py','-v',where=stage)
        else:
            exe=root/'env/Scripts/python.exe'
            shell(exe,'-m','src.accept','--input','tests/public','--output','../observed',where=stage)
            shutil.copy2(golden/'public/expected.csv',stage/'tests/public/expected.csv')
            shell(exe,str(golden/'score.py'),'tests/public','../observed/results.json',where=stage)
        assert before=={p:sha(p) for p in src.rglob('*') if p.is_file()}
        print(product,'source unchanged',len(before))
