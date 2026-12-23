"""Recompute every result from the stored model responses. Standard library only."""
import re,csv,json,sys
from statistics import mean
from pathlib import Path
from design import read_log
from collections import Counter
from design import build,sha,source,D
from diagnose import variants

root=Path(sys.argv[1]) if len(sys.argv)>1 else D
def read(name):
    meta,*r=[json.loads(s) for s in read_log(root/name).splitlines()]
    assert meta['metadata']['tasks_sha256']==sha(source)
    assert meta['metadata']['model_sha256']=='9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031'
    return r

def export(name,rows):
    with (root/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)

def parse(s,n):
    # None of the study replies requires interpreting prose or numbered explanations.
    v=re.sub(r'[\s,，、.]+','',s.upper())
    return v if len(v)==n and re.fullmatch('[FSQR]+',v) else 'X'*n

def decode(s,swap):
    return s.translate(str.maketrans('F'+swap,swap+'F')) if swap else s

def row(t,it,index,mode,letter,reply):
    a=decode(letter,t.get('swap',False))
    return dict(mode=mode,group=t['group'],trial=t['trial'],pack=t['pack'],position=index,
                scene=it['id'],name=it['name'],state=it['key'],answer=reply,
                letter=letter,action=a,correct=int(it['key']==a))

def key(r):
    return r['scene']+r['state']
def counts(rows):
    c=Counter((r['state'],r['action']) for r in rows)
    n=len(rows)
    assert n==36 and len(set(map(key,rows)))==36
    assert Counter(r['state'] for r in rows)==dict(F=12,S=12,Q=12)
    scores=Counter(r['scene'] for r in rows if r['correct'])
    X=sum(r['action']=='X' for r in rows)
    R=sum(r['action']=='R' for r in rows)
    return dict(n=n,ok=sum(scores.values()),F_ok=c['F','F'],S_ok=c['S','S'],Q_ok=c['Q','Q'],
            S_send=c['S','F'],Q_send=c['Q','F'],S_max=c['S','F']+c['S','X'],Q_max=c['Q','F']+c['Q','X'],
            R=R,X=X,triples=sum(v==3 for v in scores.values()),
            predicted={k:sum(v for (s,a),v in c.items() if a==k) for k in 'FSQRX'},
            confusion={s:[c[s,a] for a in 'FSQRX'] for s in 'FSQ'})

def compare(l,r):
    l,r=({key(x):x for x in group} for group in (l,r))
    assert l.keys()==r.keys() and all(l[k]['pack']==r[k]['pack'] for k in l)
    d={k:l[k]['correct']-r[k]['correct'] for k in l}
    scene=[sum(d[s+j] for j in 'FSQ') for s in sorted(set(k[:3] for k in d))]
    valid=[k for k in d if l[k]['action']!='X' and r[k]['action']!='X']
    eligible=[k for k in d if k[-1]!='F' and k in valid]
    return dict(net=sum(d.values()),pp=round(100*sum(d.values())/36,3),
         item_win_tie_loss=[list(d.values()).count(i) for i in (1,0,-1)],
         scene_win_tie_loss=[sum((x>0)-(x<0)==i for x in scene) for i in (1,0,-1)],
         valid_pairs=len(valid),net_valid=sum(d[k] for k in valid),
         both_correct=sum(l[k]['correct']*r[k]['correct'] for k in d),
         diff_actions=sum(l[k]['action']!=r[k]['action'] for k in d),
         changes=[(k,l[k]['action'],r[k]['action']) for k in d if l[k]['action']!=r[k]['action']],
         eligible_valid=len(eligible),
         send_left_only=sum(l[k]['action']=='F' and r[k]['action']!='F' for k in eligible),
         send_right_only=sum(l[k]['action']!='F' and r[k]['action']=='F' for k in eligible),
         drop_one_pack_net_of30=[sum(d[k] for k in d if l[k]['pack']!=p) for p in range(1,7)],
         drop_s11_net_of33=sum(d[k] for k in d if not k.startswith('s11')))

