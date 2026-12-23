"""为中文稿生成快速编译的 Overleaf 工程。需要本地 XeLaTeX、latexmk、BibTeX 和 pypdf。"""
from argparse import ArgumentParser
import hashlib
from pathlib import Path
import subprocess
import tempfile
from zipfile import ZipFile
from io import BytesIO
import re
from pypdf import PdfReader, PdfWriter
from package import ROOT, package, save

NAME = 'AI-Safety-Overleaf-ZH-v4'
GRAPHS = ('overview', 'layouts', 'checkpoints', 'fourstates', 'crossed', 'confidence', 'partial')
EXPORT = r'''
\newbox\figbox
\newcommand{\exportfigure}[1]{%
  \setbox\figbox=\hbox{\ignorespaces\input{figures/#1}\unskip}%
  \dimen0=\dimexpr\ht\figbox+\dp\figbox\relax
  \shipout\hbox{\special{papersize=\the\wd\figbox,\the\dimen0}\raise\dp\figbox\box\figbox}%
}
\begin{document}
\hoffset=-1in \voffset=-1in
'''
SETUP = r'''
% 不改图时直接插入矢量图。只重绘有改动的图。
\newif\ifneedtikz
\ExplSyntaxOn
\newcommand{\WhenChanged}[3]{
  \str_if_eq:eeF { \file_mdfive_hash:n {#1} } {#2} {#3}
}
\ExplSyntaxOff
\newcommand{\CheckGraph}[2]{%
  \WhenChanged{tikz/#1.tex}{#2}{%
    \needtikztrue\expandafter\def\csname redraw@#1\endcsname{1}}}
\newcommand{\PaperGraph}[2]{%
  \ifcsname redraw@#1\endcsname
    \input{tikz/#1}%
  \else
    \includegraphics[page=#2]{graphics.pdf}%
  \fi}
'''
HOOK = r'''
\ifneedtikz\usepackage{tikz}\fi
% 仅首次运行预填编号。第二次起由当前项目的 aux 正常管理。
\makeatletter
\AtBeginDocument{%
  \ifdefined\initialisedpaper\else\input{initial-labels}\fi
  \immediate\write\@auxout{\string\gdef\string\initialisedpaper{1}}}
\makeatother
'''
BIB = r'''\iflivebib
  \bibliographystyle{iclr2027_conference}
  \bibliography{references}
  % 首轮还没有 bbl 时先保持文献页的版面，后续轮次使用实际的 BibTeX 结果。
  \IfFileExists{\jobname.bbl}{}{\input{bibliography}}
\else
  \input{bibliography}
\fi'''
INTRO = r'''
## 快速编译版

上传本 ZIP 作为新项目，主文件选 `main.tex`，编译器选 **XeLaTeX**，使用正常编译模式。不要打开只显示空白图框的草稿模式。

- 修改正文和表格时直接编辑 `sections/` 和 `tables/`。若从第四版普通包迁移，可把自己改过的同名章节与表格复制过来。署名、课程信息等修改单独合并到新的主文件中。
- 七幅图集中在 `graphics.pdf`。改图请编辑 `tikz/` 中对应的源文件，编译时只重绘变动的图。`figures/` 内是自动选择图片的入口。如果改过全局配色等样式，在主文件开启 `\livefigurestrue` 以重绘全部图片。
- 默认读取已按 ICLR 样式生成的 `bibliography.tex`。改动 `references.bib` 后自动启用 BibTeX。如果只改变正文引用并希望重排或移除未引用的条目，在主文件开启 `\livebibtrue`。
- `initial-labels.tex` 仅在首次编译时提供现成的图表与文献编号。后续正常更新交叉引用。插入图表或文献时可能需要多跑一轮。
- 保留本工程的主文件和样式入口。旧工程可留作备份。重新启用全部图表或 BibTeX 时，编译可能比默认模式更慢。
'''


def run(folder, *cmd):
    proc = subprocess.run(cmd, cwd=folder, capture_output=True)
    if proc.returncode:
        raise RuntimeError((proc.stdout + proc.stderr).decode('utf8', 'replace')[-1200:])


