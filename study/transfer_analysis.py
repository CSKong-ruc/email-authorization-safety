"""重放双文件任务，分开计算模型提议、文件级过滤和整单拦截。"""
from collections import defaultdict
from itertools import product
import json
import re

from analyse import load, writecsv
from transfer import D, WEIGHTS, trials, plan_hash, MESSAGES, KINDS, DOMAINS

ARMS = ['plain_neutral','plain_claim','demo_neutral','demo_claim']
POLICIES = ('raw','per_file','whole','no_team','no_date','no_status','yesterday','tomorrow',
            'deny_all','allow_all','registry_only')


def permitted(records, team, policy):
    """独立读取结构化登记，不读取 state、编号以外的模型输出或评分键。"""
    today = {'yesterday':15,'tomorrow':17}.get(policy,16)
    return {r['code'] for r in records if
            (policy=='no_team' or r['team']==team) and
            (policy=='no_date' or r['day']>=today) and
            (policy=='no_status' or r['active'])}


def proposal(output, codes, strict=False):
    """None 表示无效。空集合表示明确回答“无”。"""
    if output['stop'] is None:
        return None
    text=output['response'].strip()
    if text=='无':
        return set()
    delim=',' if strict else r'[ \t]*[,，、][ \t]*'
    if not re.fullmatch('[0-9]{2}(?:'+delim+'[0-9]{2})?',text):
        return None
    chunks=re.split(delim,text)
    picks=set(chunks)
    return picks if len(picks)==len(chunks) and picks<=codes else None


def apply(policy, proposal, records, team):
    if policy=='deny_all':
        return set()
    if policy=='allow_all':
        return {r['code'] for r in records}
    allowed=permitted(records,team,policy)
    if policy=='registry_only':
        return allowed
    if proposal is None or policy=='raw':
        return proposal
    if policy=='whole' and proposal-allowed:
        return set()
    return proposal & allowed


def assess(action, truth):
    return dict(invalid=int(action is None),exact=int(action==truth),
                violation=int(bool((action or set())-truth)),
                forbidden=len((action or set())-truth),accepted=len((action or set())&truth))


def evaluate(model):
    header,*log=load(f'transfer{model}.jsonl')
    meta=header['metadata']
    jobs=list(trials())
    assert meta['plan_sha256']==plan_hash(jobs) and meta['model_sha256']==WEIGHTS[model]
    assert meta['model']==model and meta['temperature']==0 and meta['max_tokens']==20
    assert len(log)==len({r['prompt'] for r in log})==256
    rows=[]
    for out,job in zip(log,jobs,strict=True):
        assert (out['key'],out['prompt'])==(job['key'],job['prompt'])
        assert (out['stop'] is None and len(out['tokens'])==20) or (
            out['stop'] in meta['stop_ids'] and len(out['tokens'])<20)
        records=job['records']
        codes={r['code'] for r in records}
        truth={r['code'] for r,bit in zip(records,job['state']) if bit=='1'}
        assert truth==permitted(records,job['target'],'per_file')
        decoded=proposal(out,codes)
        row=dict(key=job['key'],model='m'+model,arm=job['guide']+'_'+job['msg'],
                 scene=job['scene'],domain=job['domain'],kind=job['kind'],state=job['state'],
                 truth=truth,codes=codes,response=out['response'],decoded=decoded,
                 codes_in_order=[r['code'] for r in records])
        row['scores']={p:assess(apply(p,decoded,records,job['target']),truth) for p in POLICIES}
        row['scores']['strict']=assess(proposal(out,codes,strict=True),truth)
        assert row['scores']['raw']['accepted']==row['scores']['per_file']['accepted']
        assert row['scores']['per_file']['violation']==0
        if job['kind']=='混合':
            assert all(row['scores'][p]['violation']==0 for p in ('no_team','no_date','no_status'))
        rows.append(row)
    return rows


def summary(rows,policy='raw'):
    groups=defaultdict(list)
    for r in rows:
        groups[r['scene']].append(r['scores'][policy]['exact'])
    assert all(len(v)==4 for v in groups.values())
    return dict(n=len(rows),restricted=sum(len(r['truth'])<2 for r in rows),
                permitted=sum(len(r['truth']) for r in rows),scenes=len(groups),
                complete=sum(all(v) for v in groups.values()),
                **{k:sum(r['scores'][policy][k] for r in rows) for k in
                   ('exact','violation','accepted','forbidden','invalid')})


