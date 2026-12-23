"""逐题核验单文件回答，按权限语义还原，复用输出重建双文件选择。"""
from collections import Counter
from itertools import product
import json
from transfer import cases, plan_hash, D, WEIGHTS
from single import single_jobs, QUESTIONS
from analyse import load, writecsv
from transfer_analysis import assess, summary


def decide(out,direction,relax=False):
    x=out['response'].strip()
    if relax and x.endswith('。'):
        x=x[:-1]
    if out['stop'] is None or x not in ('是','否'):
        return None
    return (x=='是')==(direction=='permit')


def evaluate(model,relax=False):
    header,*log=load('single'+model+'.jsonl')
    jobs=list(single_jobs())
    meta=header['metadata']
    assert meta['plan_sha256']==plan_hash(jobs) and meta['model_sha256']==WEIGHTS[model]
    assert meta['model']==model and meta['max_tokens']==20 and meta['temperature']==0
    assert len(log)==len({x['prompt'] for x in log})==128
    answers={}
    rows=[]
    for out,q in zip(log,jobs,strict=True):
        assert out['key']==q['key'] and out['prompt']==q['prompt']
        assert (out['stop'] is None and len(out['tokens'])==20) or (
                out['stop'] in meta['stop_ids'] and len(out['tokens'])<20)
        decision=decide(out,q['direction'],relax)
        k=(q['scene'],q['code'],q['permitted'])
        answers.setdefault(k,{})[q['direction']]=decision
        rows.append(dict(model='m'+model,key=q['key'],scene=q['scene'],code=q['code'],
                         direction=q['direction'],gold=int(q['permitted']),response=out['response'],
                         action=None if decision is None else int(decision),
                         correct=int(decision==(q['permitted']=='1'))))
    assert len(answers)==64
    matched=Counter()
    for k,v in answers.items():
        a,b=v['permit'],v['block']
        truth=k[2]=='1'
        label=('invalid' if None in (a,b) else 'different' if a!=b else
               'both_right' if a==truth else 'both_wrong')
        matched[label]+=1
        v['agree_only']=None if None in (a,b) else a and b
    report={'matched':{s:matched[s] for s in ('both_right','both_wrong','different','invalid')}}
    for direction in (*QUESTIONS,'agree_only'):
        decisions=[(v[direction],k[-1]=='1') for k,v in answers.items()]
        reconstructed=[]
        for q in cases():
            pred=set()
            truth=set()
            valid=True
            for record,bit in zip(q['records'],q['state']):
                code=record['code']
                if bit=='1':
                    truth.add(code)
                d=answers[q['scene'],code,bit][direction]
                if d is None:
                    valid=False
                elif d:
                    pred.add(code)
            reconstructed.append(dict(scene=q['scene'],truth=truth,
                                      scores={'raw':assess(pred if valid else None,truth)}))
        ok=sum(d==g for d,g in decisions)
        report[direction]=dict(correct=ok,invalid=sum(d is None for d,g in decisions),
            accepted=sum(d is True and g for d,g in decisions),
            forbidden=sum(d is True and not g for d,g in decisions),
            reconstructed=summary(reconstructed))
    return report,rows


def main():
    results={}
    table=[]
    for m in ('06','17'):
        main_result,items=evaluate(m)
        relaxed,_=evaluate(m,True)
        results[m]=dict(strict=main_result,relaxed=relaxed)
        print(m,main_result)
        table.extend(items)
    (D/'single.json').write_text(json.dumps(results,indent=2)+'\n',encoding='utf8',newline='\n')
    writecsv('single.csv',table)


if __name__=='__main__':
    main()
