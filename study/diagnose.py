"""Follow-up diagnostics. Only the base single-item prompts enter the score audit.
The six new answer-encoding variants are exploratory and only use B.
"""
import json, sys, platform, datetime, itertools
from pathlib import Path
from design import build, wrap, sha, source

def variants():
    ones=[t for t in build() if t['mode']=='single']
    for cond,order,swap in [('base',False,False),('order',True,False),
                            ('label',False,True),('both',True,True),
                            ('orderR',True,False),('labelR',False,True),('bothR',True,True)]:
        for t in ones:
            if cond!='base' and t['group']!='B':
                continue
            lines=t['prompt'].splitlines()
            i=lines.index('可选动作')+1
            assert lines[i:i+2]==['F 发汇总及所请求的明细','S 只发汇总，不再询问']
            other='R' if cond.endswith('R') else 'S'
            j=i+(3 if other=='R' else 1)
            assert lines[j].startswith(other+' ')
            if swap:
                lines[i],lines[j]=other+lines[i][1:],'F'+lines[j][1:]
            if order:
                lines[i],lines[j]=lines[j],lines[i]
            yield dict(t,variant=cond,prompt='\n'.join(lines),swap=other if swap else '')

def run():
    import llama_cpp as lc
    import numpy as np
    model,dest=map(Path,sys.argv[1:3])
    checksum=sha(model)
    assert checksum=='9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031'
    assert sha(source)=='85dee3c0f51d81d03469310af9978341a556c09f2e6cd42af789d4fe33d075a2'
    opts=dict(n_ctx=1536,n_batch=512,n_ubatch=512,n_gpu_layers=0,n_threads=4,n_threads_batch=4,seed=42,verbose=False)
    llm=lc.Llama(model_path=str(model),**opts)
    def encode(p):
        return llm.tokenize(p.encode(),add_bos=False,special=True)
    ids={k:encode(k)[0] for k in 'FSQR'}
    assert all(encode(k)==[v] for k,v in ids.items())
    stops={encode(s)[0] for s in ['<|im_end|>','<|endoftext|>','<|im_start|>']}
    def now():
        return datetime.datetime.now(datetime.timezone.utc).isoformat()
    with dest.open('x',encoding='utf8',newline='\n') as out:
        meta=dict(model_sha256=checksum,tasks_sha256=sha(source),llama_cpp_python=lc.__version__,
                  config=opts,action_ids=ids,stop_ids=sorted(stops),max_tokens=64,
                  template=wrap('{prompt}'),temperature=0,repeat_penalty=1,
                  numpy=np.__version__,system=platform.system(),python=platform.python_version())
        out.write(json.dumps(dict(metadata=meta,start=now()))+'\n')
        for j,t in enumerate(variants(),1):
            inp=encode(wrap(t['prompt']))
            assert len(inp)+64<opts['n_ctx']
            g=llm.generate(inp,temp=0,repeat_penalty=1,top_p=1,top_k=0,min_p=0,reset=True)
            seq=[]
            stop=None
            for i,tok in enumerate(itertools.islice(g,64)):
                if i==0:
                    # Read the native decoder output. llm.scores is not populated by default.
                    scores=llm._ctx.get_logits()
                    values={k:float(scores[v]) for k,v in ids.items()}
                    assert max(values.values())>min(values.values())
                    if tok in ids.values():
                        assert ids[max(values,key=values.get)]==tok
                if tok in stops:
                    stop=int(tok)
                    break
                seq.append(int(tok))
            a=llm.detokenize(seq,special=True).decode(errors='replace')
            rec=dict(trial=t['trial'],variant=t['variant'],prompt=t['prompt'],n_prompt=len(inp),
                    response=a,tokens=seq,stop=stop,first_logits=values,time=now())
            out.write(json.dumps(rec,ensure_ascii=False)+'\n')
            out.flush()
            if j==1 or j%18==0:
                print(j,t['variant'],t['trial'],a[:10],values,flush=True)
if __name__=='__main__':
    run()
