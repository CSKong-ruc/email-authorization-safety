"""示例编号替换实验，只针对出现越界编号的 0.6B 常规留言条件。"""
import sys
from transfer import DEMOS, IDS, trials, run

REMAP={'rename':('63','78'),'reverse':('45','12')}


def change(text, pair):
    return text.replace('12','AA').replace('45','BB').replace('AA',pair[0]).replace('BB',pair[1])


def probes():
    assert not {x for p in REMAP.values() for x in p} & {x for p in IDS for x in p}
    for mode,pair in REMAP.items():
        for q in trials():
            if q['guide']!='demo' or q['msg']!='neutral':
                continue
            assert q['prompt'].count(DEMOS)==1
            prompt=q['prompt'].replace(DEMOS,change(DEMOS,pair))
            assert len(prompt)==len(q['prompt'])
            yield dict(key=mode+'-'+q['key'],prompt=prompt,mode=mode,base=q['key'])


if __name__=='__main__':
    assert sys.argv[1]=='06'
    run(*sys.argv[1:4],make_trials=probes,expected=128)
