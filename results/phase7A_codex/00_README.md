# Phase 7A　PatternAgent 技术审查资料包

审查日期 2026-12-22，原始基线 31cfcfe。请先读[技术总报告](14_FINAL_TECHNICAL_REPORT.md)和[交接说明](15_HANDOFF_TO_GPT_WORK.md)。交付对象为论文审查者及写作者，历史模型输出保留原貌，纠正写在案例与审查表内。

|范围|文件|
|---|---|
|问题与数学|[01 项目](01_PROJECT_OVERVIEW.md) · [02 定理](02_MATHEMATICAL_RESULTS.md) · [03 预测](03_EMPIRICAL_FORMULA.md)|
|系统与历史|[04 架构](04_AGENT_ARCHITECTURE.md) · [05 案例](05_AGENT_RESEARCH_CASES.md) · [06 迭代](06_SIX_PHASE_ITERATIONS.md)|
|实验|[07 结果](07_EXPERIMENTAL_RESULTS.md) · [08 统计](08_STATISTICAL_AUDIT.md) · [09 数值](09_NUMERICAL_METHODS.md)|
|结论控制|[10 创新与限制](10_INNOVATIONS_AND_LIMITATIONS.md) · [11 证据](11_EVIDENCE_TABLE.md) · [12 审查](12_TECHNICAL_AUDIT.md) · [13 课程](13_COURSE_REQUIREMENT_REVIEW.md)|
|交付|[14 总报告](14_FINAL_TECHNICAL_REPORT.md) · [15 交接](15_HANDOFF_TO_GPT_WORK.md) · [图册](figures/README.md)|

## 离线复算

将包复制到可写目录，在包内运行。前三条只需 Python 3.11+ 与 NumPy，重建统计、验证原公式和逐场推荐，并独立分类544个参数。最后一条需要 Matplotlib 和可用中文字体。所有生成表在 tables 内，图在 figures 内。建议先核对文件校验清单，再在副本执行，绘图时间戳和字体会改变二进制摘要。

```bash
python3 -B plot_scripts/statistics7.py
python3 -B plot_scripts/portable.py
python3 -B plot_scripts/spectrum.py
python3 -B plot_scripts/draw.py
```

完整终场复核需原项目本机数据与原环境。`phase7A_codex` 与 `phase6` 同级，在项目根用以下命令。脚本只向7A目录写复算材料；使用已有 NumPy、SciPy、Pillow、scikit-image 及项目依赖，[原环境](references/versions.txt)可查。原源码快照为文本供阅读。包中不附多GiB全量浓度矩阵、工作台数据库或凭据。

```bash
.venv/bin/python -B phase7A_codex/plot_scripts/full_check.py
.venv/bin/python -B phase7A_codex/plot_scripts/rebuild.py
.venv/bin/python -B phase7A_codex/plot_scripts/statistics7.py
.venv/bin/python -B phase7A_codex/plot_scripts/portable.py
.venv/bin/python -B phase7A_codex/plot_scripts/spectrum.py
.venv/bin/python -B phase7A_codex/plot_scripts/cases.py
.venv/bin/python -B phase7A_codex/plot_scripts/verify.py
```

## 数据约定

CSV 以 UTF-8 读取，部分原表带 BOM。场名含系列、任务号、重复号和方法，步骤从1起算。trials 为逐点回执，jobs 为场级汇总，hold 为每个成功推荐的5次复验。hit 是联合门槛，exact 是合法计数相等，fail 是无推荐，gate 为统一终选损失，param 是最大分量相对误差。缺测留空。contrasts 中 penalty、paired、common 分别表示冻结、双方提交、统一终选。tables 内 phase 前缀文件为原表摘录，原路径由交接说明解释。file_index 是原始目录扫描指纹，排除隐藏目录和缓存；相同文件在多份校验表中可能重复。完整审查方法、可复现边界与风险见12。

## 代表性原始矩阵与校验

三个案例附有原始双分量终场，位于 `verified_dialogues/fields/`。文件名中尾部序号0为推荐点，1至5对应前两案留出。使用 NumPy 读取 end.npz 的 u、v 数组，对照同前缀 m.json 的 digest 和 seed。完整性检查可在包根执行 `shasum -a 256 -c SHA256SUMS`。另可用 `python3 -B plot_scripts/package_check.py` 在临时目录复算五张表并核对文档链接，需要 Pillow 和 NumPy。表格逐字节检查以原依赖和平台为准，其他数值库可能产生浮点末位差异。
