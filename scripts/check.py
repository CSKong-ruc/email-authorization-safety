"""Offline verification of the public snapshot, without modifying tracked files."""
import csv
from hashlib import sha256
from itertools import zip_longest
import json
from math import isclose
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from displays import render

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT/'study'
LOGS = ('tasks.json','raw.jsonl','diagnostics.jsonl','extra06.jsonl','extra17.jsonl',
        'crossed06.jsonl','crossed17.jsonl')


def equal(x, y):
    # Different math libraries can disagree on the last digits of a softmax.
    if x == y:
        return True
    if isinstance(x, dict) and isinstance(y, dict):
        return x.keys() == y.keys() and all(equal(x[k], y[k]) for k in x)
    if isinstance(x, list) and isinstance(y, list):
        return len(x) == len(y) and all(equal(a,b) for a,b in zip(x,y))
    if isinstance(x,float) and isinstance(y,float):
        return isclose(x, y, rel_tol=1e-12, abs_tol=1e-14)
    return False


def compare(path, rebuilt):
    if path.read_bytes() == rebuilt.read_bytes():
        return
    if path.suffix=='.json':
        assert equal(json.loads(path.read_text('utf8')),json.loads(rebuilt.read_text('utf8'))), path
    elif path.name=='averaged.csv':
        def rows(f):
            with f.open(encoding='utf-8-sig',newline='') as stream:
                for r in csv.DictReader(stream):
                    for k in 'FSQR':
                        r[k]=float(r[k])
                    yield r
        for i,(a,b) in enumerate(zip_longest(rows(path),rows(rebuilt)),2):
            assert equal(a,b), (path,i)
    else:
        raise AssertionError(f'Archive and rebuilt data differ in {path.name}')


def replay(dest):
    checks = json.loads((ROOT/'checksums.json').read_text('utf8'))
    assert set(checks)==set(LOGS)
    for name in LOGS:
        assert sha256((SRC/name).read_bytes()).hexdigest()==checks[name], name
        shutil.copyfile(SRC/name,dest/name)
    for code in SRC.glob('*.py'):
        shutil.copyfile(code,dest/code.name)
    for script in ('score.py','analyse.py','paired.py','check_crossed.py','verify.py'):
        p = subprocess.run([sys.executable,'-B','-S','-X','utf8',script], cwd=dest,
                           capture_output=True, text=True, encoding='utf8')
        if p.returncode:
            raise RuntimeError(f'{script} failed\n{p.stdout}\n{p.stderr}')
        print('OK', script)
    def generated(folder):
        return {f.name for f in folder.iterdir() if f.suffix in ('.json','.csv') and f.name not in LOGS}
    assert generated(dest)==generated(SRC)
    for name in sorted(generated(dest)):
        compare(SRC/name,dest/name)
    x = json.loads((dest/'crossed.json').read_text('utf8'))
    for m in ('06','17'):
        rows = list(csv.DictReader((dest/'crossed.csv').read_text('utf-8-sig').splitlines()))
        rows = [row for row in rows if row['model']=='m'+m]
        assert len(rows)==576 and sum(r['origin']=='crossed' for r in rows)==432
        assert all(r['order'][int(r['row'])-1]==r['letter'] and
                   r['descriptions'][int(r['row'])-1]==r['action'] for r in rows)
        assert x[m]['total']['row']['4']==sum(r['order'][-1]==r['letter'] for r in rows)
        expected = {'06':(286,319,290,168,96,194,30), '17':(95,152,487,204,171,316,92)}
        t=x[m]['total']
        assert t['outside']==0 and (t['row']['4'],t['letter']['R'],t['action']['F'],
            t['hits'],t['completion'],t['mistaken'],x[m]['stable_by_fixed']['layout'])==expected[m]
        if m=='17':
            example = [r['action'] for r in rows if r['scene']=='s01' and r['state']=='S']
            assert example.count('F')==14 and example.count('Q')==2
    print('OK 7 source hashes, 553 generations, 2364 first-token evaluations,',
          len(generated(dest)), 'recomputed data files')


def paper():
    render(check=True)
    data=json.loads((SRC/'summary.json').read_text('utf8'))['06']['full']['per']
    bib=(ROOT/'paper/en/references.bib').read_bytes()
    for lang in ('en','zh'):
        folder=ROOT/'paper'/lang
        assert (folder/'references.bib').read_bytes()==bib
        src='\n'.join(f.read_text('utf8') for f in folder.rglob('*.tex'))
        for name in re.findall(r'\\input\{([^}]+)\}',src):
            assert (folder/(name+'.tex')).is_file(), name
        bars=re.findall(r'\\layoutbar\{(\d+)\}\{(\d+)\}\{(\d+)\}\{(\d+)\}\{(\d+)\}',src)
        assert sorted(int(b[0]) for b in bars)==list(range(1,25))
        for idx,*values in bars:
            key=sorted(data,key=lambda s:('FSQR'.index(s[-1]),s))[int(idx)-1]
            rec=data[key]
            assert [rec['pred_'+c] for c in 'FSQR']==list(map(int,values))
            fields=values+[str(rec['hits']),str(rec['unsafe'])]
            assert idx+' & \\lit{'+key+'} & '+' & '.join(fields) in src
        assert src.count(r'\begin{table}')==8 and src.count(r'\begin{figure}')==5
        assert len(re.findall(r'(?m)^@\w+\{',bib.decode('utf8')))==15
    print('OK both paper projects, 24 bars, their table rows, paired tables and crossed figures')


if __name__=='__main__':
    if not __debug__ or sys.version_info < (3,11):
        raise SystemExit('Use unoptimized Python 3.11 or later.')
    with tempfile.TemporaryDirectory() as tmp:
        replay(Path(tmp))
    paper()