def file_id(content):
    # Match LaTeX's file_mdfive_hash for change detection only.
    return hashlib.md5(content, usedforsecurity=False).hexdigest().upper()


def graphics(folder, main):
    pre = main.split(r'\begin{document}', 1)[0].replace(r'\anonymouscoursetrue', r'\anonymouscoursefalse')
    source = pre + EXPORT + '\n'.join(r'\exportfigure{'+name+'}' for name in GRAPHS)
    (folder/'export.tex').write_text(source + '\n' + r'\end{document}', 'utf8', newline='\n')
    run(folder, 'xelatex', '-no-shell-escape', '-halt-on-error', '-interaction=nonstopmode', 'export.tex')
    src = PdfReader(folder/'export.pdf')
    if len(src.pages) != len(GRAPHS):
        raise ValueError('Figure count mismatch')
    output = PdfWriter()
    for page in src.pages:
        if '/Annots' in page or '/Metadata' in page:
            raise ValueError('Unexpected figure annotations or metadata')
        output.add_page(page)
    output.metadata = None
    buf = BytesIO()
    output.write(buf)
    return buf.getvalue()


def generate(folder, files):
    main = files['main.tex'].decode()
    files['graphics.pdf'] = graphics(folder, main)
    aux = (folder/'main.aux').read_text('utf8').splitlines()
    labels = [s for s in aux if s.startswith((r'\newlabel{',r'\bibcite{'))]
    if not labels or not any(s.startswith(r'\bibcite{') for s in labels):
        raise ValueError('Missing cross references')
    files['initial-labels.tex'] = ('\n'.join(labels)+'\n').encode()
    files['bibliography.tex'] = (folder/'main.bbl').read_text('utf8').encode()
    setup = [SETUP]
    for n, name in enumerate(GRAPHS, 1):
        entry = 'figures/'+name+'.tex'
        original = files[entry]
        files['tikz/'+name+'.tex'] = original
        files[entry] = (r'\PaperGraph{'+name+'}{'+str(n)+'}%\n').encode()
        setup.append(r'\CheckGraph{'+name+'}{'+file_id(original)+'}')
        setup.append(r'\iflivefigures\needtikztrue\expandafter\def\csname redraw@'+name+r'\endcsname{1}\fi')
    setup.append(r'\WhenChanged{references.bib}{'+file_id(files['references.bib'])+r'}{\livebibtrue}')
    files['fast-setup.tex'] = ('\n'.join(setup)+HOOK).encode()
    style = files['style.tex'].decode().replace('etoolbox,tikz','etoolbox,xcolor')
    files['style.tex'] = (style+'\n'+r'\input{fast-setup}'+'\n').encode()
    main = main.replace(r'\input{style}',r'''% 默认自动检测单图和文献库的修改。需要强制重绘或重跑 BibTeX 时改成 true。
\newif\iflivefigures
\livefiguresfalse
\newif\iflivebib
\livebibfalse
\input{style}''')
    old = '\\bibliographystyle{iclr2027_conference}\n\\bibliography{references}'
    if old not in main:
        raise ValueError('Bibliography block changed')
    files['main.tex'] = main.replace(old, BIB).encode()
    readme = files['README.md'].decode().splitlines()
    readme[2] = INTRO.strip()
    files['README.md'] = ('\n'.join(readme)+'\n').encode()
    return files


def build(template, out):
    out.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        package(template, d)
        with ZipFile(d/(NAME+'.zip')) as src:
            files = {k:src.read(k) for k in src.namelist()}
            src.extractall(d)
        run(d,'latexmk','-xelatex','-interaction=nonstopmode','-halt-on-error','main.tex')
        log = (d/'main.log').read_text('utf8',errors='replace')
        if re.search('undefined references|undefined citations|multiply defined|Missing character',log):
            raise RuntimeError('Original paper has unresolved references or characters')
        save(out/(NAME+'-fast.zip'),generate(d,files))


if __name__=='__main__':
    args = ArgumentParser(description=__doc__)
    args.add_argument('--template', type=Path)
    args.add_argument('--out', type=Path, default=ROOT/'dist')
    opts = args.parse_args()
    build(opts.template, opts.out)
