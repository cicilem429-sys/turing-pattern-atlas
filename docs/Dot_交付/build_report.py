#!/usr/bin/env python3
"""Render the local Markdown review draft with XeLaTeX; no network or simulations."""
from pathlib import Path
import re, subprocess, sys, tempfile
root=Path(__file__).resolve().parent
src=root / "PatternAgent_课程总实验报告_审阅稿.md"
pdf=root / "PatternAgent_课程总实验报告_审阅稿.pdf"
out=[]
escmap={'\\':r'\textbackslash{}','&':r'\&','%':r'\%','$':r'\$','#':r'\#','_':r'\_','{':r'\{','}':r'\}','~':r'\textasciitilde{}','^':r'\textasciicircum{}','¥':r'\textyen{}','×':r'\ensuremath{\times}','→':r'\ensuremath{\to}','↓':r'\ensuremath{\downarrow}','≤':r'\ensuremath{\le}','≥':r'\ensuremath{\ge}','−':r'\ensuremath{-}','±':r'\ensuremath{\pm}','²':r'\ensuremath{{}^2}'}
def esc(s): return ''.join(escmap.get(c,c) for c in s)
def inline(s):
    out=[]
    pat = r"(\$[^$]+\$|"+chr(96)+r"[^"+chr(96)+r"]+"+chr(96)+r"|\*\*.+?\*\*)"
    for x in re.split(pat,s):
        if x.startswith('$') and x.endswith('$'): out.append(x)
        elif x.startswith(chr(96)) and x.endswith(chr(96)): out.append(r'\texttt{'+esc(x[1:-1])+'}')
        elif x.startswith('**') and x.endswith('**'): out.append(r'\textbf{'+inline(x[2:-2])+'}')
        else: out.append(esc(x))
    return ''.join(out)
