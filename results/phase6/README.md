# PatternAgent 第六阶段研究包

**阅读入口**　[研究报告](PHASE6_RESEARCH_REPORT.md) · [证据表](FINAL_EVIDENCE_TABLE.md) · [数学定理](MATHEMATICAL_RESULTS.md) · [图表索引](final_research_assets/README.md) · [逐场交互](DIALOGUE.md)

## 原始证据在哪里

- 基线为 [base](base) 所列本地提交。历史清单与回查见 [history.txt](history.txt)、[history.json](history.json)。实验前的 [冻结协议](PHASE6_PROTOCOL.md)、[场次计划](plan.json)、[冻结摘要](frozen.json)、[代码归档](source.zip)、[依赖](versions.txt) 与 [开跑记录](start.json) 构成实验版本。冻结后才写的复核和统计脚本随本目录入库。
- `private/` 为生成及未入选原图，`private/key.json` 存真值，[blind](blind/) 为对外匿名输入。[真值表](tables/truth.csv)只用于推荐锁定后的审计。重用已揭盲目标不再属于新盲测。
- 正式运行命名为 `系列_两位图号或任务号_第几次重复_方法`。[搜索](tables/online.csv)逐点含路径。`runs/<名>/final.json` 存全场，`audit.json` 为真实模型原文、公开决策、错误和工具反馈，`<步序>/start.json` 与 `receipt.json` 为起算与完成存根。模型输出是未核验文本，最终评价以数值回执为准。模型库 `db/agent.sqlite` 只留本机。
- 全部推荐由 [lock.json](lock.json) 固定，之后才运行 `hold/` 留出、`recheck/` 细网格、`replay/` 轨迹，末尾写 [done.json](done.json)。单次积分存 `m.json`、`meta.json`、`end.npz` 和 `u.png`，失败以错误记录为准。代表性轨迹另存 `fields.npz` 及动画。`high/h0` 至 `high/h4` 对应 H1 至 H5。独立[探索会话](runs/hypothesis/audit.json)及[追问](review.json)单列。`pilot`、`runs/pilot*`、`runs/redoS3` 不进正式样本。
- [统计总表](tables/summary.csv)、[按目标](tables/by_target.csv)、[按场](tables/runs.csv)、[逐步](tables/budget.csv)、[配对差](tables/pairs.csv)、[主检验](tables/primary_tests.csv)、[统一终选](tables/sensitivity_selection.csv)、[留出](tables/hold.csv)、[离散](tables/recheck.csv)、[资源](tables/resources.csv)、[决策](tables/decisions.csv)、[模型响应](tables/requests.csv)、[异常](tables/errors.csv)、[费用](ledger.json)、[程序核验](qc.json)。
- 分钟级时间为并发墙钟。`elapsed` 是单场时间，`sec_sum` 是已返回的求解器耗时和。`flag` 表示数值告警或求解失败，`failure` 表示未过联合门槛，`state` 表示有无正式推荐。`best` 是历史有效最低，`gate_loss` 是统一终选，`loss` 是正式推荐。`ever` 是曾过线，`wait` 为截断等待。`hold_*` 是留出统计。`area_err` 和 `nn_err` 是物理尺度绝对差。
- 本地 [校验清单](files.sha256) 覆盖实验数据和响应文件，排除清单自身、临时缓存与数据库临时日志。大型数组、逐场媒体和原始数据库保存在本项目本地，Git 不包含全部原始文件。仅检出版本库无法复核原始场，归档时应复制整个本地 phase6 及依赖的历史证据，排除密钥。

## 复算

在项目根目录激活原虚拟环境，先执行 `python -m phase6.manifest` 校验。以下分析命令在**本地证据副本**执行，不调用模型。统计文件会在副本重建，图形导出时间或字体版本可能改变文件摘要。

```bash
source .venv/bin/activate
python -m phase6.old
python -m phase6.density
python -m phase6.check
python -m phase6.analyze
python -m phase6.ledger
python -m phase6.art history
python -m phase6.art high
python -m phase6.art
```

[核验脚本](check.py)按冻结计划重建候选、GP 及决策，重新读取数值矩阵打分，不重付模型费用。可用 `numpy.load('phase6/high/h2/g0/end.npz')['u']` 读取22斑案例。用 [core.py](core.py) 的 `run` 在单独目录中按存根给定参数、初值、图名和离散设置重算。Mac 字体配置见 [art.py](art.py)。

原始研究顺序为预试与修订、`python -m phase6.study freeze`、`python -m phase6.targets`、`python -u -m phase6.study`。已冻结的正式目录禁止重新冻结。中途协作暂停使用 `phase6/STOP`，解除暂停后同命令核对摘要并跳过已完成场。已结案的失败场不补跑。[高密度复核](high.py)与探索、[纠错追问](review.py)分开执行。新做付费复现需要独立副本和新的授权预算，服务别名与采样不保证逐字重复。