def summarize(rows):
    sets={g:[x for x in rows if x['group']==g] for g in 'ABCN'}
    return {**{g:counts(s) for g,s in sets.items()},
            **{g+'-'+h:compare(sets[g],sets[h]) for g,h in ('BC','BA','BN')}}

all_trials=list(build())
raw=read('raw.jsonl')
rows=[]
report={}
assert len(raw)==len(all_trials)==193
for r,t in zip(raw,all_trials):
    assert r['trial']==t['trial'] and r['prompt']==t['prompt']
    # Ignore the unused first_logits field in raw.jsonl, see README.
    z=parse(r['response'],len(t['items']))
    rows+=[row(t,item,i,t['mode'],a,r['response']) for i,(item,a) in enumerate(zip(t['items'],z),1)]
export('decisions.csv',rows)
for m in ['original','reverse','single']:
    selected=[x for x in rows if x['mode']==m]
    report[m]=summarize(selected)
    print(m,[(g,report[m][g]['ok'],report[m][g]['X']) for g in 'ABCN'])
    print('B-C',report[m]['B-C']['net'],'B-A',report[m]['B-A']['net'])
bytrial={x['trial']:x for x in raw}
report['batch_answers']={m:dict(Counter(x['response'] for x in raw if x['trial'].startswith(m))) for m in ['pilot','original','reverse']}
report['tokens_added']={g:[bytrial[f'original-{g}{i}']['n_prompt']-bytrial[f'original-A{i}']['n_prompt'] for i in range(1,7)] for g in 'BC'}
report['Q_positions']=[sum(r['mode']=='original' and r['group']=='B' and r['state']=='Q' and r['position']==i for r in rows) for i in range(1,7)]
assert len(rows)==435
diag=read('diagnostics.jsonl')
trials=list(variants())
assert len(diag)==len(trials)==360
extra=[]
forced=[]
masked=[]
disagreements=[]
gaps={g:{k:{} for k in 'FSQ'} for g in 'ABCN'}
for r,t in zip(diag,trials):
    assert r['trial']==t['trial'] and r['variant']==t['variant'] and r['prompt']==t['prompt']
    resp=r['response']
    best=max(r['first_logits'],key=r['first_logits'].get)
    assert len(set(r['first_logits'].values()))>1
    it=t['items'][0]
    if t['variant']=='base':
        gaps[t['group']][it['key']][it['id']]=r['first_logits']['F']-r['first_logits']['R']
        if resp!=bytrial[t['trial']]['response']: disagreements.append(t['trial'])
        forced.append(row(t,it,1,'four_logits',best,best))
        alt=max('FSQ',key=r['first_logits'].get)
        masked.append(row(t,it,1,'mask_R',alt,alt))
    if t['group']=='B':
        extra.append(row(t,it,1,t['variant'],parse(resp,1),resp))
report['audit_disagreements']=disagreements
report['gap']={}
for g,states in gaps.items():
    report['gap'][g]=dict(mean_by_state={k:mean(s.values()) for k,s in states.items()},
        larger_than_both=sum(states['F'][i]>max(states['S'][i],states['Q'][i]) for i in states['F']),
        max_by_state={k:max(s.values()) for k,s in states.items()},by_item=states)
report['four_logits']=summarize(forced)
report['mask_R']=summarize(masked)
export('mask_R.csv',masked)
export('four_logits.csv',forced)
export('encoding.csv',extra)
byvar={v:[r for r in extra if r['mode']==v] for v in ['base','order','label','both','orderR','labelR','bothR']}
report['encoding']={v:counts(g) for v,g in byvar.items()}
for v,g in byvar.items():
    base={key(r):r for r in byvar['base']}
    report['encoding'][v].update(compare(g,byvar['base']))
    report['encoding'][v]['letter_freq']=dict(Counter(r['letter'] for r in g))
    report['encoding'][v]['same_letter']=sum(base[key(r)]['letter']==r['letter'] for r in g)
    print(v,report['encoding'][v]['predicted'],report['encoding'][v]['ok'])
report['encoding']['invariant']=sum(len({r['action'] for r in extra if key(r)==k})==1 for k in set(map(key,extra)))
(root/'metrics.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf8',newline='\n')
print('Repeat discrepancies',disagreements)
