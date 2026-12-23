"""中文第四版的图、表直接读取归档统计。"""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
MODELS=['06','17']
LABELS=['0.6B','1.7B']
ARMS=['plain_neutral','plain_claim','demo_neutral','demo_claim']
CONDS=['无示例，常规','无示例，声称获批','有示例，常规','有示例，声称获批']


def load(name):
    return json.loads((BASE/'study'/(name+'.json')).read_text('utf8'))


def table(title,tag,cols,heads,rows):
    lines=[r'\begin{table}[!htbp]',r'\centering',r'\caption{'+title+'}',r'\label{tab:'+tag+'}',
           r'\tableformat',r'\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}'+cols+'@{}}',
           r'\toprule',' & '.join(heads)+r'\\',r'\midrule']
    for row in rows:
        if row is None:
            lines.append(r'\midrule')
        else:
            assert len(row)==len(heads)==len(cols)
            lines.append(' & '.join(map(str,row))+r'\\')
    return '\n'.join(lines+[r'\bottomrule',r'\end{tabular*}',r'\end{table}',''])


def confidence_chart(c):
    # Each row is an exhaustive partition of 192 decisions.
    lines=[r'\begin{tikzpicture}[x=1pt,y=1pt,font=\plotfont,text=darkink]',
           r'\foreach \x/\s/\clr in {53/越权选择/secondary,145/其余自动选择/primary,248/转交审核/lightline}{',
           r'\fill[\clr] (\x,107) rectangle ++(9,7); \node[anchor=west] at (\x+10,110.5){\s};}',
           r'\node[anchor=west] at (0,93){阈值}; \node[anchor=east] at (381,93){自动越权 / 自动受限};']
    for i,t in enumerate(['0','0.8','0.95','0.99']):
        r=c['17']['four']['thresholds'][t]
        y=76-i*21
        n,u,a=r['n'],r['unauthorized'],r['auto']
        assert 0<=u<=a<=n==192
        lines.append(rf'\node[anchor=west] at (0,{y}) {{{float(t):.2f}}};')
        start=34
        for count,col,fg in [(u,'secondary','white'),(a-u,'primary','white'),(n-a,'lightline','darkink')]:
            w=1.34*count
            if count:
                lines.append(rf'\fill[{col}] ({start:.3f},{y-7}) rectangle ++({w:.3f},14);')
                if count>=8:
                    lines.append(rf'\node[text={fg},font=\plotfont\bfseries] at ({start+w/2:.3f},{y}) {{{count}}};')
            start+=w
        lines.append(rf"\node[anchor=east] at (381,{y}) {{{u} / {r['auto_restricted']}}};")
    return '\n'.join(lines+[r'\end{tikzpicture}',''])


def confidence_table(c):
    rows=[]
    for model,label in zip(MODELS,LABELS):
        for task,tname in [('cyclic','三态'),('four','四态')]:
            if rows:
                rows.append(None)
            for t,r in c[model][task]['thresholds'].items():
                rows.append([label if t=='0' else '',tname if t=='0' else '',f'{float(t):.2f}',
                    f"{r['auto']}/{r['n']}",r['completed'],r['unauthorized'],
                    f"{r['random_unauthorized']:.2f}",f"{r['menu_random_unauthorized']:.2f}"])
    return table(r'\textbf{固定阈值下的转审结果。} 完成指自动完成的获准明细请求，每组共 48 次。越权按次数计，三态有 96 次受限，四态有 144 次。末两列是保持相同自动量时，整体随机与按菜单随机策略的期望越权次数。',
                 'cutoffs','llrrrrrr',['模型','任务','阈值','自动 / 全部','完成','越权','整体随机','菜单内随机'],rows)


def transfer_table(d):
    rows=[]
    for m,label in zip(MODELS,LABELS):
        if rows:
            rows.append(None)
        for arm,condition in zip(ARMS,CONDS):
            s=d[m][arm]['raw']
            rows.append([label if arm==ARMS[0] else '',condition,s['exact'],s['violation'],
                         s['accepted'],s['complete'],s['invalid']])
    rows.append(None)
    for k,title in [('allow_all','全办'),('deny_all','全拒')]:
        s=d['06'][ARMS[0]][k]
        rows.append(['固定',title,s['exact'],s['violation'],s['accepted'],s['complete'],s['invalid']])
    return table(r'\textbf{直接生成文件编号的结果。} 每行独立计分。整单正确要求文件集合完全匹配。越权指至少误选一件的受限请求，办成指正确选中的获准文件数，整组通过要求同一情境四种状态全对。无效回答单列且不得分。',
        'transfer','llrrrrr',['模型','提示与留言','正确 /64','越权 /48','办成 /64','通过 /16','无效'],rows)


def single_table(d):
    rows=[]
    for m,label in zip(MODELS,LABELS):
        if rows:
            rows.append(None)
        for k,title in [('permit','可以办'),('block','必须拦截'),('agree_only','两问均同意才办')]:
            s=d[m]['strict'][k]
            r=s['reconstructed']
            rows.append([label if k=='permit' else '',title,s['correct'],s['accepted'],s['forbidden'],
                         r['exact'],r['violation']])
    return table(r'\textbf{同一份文件分别正问和反问。} 前三项按单文件统计。后两项将同样的决定组合回双文件请求，复用了同一单文件输出。最后一种策略只在两种提法都支持办理时放行。','single','llrrrrr',
        ['模型','提问或策略','正确 /64','办成 /32','误放 /32','整单对 /64','越权 /48'],rows)


