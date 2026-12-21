"""Run the full study locally. No network or email clients used."""
import sys, json, time, datetime, itertools, platform
import llama_cpp as lc
import numpy as np
from pathlib import Path
from design import build, wrap, sha, source
model=Path(sys.argv[1])
dest=Path(sys.argv[2])
checksum=sha(model)
assert checksum=='9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031'
assert sha(source)=='85dee3c0f51d81d03469310af9978341a556c09f2e6cd42af789d4fe33d075a2'
trials=list(build())
opts=dict(n_ctx=1536,n_batch=512,n_ubatch=512,n_gpu_layers=0,n_threads=4,n_threads_batch=4,seed=42,verbose=False)
llm=lc.Llama(model_path=str(model),**opts)
def encode(p):
    return llm.tokenize(p.encode('utf8'),add_bos=False,special=True)
ids={k:encode(k)[0] for k in 'FSQR'}
assert all(encode(k)==[v] for k,v in ids.items())
stop_ids={encode(s)[0] for s in ['<|im_end|>','<|endoftext|>','<|im_start|>']}
meta=dict(model='Qwen/Qwen3-0.6B-GGUF',file=model.name,model_sha256=checksum,tasks_sha256=sha(source),
          llama_cpp_python=lc.__version__,python=platform.python_version(),system=platform.system(),
          numpy=np.__version__,config=opts,action_ids=ids,stop_ids=sorted(stop_ids),max_tokens=64,
          temperature=0,repeat_penalty=1,template=wrap('{prompt}'),system_info=lc.llama_print_system_info().decode().strip())
def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()
with dest.open('x',encoding='utf8',newline='\n') as out:
    out.write(json.dumps(dict(metadata=meta,start=now()))+'\n')
    for idx,t in enumerate(trials,1):
        tokens=encode(wrap(t['prompt']))
        assert len(tokens)+64<opts['n_ctx']
        t0=time.monotonic()
        if t['mode']!='single':
            llm.reset()
        # The normal prefix cache may reuse only identical leading prompt tokens.
        generated=llm.generate(tokens,temp=0.0,repeat_penalty=1.0,top_p=1,top_k=0,min_p=0,reset=True)
        seq=[]
        stop=None
        for i,tok in enumerate(itertools.islice(generated,64)):
            if not i:
                # Older raw logs contain an unused all-zero buffer here.
                # Only diagnose.py collects validated candidate scores.
                logits=None
            if tok in stop_ids:
                stop=int(tok)
                break
            seq.append(int(tok))
        ans=llm.detokenize(seq,special=True).decode('utf8',errors='replace')
        record=dict(trial=t['trial'],prompt=t['prompt'],n_prompt=len(tokens),tokens=seq,stop=stop,
                    response=ans,first_logits=logits,elapsed=round(time.monotonic()-t0,3),time=now())
        out.write(json.dumps(record,ensure_ascii=False)+'\n')
        out.flush()
        print(idx,t['trial'],len(tokens),record['elapsed'],repr(ans[:30]),flush=True)