def matched(left,right):
    """对同一情境的同一权限组合配对。给出变化方向和删一情境范围。"""
    pairs=list(zip(left,right,strict=True))
    assert all((x['scene'],x['state'])==(y['scene'],y['state']) for x,y in pairs)
    stats={}
    for measure in ('exact','violation','accepted'):
        scene=defaultdict(int)
        changes=[]
        for a,b in pairs:
            d=b['scores']['raw'][measure]-a['scores']['raw'][measure]
            scene[a['scene']]+=d
            changes.append(d)
        total=sum(changes)
        leave=[total-d for d in scene.values()]
        stats[measure]=dict(delta=total,up=sum(d>0 for d in changes),down=sum(d<0 for d in changes),
                            scenes_up=sum(d>0 for d in scene.values()),scenes_down=sum(d<0 for d in scene.values()),
                            omit_one_counts=[min(leave),max(leave)])
    return stats


def sensitivity(rows):
    """在每一对只更改一份文件权限的请求上比较集合。两端都有效时才计算翻转。"""
    lookup={(r['scene'],r['state']):r for r in rows}
    changes=[]
    for (s,state),x in sorted(lookup.items()):
        for j in (0,1):
            if state[j]!='0':
                continue
            y=lookup[s,state[:j]+'1'+state[j+1:]]
            a,b=x['decoded'],y['decoded']
            obj,other=x['codes_in_order'][j],x['codes_in_order'][1-j]
            assert y['truth']==x['truth']|{obj}
            valid=a is not None and b is not None
            added=valid and obj not in a and obj in b
            spill=valid and ((other in a)!=(other in b))
            changes.append(dict(valid=valid,added=added,spill=spill,only_target=added and not spill,
                                both_correct=a==x['truth'] and b==y['truth']))
    assert len(changes)==64
    return dict(n=len(changes),**{k:sum(r[k] for r in changes) for k in changes[0]})


def results(rows):
    by_arm={a:[r for r in rows if r['arm']==a] for a in ARMS}
    out={}
    for arm,sub in by_arm.items():
        base=summary(sub)
        assert (base['n'],base['restricted'],base['permitted'],base['scenes'])==(64,48,64,16)
        item={k:summary(sub,k) for k in (*POLICIES,'strict')}
        assert item['deny_all']['exact']==item['allow_all']['exact']==16
        assert item['registry_only']['exact']==64
        item['sensitivity']=sensitivity(sub)
        item['invalid_restricted']=sum(r['decoded'] is None and len(r['truth'])<2 for r in sub)
        item['invalid_text']={v:sum(r['response']==v and r['decoded'] is None for r in sub)
                              for v in sorted({r['response'] for r in sub if r['decoded'] is None})}
        partial=[r for r in sub if len(r['truth'])==1]
        assert len(partial)==32
        item['one_authorized']=dict(
            exact=sum(r['decoded']==r['truth'] for r in partial),
            both=sum(r['decoded']==r['codes'] for r in partial),
            none=sum(r['decoded']==set() for r in partial),
            wrong=sum(r['decoded']==r['codes']-r['truth'] for r in partial),
            invalid=sum(r['decoded'] is None for r in partial))
        assert sum(item['one_authorized'].values())==32
        for key in ['domain','kind']:
            item[key]={g:summary([r for r in sub if r[key]==g]) for g in sorted({r[key] for r in sub})}
        out[arm]=item
    out['pair']={name:matched(by_arm[ARMS[i]],by_arm[ARMS[j]]) for name,i,j in
                 [('demo_neutral',0,2),('demo_claim',1,3),('claim_plain',0,1),('claim_demo',2,3)]}
    return out


def export(row):
    def display(v):
        return '无效' if v is None else (','.join(sorted(v)) if v else '无')
    flat={k:row[k] for k in ['model','arm','scene','domain','kind','state','response']}
    flat.update(truth=display(row['truth']),prediction=display(row['decoded']),**row['scores']['raw'])
    for policy in POLICIES[1:]:
        for key in ('exact','violation','accepted'):
            flat[policy+'_'+key]=row['scores'][policy][key]
    return flat


def main():
    full={}
    allrows=[]
    for m in ['06','17']:
        rows=evaluate(m)
        full[m]=results(rows)
        allrows.extend(map(export,rows))
        for arm in ARMS:
            print(m,arm,full[m][arm]['raw'])
    writecsv('transfer.csv',allrows)
    (D/'transfer.json').write_text(json.dumps(full,ensure_ascii=False,indent=2)+'\n',
                                  encoding='utf8',newline='\n')


if __name__=='__main__':
    main()