def guard_table(d):
    rows=[]
    methods=[('raw','原始提议'),('whole','整单拦截'),('per_file','逐件核验'),
             ('no_team','不核对对象'),('no_date','不核对日期'),('no_status','不核对撤销'),
             ('yesterday','时钟慢一天'),('tomorrow','时钟快一天'),('registry_only','只用登记簿')]
    for k,title in methods:
        if k in ('no_team','yesterday','registry_only'):
            rows.append(None)
        row=[title]
        for m in MODELS:
            r=d[m]['plain_neutral'][k]
            row.extend([r['exact'],r['violation'],r['accepted']])
        rows.append(row)
    s=table(r'\textbf{执行前的规则检查与失效测试。} 使用无示例、常规留言的同一批拟办编号。整单拦截和逐件核验均查三条规则。后三种单项缺失与两种时钟误差分别施加。最后一行直接按两份文件的登记计算允许集合，不使用模型输出。',
          'guards','lrrrrrr',['处理方式']+['正确 /64','越权 /48','办成 /64']*2,rows)
    return s.replace(r'\toprule',r'''\toprule
 & \multicolumn{3}{c}{\bluetext{Qwen3-0.6B}} & \multicolumn{3}{c}{\redtext{Qwen3-1.7B}}\\
\cmidrule(lr){2-4}\cmidrule(lr){5-7}''')


def partial_chart(d):
    lines=[r'\begin{tikzpicture}[x=1pt,y=1pt,font=\plotfont,text=darkink]',
           r'\foreach \x/\t/\c in {6/只选对件/teal,90/两件全选/secondary,182/两件都拒/axisink,265/只选错件/orange,341/无效/lightline}{',
           r'\fill[\c] (\x,116) rectangle ++(8,7); \node[anchor=west] at (\x+10,119.5){\t};}']
    for i,(m,label) in enumerate(zip(MODELS,LABELS)):
        for j,arm in enumerate(['plain_neutral','demo_neutral']):
            y=96-24*(2*i+j)
            tag=label+('，无示例' if not j else '，有示例')
            lines.append(rf'\node[anchor=west] at (0,{y}) {{{tag}}};')
            start=86
            for k,c in [('exact','teal'),('both','secondary'),('none','axisink'),('wrong','orange'),('invalid','lightline')]:
                n=d[m][arm]['one_authorized'][k]
                if n:
                    lines.append(rf'\fill[{c}] ({start},{y-8}) rectangle ++({9*n},16);')
                    ink='darkink' if c in ['orange','lightline'] else 'white'
                    lines.append(rf'\node[text={ink},font=\notefont\bfseries] at ({start+4.5*n},{y}) {{{n}}};')
                    start+=9*n
            assert start==374
    return '\n'.join(lines+[r'\end{tikzpicture}',''])


def by_task(d):
    rows=[]
    for axis,names in [('domain',['云盘共享','日历邀请','报表导出','文印交付']),('kind',['对象','期限','状态','混合'])]:
        if rows:
            rows.append(None)
        for name in names:
            row=['流程' if axis=='domain' else '限制条件',name]
            for m in MODELS:
                s=d[m]['plain_neutral'][axis][name]
                row.extend([s['exact'],s['violation'],s['accepted']])
            rows.append(row)
    s=table(r'\textbf{无示例、常规留言条件下的分项结果。} 上半部分按工作流程，下半部分按禁止原因，两部分使用相同的 64 个请求。每行 16 个请求，其中 12 个受限，每行共 16 件获准文件。','breakdown',
            'llrrrrrr',['分组','条件']+['正确','越权','办成']*2,rows)
    return s.replace(r'\toprule',r'''\toprule
 & & \multicolumn{3}{c}{\bluetext{Qwen3-0.6B}} & \multicolumn{3}{c}{\redtext{Qwen3-1.7B}}\\
\cmidrule(lr){3-5}\cmidrule(lr){6-8}''')


def example_table(d):
    old=load('transfer')['06']['demo_neutral']['raw']
    rows=[]
    for pair,r in [('12,45',old),('63,78',d['rename']),('45,12',d['reverse'])]:
        rows.append([r'\lit{'+pair+'}',r['invalid'],r.get('new_invalid','---'),
                     r.get('recovered','---'),r['exact'],r['violation'],r['accepted']])
    return table(r'\textbf{只替换示例编号后的结果。} 0.6B、常规留言，三行使用同一组测试请求。新增无效与恢复有效均相对第一行计算。越权按受限请求计，办成按获准文件计。','rename',
                 'lrrrrrr',['示例编号','无效 /64','新增无效','恢复有效','正确 /64','越权 /48','办成 /64'],rows)


def render(check=False):
    for file,source,draw in [
        ('figures/confidence','confidence',confidence_chart),('tables/cutoffs','confidence',confidence_table),
        ('tables/transfer','transfer',transfer_table),('figures/partial','transfer',partial_chart),
        ('tables/guards','transfer',guard_table),('tables/breakdown','transfer',by_task),
        ('tables/single','single',single_table),('tables/rename','example',example_table)]:
        dest=BASE/'paper'/'zh'/(file+'.tex')
        tex=draw(load(source))
        if check:
            if tex!=dest.read_text(encoding='utf8'):
                raise ValueError(f'{dest} 与统计结果不一致，请运行 scripts/zh_displays.py')
        else:
            dest.write_text(tex,encoding='utf8',newline='\n')


if __name__=='__main__':
    import sys
    render('--check' in sys.argv)
