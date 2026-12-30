# checks：7B 派生数字与新图

本目录不是 Phase 7A 的全量审计，而是为最终论文独立复算的**精简**材料。

## 文件

| 文件 | 内容 |
|---|---|
| `verify_numbers.py` | 读取 7A `jobs.csv`、`classification.csv`、`contrasts.csv`、`target_pairs.csv`、`test120.csv`；独立重算 544 份推荐的雅可比、允许谱与 classic 标签；核对 549/544/5、521、19、42 对、120 场来源与三种口径；输出 JSON |
| `derived_numbers.json` | 上述脚本的本次输出；`trace_positive_cases` 是全部 19 例的参数/tr/μ*/λ*/g/N/K/loss/SSIM |
| `make_figures.py` | 从 7A 表格和 Phase 6 代表例的 `end.npz` 重绘新数据图 |
| `../figures/fig_trace19_dispersion.pdf` | 新图：544 推荐 trace/g 分类 + 19 例连续色散；含三代表峰标记 |
| `../figures/fig_trace19_patterns.pdf` | 新图：三代表终场 u（共享色标）；数字来自原始 `end.npz` |
| `../figures/fig_bound_check.pdf` | 附录图：随机可行参数上 μ*<r−1<√2−1 的检验 |
| `render/`（仅本次工作副本，不进入交付 zip） | 83 页逐页渲染 PNG 与检查用 6 页缩略图 |

## 复算命令

```bash
python checks/verify_numbers.py \
  --p7a /path/to/phase7A_codex \
  --phase6 /path/to/phase6 \
  --out checks/derived_numbers.json

MPLCONFIGDIR=checks/.mplcache python checks/make_figures.py \
  --p7a /path/to/phase7A_codex \
  --phase6 /path/to/phase6 \
  --derived checks/derived_numbers.json \
  --out figures
```

`verify_numbers.py` 的 544 行独立重算与 7A `classification.csv` 的 `trace`、`g`、`classic` 逐行一致（0 mismatch）。在 `trace_positive_cases` 中，19 个点的 `classic=0`、`trace>0`，且 `mu_star`、`lambda_star`、`g` 均来自推荐参数本身，没有使用模型的自然语言。

## 图的口径

- `fig_trace19_dispersion.pdf` 左图：全部 544 份有推荐场的 `trace` 与 `g` 散点。蓝点为 525 个经典判据成立（其中 502 联合达标、23 未达标）；橙点为 19 个无扩散迹为正且联合达标。右图：19 条连续色散 \(\sigma(\mu)\)，三条彩色为三代表（蓝=迹最小、绿=居中、橙=最大）；点线为各自 \(\mu_*\)，圆点为连续峰。
- `fig_trace19_patterns.pdf`：三个代表例的 \(u(x,T)\) 终场，\(96^2\)、\(T=300\)、同色标 \([0,3.7]\)；标题给出 \(\tr J_*\) 与 \(N/K\)。参数在正文表 9.4；三例完整参数、μ*、λ*、g、loss/SSIM 在正文表 9.3 与 `derived_numbers.json`。
- `fig_bound_check.pdf`：13,777 个满足 \(q<s^2\) 与 \(B>2s\sqrt d\) 的随机参数点；全部在 \(\mu_*=r-1\) 对角线下方；它不是证明，附录 A.4 才是证明。

## 注意

- 绘图脚本不会修改 7A/Phase 6 原文件。
- 如果不带原始项目路径，`verify_numbers.py` 无法运行；论文 PDF 与 `derived_numbers.json` 已随包给出，可以直接核对。
- 本次没有运行 549 场新 PDE，没有调用付费模型；全部“复算”是只读脚本。
