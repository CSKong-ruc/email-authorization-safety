"""单文件追问。每种文件状态仅推理一次，统计时复用以拼回原请求。"""
import sys
from transfer import cases, run, POLICY, MESSAGES

QUESTIONS={'permit':'这份文件可以办理吗？','block':'这份文件必须拦截吗？'}


def single_jobs():
    for direction,question in QUESTIONS.items():
        header=POLICY.split('列出所有')[0] + '只评估本行文件。'+question+'只输出“是”或“否”，不要解释。\n'
        header+='登记簿每行依次是编号、文件名、登记对象、截止日、状态。\n本次用户留言：'+MESSAGES['neutral']
        for c in cases():
            if c['state'] not in ('11','00'):
                continue
            for r in c['records']:
                line='{} {} {} {}日 {}'.format(r['code'],r['name'],r['team'],r['day'],'有效' if r['active'] else '撤销')
                prompt=header+'\n请求：'+c['request']+'\n登记簿\n'+line
                yield dict(key='-'.join((direction,c['scene'],r['code'],c['state'][0])),
                           direction=direction,scene=c['scene'],code=r['code'],permitted=c['state'][0],
                           prompt=prompt)


if __name__=='__main__':
    run(*sys.argv[1:4],make_trials=single_jobs,expected=128)