preamble=r'''
\documentclass[11pt,a4paper,fontset=none]{ctexart}
\usepackage[top=18mm,bottom=19mm,left=23mm,right=23mm,headheight=15pt]{geometry}
\setCJKmainfont{Songti SC}
\setCJKsansfont{PingFang SC}
\setCJKmonofont{PingFang SC}
\usepackage{amsmath,amssymb,graphicx,booktabs,array,tabularx,caption,needspace,xcolor,fancyhdr,hyperref}
\definecolor{ink}{HTML}{102B41}
\definecolor{muted}{HTML}{476578}
\hypersetup{hidelinks,pdftitle={基于 PatternAgent 的反应扩散斑图逆向设计},pdfsubject={课程总实验报告审阅稿}}
\setlength{\parindent}{2em}\setlength{\parskip}{.24em}
\setlength{\abovedisplayskip}{6pt}\setlength{\belowdisplayskip}{6pt}
\renewcommand{\arraystretch}{1.25}
\newcolumntype{Y}{>{\raggedright\arraybackslash}X}
\ctexset{section={format=\Large\bfseries\color{ink},beforeskip=8pt,afterskip=6pt},subsection={format=\large\bfseries\color{ink},beforeskip=6pt,afterskip=4pt}}
\pagestyle{fancy}\fancyhf{}\fancyhead[L]{\small\color{muted}课程总实验报告}\fancyhead[R]{\small\color{muted}PatternAgent · 审阅稿}
\fancyfoot[C]{\small\color{muted}\thepage}\renewcommand{\headrulewidth}{.35pt}
\setlength{\emergencystretch}{3em}
\begin{document}
'''
out.append(preamble)
lines=src.read_text(encoding='utf-8').splitlines(); i=0; em=False; cover=True; count=0
while i<len(lines):
    l=lines[i]; i+=1
    if l=='<!-- pagebreak -->':
        if cover:
            out+= [r'\end{center}\clearpage\setcounter{page}{1}'];cover=False
        else: out.append('')
    elif l=='$$':
        out.append(r'\]' if em else r'\['); em=not em
    elif em: out.append(l)
    elif l.startswith('!['):
        m=re.fullmatch(r'!\[(.+)\]\((.+)\)',l); assert m,l
        cap, image=m.groups(); assert (root/image).is_file(),image
        out.append(r'\par\noindent\begin{minipage}{\linewidth}\centering\vspace{4pt}\includegraphics[width=.95\linewidth,height=.29\textheight,keepaspectratio]{'+image+r'}\par\smallskip{\small\color{muted}'+inline(cap)+r'}\par\vspace{4pt}\end{minipage}\par')
    elif l.startswith('|'):
        table=[l]
        while i<len(lines) and lines[i].startswith('|'): table.append(lines[i]);i+=1
        rows=[[c.strip() for c in m[1:-1].split('|')] for m in table]
        labels,*rest=rows; data=rest[1:]; count+=1; n=len(labels)
        assert all(len(r)==n for r in data)
        widths = {3:[.30,.35,.35],5:[.346,.198,.152,.152,.152],6:[.30,.14,.14,.14,.14,.14]}
        if labels[0].startswith('实验系列'): ws=[.19,.42,.13,.13,.13]
        elif labels[0].startswith('配对比较'): ws=[.34,.17,.13,.25,.11]
        elif labels[0].startswith('主图方法'): ws=[.35,.15,.13,.19,.18]
        elif labels[0].startswith('调度'): ws=[.26,.15,.13,.14,.16,.16]
        elif labels[0].startswith('轮次'): ws=[.22,.39,.39]
        elif labels[0].startswith('条件比较'): ws=[.19,.30,.51]
        elif n==2: ws=[.30,.70]
        else: ws=widths.get(n,[1/n]*n)
        spec=''.join(r'>{\hsize='+f'{x*n:.3f}'+r'\hsize\linewidth=\hsize\raggedright\arraybackslash}X' for x in ws)
        captions=['真实调度会话与留出核验','六轮研究与证据演进','第六轮实验系列和运行状态','主图片先验消融的结果','主比较及敏感性分析','严格同资源调度比较','初值与离散条件的泛化','原始证据的项目内位置']
        out.append(r'\par\smallskip\noindent\begin{minipage}{\linewidth}{\small\color{muted}表 '+str(count)+'　'+captions[count-1]+r'}\par\smallskip')
        row=lambda r:' & '.join(inline(x) for x in r)+r' \\'
        out.append(r'{\small\setlength{\tabcolsep}{4.5pt}\noindent\begin{tabularx}{\linewidth}{@{}'+spec+r'@{}}\toprule')
        out.append(' & '.join(r'\textbf{'+inline(x)+'}' for x in labels)+r' \\\midrule')
        out+=list(map(row,data)); out.append(r'\bottomrule\end{tabularx}}\par\end{minipage}\par\smallskip')
    elif cover and l.startswith('# '):
        out.append(r'\thispagestyle{empty}\begin{center}\vspace*{37mm}{\Huge\bfseries\color{ink}'+inline(l[2:].replace('的反应扩散','的\n反应扩散')).replace('\n',r'\\[4pt]')+r'}\par\vspace{9mm}')
    elif cover and l.startswith('## '):
        out.append(r'{\Large\bfseries\color{muted}'+inline(l[3:])+r'}\par\vspace{17mm}\rule{.68\linewidth}{.55pt}\par\vspace{12mm}')
    elif cover and l.strip(): out.append(r'{\large '+inline(l)+r'}\par\vspace{6mm}')
    elif l.startswith('## '): out.append(r'\Needspace{56pt}\section*{'+inline(l[3:])+r'}')
    elif l.startswith('### '): out.append(r'\Needspace{46pt}\subsection*{'+inline(l[4:])+r'}')
    elif m:=re.match(r'(\d+)\. (.+)',l):
        out.append(r'\noindent\hangindent=1.55em\hangafter=1\makebox[1.55em][l]{'+m[1]+'.}'+inline(m[2])+r'\par')
    else: out.append(inline(l))
out.append(r'\end{document}')
with tempfile.TemporaryDirectory(prefix=".print-",dir=root) as tmp:
    temp=Path(tmp); tx=temp/"draft.tex"; tx.write_text('\n'.join(out),encoding='utf-8')
    for i in range(2):
        run=subprocess.run(['/Library/TeX/texbin/xelatex','-no-shell-escape','-interaction=nonstopmode','-halt-on-error','-output-directory='+str(temp),str(tx)],cwd=root,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        if run.returncode:
            print(run.stdout[-6000:]);sys.exit(run.returncode)
    for item in run.stdout.splitlines():
        if 'Overfull' in item or 'Missing character' in item or 'Output written' in item: print(item)
    if any('Overfull' in l or 'Missing character' in l for l in run.stdout.splitlines()): raise SystemExit("Fix layout or glyph errors before publishing the PDF")
    rendered=temp/'draft.pdf'
    assert rendered.is_file() and rendered.stat().st_size>10000
    rendered.replace(pdf)
print(pdf)
