"""Render the new table and figure as editable LaTeX. Use --check to detect drift."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESIGNS = [('06','full'),('06','cyclic'),('17','cyclic'),('06','four'),('17','four')]


def paired_table(data, zh):
    if zh:
        caption = (r'\textbf{什么变化会让模型改选？} 固定场景，仅更换记录或仅更换菜单。'
                   r'“两端正确”指更换记录前后都答对。括号内为动作改变率。0.6B 的四种原题菜单包含在 24 种中。')
        heading = '模型 & 状态 & 菜单数 & 换记录后改选 & 两端正确 & 换菜单后改选'
    else:
        caption = (r'\textbf{What changes the decision?} Each pair differs in the record or the menu. '
                   r'Both right counts record pairs with two correct actions. The four original 0.6B menus are a subset of the 24.')
        heading = 'Model & States & Menus & Record flips & Both right & Menu flips'
    lines = [r'\begin{table}[htbp]', r'\centering', r'\caption{'+caption+'}',r'\label{tab:pairs}',
             r'\tableformat',r'\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}lrrrrr@{}}',
             r'\toprule', heading+r'\\',r'\midrule']
    def rate(d):
        n, k = d['pairs'], d['changed']
        return rf'{k:,}/{n:,} ({k/n*100:.1f}\%)'
    for i,(model,name) in enumerate(DESIGNS):
        d = data[model][name]
        if i == 0:
            lines.append(r'\rowcolor{lightblue}')
        if i == 3:
            lines.append(r'\midrule')
        lines.append(' & '.join(['0.6B' if model=='06' else '1.7B', str(len(d['states'])),
             str(d['layouts']),rate(d['record']),str(d['record']['both_correct']),
             rate(d['layout'])])+r'\\')
    return '\n'.join(lines+[r'\bottomrule',r'\end{tabular*}',r'\end{table}',''])


def crossed_chart(data, zh):
    labels = ([r'末行',r'字母 R',r'全发'] if zh else ['Last row','Letter R','Send both'])
    lines = [r'\begin{tikzpicture}[x=1cm,y=1cm,font=\sffamily\small]']
    for panel,m in enumerate(('06','17')):
        name, color = ('Qwen3-0.6B','inkblue') if m=='06' else ('Qwen3-1.7B','teal')
        lines.append(r'\begin{scope}[xshift='+str(6.75*panel)+'cm]')
        lines.append(r'\node[font=\sffamily\bfseries\small,text='+color+r'] at (2.40,1.03) {'+name+'};')
        for i,label in enumerate(labels):
            lines.append(rf'\node[anchor=east,text=darkink] at (-0.04,{-i*.59:.2f}) {{{label}}};')
        for j,(order,stats) in enumerate(data[m]['per_order'].items()):
            x = j*1.16+.58
            lines.append(rf'\node[font=\ttfamily\small,text=darkink] at ({x:.2f},.54) {{{order}}};')
            values = (stats['row']['4'], stats['letter']['R'], stats['action']['F'])
            for i,n in enumerate(values):
                assert stats['n'] == 144
                pct = n/stats['n']*100
                fill = f'{color}!{round(6+.94*pct)}!white'
                fg = 'white' if pct >= 59 else 'darkink'
                lines.append(rf'\node[fill={fill},text={fg},minimum width=1.12cm,minimum height=.55cm,inner sep=0pt] at ({x:.2f},{-i*.59:.2f}) {{{pct:.1f}\%}};')
        lines.append(r'\end{scope}')
    return '\n'.join(lines+[r'\end{tikzpicture}',''])


def render(check=False):
    for file,source,draw in [('tables/paired.tex','paired',paired_table),
                             ('figures/crossed.tex','crossed',crossed_chart)]:
        stats = json.loads((ROOT/'study'/(source+'.json')).read_text('utf8'))
        for lang in ('en','zh'):
            dest = ROOT/'paper'/lang/file
            latex = draw(stats,lang=='zh')
            if check:
                if latex != dest.read_text('utf8'):
                    raise ValueError(f'{dest} differs from the study. Run scripts/displays.py.')
            else:
                dest.write_text(latex, encoding='utf8', newline='\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--check', action='store_true')
    render(p.parse_args().check)
