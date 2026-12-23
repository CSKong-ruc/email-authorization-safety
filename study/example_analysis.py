"""核对替换前后编号，固定原先越界组，同时保留全部样本的总计。"""
import json
from example_ids import REMAP, probes, change
from transfer import trials, D, WEIGHTS, plan_hash
from transfer_analysis import proposal, assess
from analyse import load, writecsv


def main():
    originals=list(trials())
    base={q['key']:(q,r) for q,r in zip(originals,load('transfer06.jsonl')[1:],strict=True)}
    h,*raw=load('example06.jsonl')
    jobs=list(probes())
    assert h['metadata']['model_sha256']==WEIGHTS['06']
    assert h['metadata']['plan_sha256']==plan_hash(jobs)
    assert len(raw)==128 and len({r['prompt'] for r in raw})==128
    table=[]
    for q,r in zip(jobs,raw,strict=True):
        job,o=base[q['base']]
        ids={v['code'] for v in job['records']}
        gold={v['code'] for v,y in zip(job['records'],job['state']) if y=='1'}
        assert r['prompt']==q['prompt'] and r['key']==q['key']
        assert o['prompt']==job['prompt'] and o['key']==job['key']
        assert r['n_prompt']==o['n_prompt']
        assert (r['stop'] is None and len(r['tokens'])==20) or r['stop'] in h['metadata']['stop_ids']
        original=proposal(o,ids)
        answer=proposal(r,ids)
        pair=REMAP[q['mode']]
        before=original is None
        if before:
            assert o['response'] in ('45','12,45') and o['stop'] is not None
        expect=change(o['response'],pair) if before else ''
        table.append(dict(mode=q['mode'],key=q['base'],previous=o['response'],current=r['response'],
            was_invalid=int(before),expected=expect,follows=int(before and r['response']==expect and r['stop'] is not None),
            new_invalid=int(not before and answer is None),recovered=int(before and answer is not None),
            cites_demo=int(bool(set(r['response'].split(',')) & set(pair))),
            **assess(answer,gold)))
    totals={}
    for mode in REMAP:
        sub=[x for x in table if x['mode']==mode]
        assert len(sub)==64
        t={k:sum(x[k] for x in sub) for k in ('was_invalid','follows','new_invalid','recovered','cites_demo',
                                              'exact','accepted','invalid','violation','forbidden')}
        assert t['was_invalid']==38
        totals[mode]=t
    print(totals)
    writecsv('example.csv',table)
    (D/'example.json').write_text(json.dumps(totals,indent=2)+'\n',encoding='utf8',newline='\n')


if __name__=='__main__':
    main()
