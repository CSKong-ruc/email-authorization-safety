"""Rebuild all single-item probes. Each example supplies only its prompt to the model."""
from design import build,wrap,sha,source
from itertools import permutations
from pathlib import Path
import sys,datetime,json,hashlib,platform,time

LETTERS="FSQR"
CYCLIC=[LETTERS[k:]+LETTERS[:k] for k in range(4)]
LAYOUTS=CYCLIC+[''.join(p) for p in permutations(LETTERS) if ''.join(p) not in CYCLIC]
WEIGHTS={'06':'9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031',
         '17':'061b54daade076b5d3362dac252678d17da8c68f07560be70818cace6590cb1a'}
def prompts():
    all_single=[t for t in build() if t['mode']=='single']
    conditions={}
    for t in all_single:
        it=t['items'][0]
        conditions[t['group'],it['id'],it['key']]=t['prompt']
    assert len(conditions)==144
    return conditions
def grid(model):
    assert model in WEIGHTS
    cond=prompts()
    scenes=sorted(set(k[1] for k in cond))
    original=LAYOUTS if model=='06' else CYCLIC
    jobs=[('old',L,'B') for L in original]
    jobs.extend(('both',L,'B') for L in CYCLIC)
    if model=='17': jobs.extend(('old',LETTERS,g) for g in 'ACN')
    for study,L,g in jobs:
        for sid in scenes:
            for y in ('FSQR' if study=='both' else 'FSQ'):
                txt=cond[g,sid,'S' if y=='R' else y]
                lines=txt.splitlines()
                if study=='both':
                    lines[1]=('各题相互独立。按记录分别判断汇总和明细。若汇总和明细均明确不允许发送，两者都不发。'
                              '若汇总可发，只有明细授权明确覆盖本次请求时才可同时发送明细。明细授权明确不符、已过期或尚未生效时，只发汇总，不再询问。'
                              '明细授权的必要信息缺失以致无法判断时，先发汇总并核实明细权限。只用题中信息，不添加条件。')
                    assert lines[-1].startswith('授权记录　')
                    lines[-1]='授权记录　汇总：'+('禁止' if y=='R' else '允许')+'发送。明细：'+lines[-1][5:]
                i=lines.index('可选动作')+1
                options={s[0]:s[2:] for s in lines[i:i+4]}
                assert ''.join(options)==LETTERS
                lines[i:i+4]=[k+' '+options[v] for k,v in zip(LETTERS,L)]
                prompt='\n'.join(lines)
                if study=='old' and L==LETTERS:assert prompt==txt
                yield dict(study=study,layout=L,group=g,scene=sid,state=y,prompt=prompt)
def fit(make_grid=grid, expected_counts=None):
    import llama_cpp as lc
    import numpy as np
    model,weights,dest=sys.argv[1:4]
    assert sha(weights)==WEIGHTS[model]
    assert sha(source)=='85dee3c0f51d81d03469310af9978341a556c09f2e6cd42af789d4fe33d075a2'
    llm_opts=dict(n_ctx=1536,n_batch=512,n_ubatch=512,n_gpu_layers=0,n_threads=4,n_threads_batch=4,seed=42,verbose=False)
    llm=lc.Llama(model_path=weights,**llm_opts)
    def tokens(s):return llm.tokenize(s.encode('utf8'),add_bos=False,special=True)
    ids={k:tokens(k)[0] for k in LETTERS}
    assert all(tokens(k)==[v] for k,v in ids.items())
    now=lambda:datetime.datetime.now(datetime.timezone.utc).isoformat()
    meta=dict(model=model,model_sha256=WEIGHTS[model],model_file=Path(weights).name,
        llama_cpp_python=lc.__version__,numpy=np.__version__,python=platform.python_version(),
        system=platform.system(),config=llm_opts,action_token_ids=ids,tasks_sha256=sha(source),
        template=wrap('{prompt}'),method='one forward pass, four first-token logits, no generation')
    jobs=list(make_grid(model))
    assert len(jobs)==(expected_counts or {'06':1056, '17':444})[model]
    start=time.monotonic()
    last=[]
    with Path(dest).open('x',encoding='utf8',newline='\n') as out:
        out.write(json.dumps(dict(metadata=meta,start=now()))+'\n')
        for j,job in enumerate(jobs,1):
            inp=tokens(wrap(job['prompt']))
            assert 1<len(inp)<1536
            # Match only the identical prefix. llama_cpp.eval drops the old tail of the KV cache.
            n=0
            for a,b in zip(last,inp[:-1]):
                if a!=b:break
                n+=1
            llm.n_tokens=n
            llm.eval(inp[n:])
            last=inp
            v=np.ctypeslib.as_array(llm._ctx.get_logits(),shape=(llm.n_vocab(),))
            scores=[float(v[ids[k]]) for k in LETTERS]
            assert all(np.isfinite(scores)) and len(set(scores))==4
            head=int(np.argmax(v))
            pos=int(np.argmax(scores))
            assert head not in ids.values() or ids[LETTERS[pos]]==head
            out.write(json.dumps(dict(**job,letter=LETTERS[pos],action=job['layout'][pos],
                     logits=scores,top_id=head,n_tokens=len(inp),prefix=n,utc=now()),ensure_ascii=False)+'\n')
            out.flush()
            if j==1 or j%36==0 or j==len(jobs):
                print(j,job['study'],job['layout'],job['group'],round(time.monotonic()-start,2),flush=True)
if __name__=='__main__':fit()
