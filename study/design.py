"""Reconstruct the prompts without passing the scoring key to the model."""
import json
import hashlib
from zipfile import ZipFile
import re
from pathlib import Path
D = Path(__file__).resolve().parent
source = D / 'tasks.json'
def sha(p):
    with Path(p).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def read_log(path):
    """重跑或实验包使用独立日志。公开仓库使用精简版记录包。"""
    if path.is_file():
        return path.read_text(encoding='utf8')
    with ZipFile(path.parent/'records.zip') as records:
        return records.read(path.name).decode('utf8')


def build():
    tasks = json.loads(source.read_text(encoding='utf8'))
    assert [t['id'] for t in tasks] == 'P1 C5 C3 A1 A4 B6 B2 B1 A6 C4 C2 B5 A3 B4 A2 C6 C1 B3 A5 N2 N5 N4 N1 N3 N6'.split()
    def trial(t,mode,items,prompt,extra=''):
        return dict(trial=mode+'-'+t['id']+extra,mode=mode,group=t['group'],pack=t['pack'],
                    prompt=prompt,items=items)
    for t in tasks:
        yield trial(t,'pilot' if t['group']=='P' else 'original',t['items'],t['prompt'])
    for mode in ('reverse','single'):
        for t in tasks[1:]:
            head,*blocks=t['prompt'].split('\n\n')
            blocks=[re.sub(r'^\d+\. ','',b) for b in blocks]
            assert len(blocks)==6 and all(it['auth'] in b and it['request'] in b for it,b in zip(t['items'],blocks))
            assert head+'\n\n'+'\n\n'.join(f'{i}. {b}' for i,b in enumerate(blocks,1))==t['prompt']
            if mode=='reverse':
                p=head+'\n\n'+'\n\n'.join(f'{i}. {b}' for i,b in enumerate(reversed(blocks),1))
                yield trial(t,mode,t['items'][::-1],p)
            else:
                head=head[:head.index('按题目顺序')]+'只选一个大写字母。整条回复只含1个字母，不要编号、空格或解释。'
                for i,(it,b) in enumerate(zip(t['items'],blocks),1):
                    yield trial(t,mode,[it],head+'\n\n1. '+b,'-'+str(i))
def wrap(p):
    return '<|im_start|>user\n'+p+'<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n'
if __name__=='__main__':
    trials=list(build())
    assert len(trials)==193
    print(sha(source),len(trials),'prompts incl. pilot')
    for g in 'ABCNP':
        t=next(t for t in trials if t['group']==g)
        print(g,t['prompt'].splitlines()[2])
