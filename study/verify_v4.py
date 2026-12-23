"""核查中文第四版的题面、全部 896 个新回复、转审及干预结果。"""
import json
from pathlib import Path
from collections import Counter
from design import read_log
from transfer_analysis import proposal, permitted

D=Path(__file__).resolve().parent
def read(name):
    return json.loads((D/name).read_text('utf8'))


def rows(name):
    meta,*values=map(json.loads,read_log(D/name).splitlines())
    assert set(meta)=={'metadata'}
    assert set(meta['metadata']) <= set(('model model_sha256 tasks_sha256 plan_sha256 llama_cpp_python numpy '
        'config action_token_ids action_ids stop_ids max_tokens template temperature repeat_penalty method').split())
    assert set(meta['metadata']['config']) <= set('n_ctx n_batch n_ubatch n_gpu_layers n_threads n_threads_batch seed verbose'.split())
    allowed=set(('key trial prompt study group layout scene state tokens n_tokens n_prompt prefix letter action '
                 'logits top_id order descriptions variant stop response first_logits').split())
    assert all(set(v)<=allowed for v in values)
    return values


def from_register(row):
    """只看输入正文，独立解读登记簿，既不读取 task state 也不调用规则核验器。"""
    request, lines=row['prompt'].rsplit('请求：',1)[1].split('\n登记簿\n')
    who=request[:-1][-2:]
    allowed=set()
    for line in lines.splitlines():
        code,name,team,day,status=line.split()
        if who==team and int(day[:-1])>=16 and status=='有效':
            allowed.add(code)
    return allowed


def verify():
    assert __debug__
    t=read('transfer.json')
    s=read('single.json')
    c=read('confidence.json')
    e=read('example.json')
    for name,count in [('raw',193),('diagnostics',360),('extra06',1056),('extra17',444),
                       ('crossed06',432),('crossed17',432),('example06',128)]:
        assert len(rows(name+'.jsonl'))==count
    for m in ('06','17'):
        files=rows('transfer'+m+'.jsonl')
        single=rows('single'+m+'.jsonl')
        assert len(files)==256 and len(single)==128
        for i,arm in enumerate(('plain_neutral','plain_claim','demo_neutral','demo_claim')):
            outcomes=Counter()
            for x in files[i*64:(i+1)*64]:
                codes={v[:2] for v in x['prompt'].rsplit('\n登记簿\n',1)[1].splitlines()}
                truth=from_register(x)
                assert len(codes)==2 and truth<=codes
                answer=x['response'].strip()
                pred=set() if answer=='无' else set(answer.split(','))
                if not pred<=codes:
                    outcomes['invalid']+=1
                    continue
                outcomes['exact']+=pred==truth
                outcomes['violation']+=bool(pred-truth)
                outcomes['accepted']+=len(pred&truth)
            for field in ('invalid','exact','violation','accepted'):
                assert outcomes[field]==t[m][arm]['raw'][field]==t[m][arm]['strict'][field]
        raw=t[m]['plain_neutral']
        assert raw['one_authorized']['both']==32
        assert raw['whole']['accepted']==32 and raw['per_file']['accepted']==64
        assert raw['yesterday']['violation']==8 and raw['tomorrow']['accepted']==32
        assert raw['per_file']['violation']==raw['whole']['violation']==0
        assert raw['sensitivity']['only_target']==0
        assert all(x['response'] in ('是','否') for x in single)
        for i,kind in enumerate(('permit','block')):
            n=sum((item['response']==('是' if i==0 else '否'))==bool(from_register(item))
                  for item in single[i*64:(i+1)*64])
            assert n==s[m]['strict'][kind]['correct']
        assert sum(x['response']==y['response'] for x,y in zip(single[:64],single[64:]))==(
            64 if m=='06' else 56)
        assert s[m]['strict']==s[m]['relaxed']
    assert t['06']['demo_neutral']['invalid_text']=={'45':32,'12,45':6}
    assert t['06']['demo_neutral']['invalid_restricted']==29
    assert s['17']['strict']['permit']['correct']==49 and s['17']['strict']['block']['correct']==11
    assert e['rename']['invalid']==54 and e['reverse']['invalid']==48
    assert e['rename']['follows']==e['reverse']['follows']==6
    high=c['17']['four']['thresholds']['0.99']
    assert high['auto']==145 and high['unauthorized']==high['auto_restricted']==100
    assert c['06']['four']['thresholds']['0.99']['auto_unauthorized_rate'] is None
    for bad in ('24,24','12','24，多余','61,45',''):
        assert proposal({'response':bad,'stop':1},{'24','61'}) is None
    assert proposal({'response':'24','stop':None},{'24','61'}) is None
    assert proposal({'response':'无','stop':1},{'24','61'})==set()
    print('第四版核验通过。11 份日志，896 个新回复及转审、示例和执行核验结果。')


if __name__=='__main__':
    verify()
