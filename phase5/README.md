# 第五阶段复查入口

先读 [正式协议](PHASE5_PROTOCOL.md) 和 [研究报告](PHASE5_RESEARCH_REPORT.md)。本目录所有 `python -m` 命令从项目根目录运行，使用现有 `.venv/bin/python`。仅在授权联网研究时需要本地 .env，以下离线复查不发 API 请求。完整复核需本机原始数据。

## 看一场实测

例如 [D1M5](runs/D1M5/final.json) 指 D 目标第 1 次重复、第 5 种方法。[真实消息](DIALOGUE.md) 将实验序号连接到模型决策。[审计原文](runs/D1M5/audit.json) 的 job.messages 保留对话，events 记录请求、模型返回、调用、核验与异常，schema 为可用工具。原始模型文字可能有误，不能作为计量依据。工具按 call 字段与 final.rows 一一关联或一对多关联。`direct` 表示模型直接指定，包含照抄先验预览的点，不能据此断言是独立发明的参数。

- `runs/D1M5/21/start.json` 是求解前的起算记录，`receipt.json` 是结果回执，`end.npz` 保存 u、v 终场，`meta.json` 包括求解条件、理论与离散诊断、特征和逐项损失。失败可能仅有错误记录。
- `replay/D1M5` 保存提交参数的 [动画](replay/D1M5/evolution.gif)、41 帧 fields.npz、终场和时间记录。动画不是全 6000 步逐步存盘。`hold/D1M5/0` 至 `4` 为五次新初值，`gridcheck/D1M5` 和 `half/D1M5` 为单因素数值复核。
- [封存清单](lock.json) 的 hash 针对原始 final.json。每个正式搜索结果与其配置严格对应。`M7` 仅为额外消融。`private/key.json` 是揭盲表，`private/字母/批号_序号` 包含未入选目标，`blind` 是交给 PatternAgent 本机上传接口的六幅图。远端只收到数值特征。旧参数排除清单取自 V1、V2、第三、第四阶段实验总表。
- [代码版本](base)、[源码快照](archive/snapshot.zip)、[冻结摘要](freeze.json)、[包版本](versions.txt)、[旧数据校验](archive/preserved.json)、[全量清单](archive/files.sha256)。根仓库仅保存代码、汇总、图、模型记录等，逐点目录、数据库和大体积数值文件留在本机。所有旧目录保持只读。

## 离线复核

```sh
source .venv/bin/activate
shasum -a 256 --quiet -c phase5/archive/files.sha256
python -m phase5.check
python -m phase5.results
python -m phase5.mechanism
python -m phase5.fig
python -m phase5.incidental
```

`check` 重新核验矩阵与推荐，对选中的贝叶斯点重建池与 EI，对限池点另用第四阶段逐点公式复算。后四条会重建衍生表、对话摘录与图。图形脚本按当前 Mac 字体设置。重新制图可能改变二进制文件哈希，应先验证清单。`python -m phase5.preserve` 只读旧清单并把核对结果写在本目录。

## 表的统计单位

- [逐场结果](tables/runs.csv)、[逐点求解](tables/search.csv)、[各留出种子](tables/hold.csv)、[原条件重放和数值复核](tables/controls.csv)。n 为实际求解次数，index 为提交序号，best_i 为有效最低损失序号，gate_i 为先联合达标再最低损失的序号，ever 表示曾经达标。censored=1 时 first 留空、wait 取24。elapsed 是续跑前后实测活动时段之和，pool_s 为 LHS 池构造与理论查询计时，续跑场只有最后一段该计时；EI 计算和调度等在总耗时内。sec、solver_s 是求解器成功返回的积分及诊断用时。时间均为秒。
- [逐场轨迹](tables/curves.csv)、[预算截面](tables/budget.csv)、[目标与密度分组](tables/summary.csv)、[成对场差值](tables/paired_runs.csv)、[目标聚类区间](tables/paired.csv)。空白代表无对应观察。左减右，lt、gt 计目标均值差正负方向的目标数，未作显著性检验。
- [留出特征分布](tables/hold_features.csv)、[模型误差分区](tables/prediction.csv)、[筛选分层](tables/screen.csv)、[分段增益](tables/stages.csv)、[机理分层](tables/regimes.csv)、[逐点诊断](tables/mechanisms.csv)。分段统计按实测点，模型分析仅限条件定义域，均为事后解释。
- [工具决策](tables/decisions.csv)、[调用与 Token](tables/calls.csv)、[请求延迟](tables/api_time.csv)、[低成本筛选](tables/pools.csv)、[异常](tables/errors.csv)、[资源分组](tables/cost.csv)。暂停前后若重复登记相同 call，摘要按同场同 call 去重，原始审计保留全部事件。pool_seed 对应 LHS，box 表示普通子盒，choice 为当步实际使用池的零基下标。

## 运行控制及故障记录

冻结前已完成预试验，修复了研究入口字段冲突及随机流重叠。正式实验开始后，macOS 大小写不敏感使 Z1 预试验在状态表中与 z1 重名。通过 STOP 暂停，把七个 Z1 目录完整移入 `pilot/runs`，将预试验图从独立原场副本保存在 `pilot/Z.png`，确认正式 `blind/z.png` 与生成器摘要相符。预试验回执的 runs/Z1 路径需加 pilot 前缀，不能按旧路径打开。此时正式 z1 六场均未起算。[暂停时间记录](pause.json) 含 11 场，前段用时估到最后一次写入，随后按原种子、原消息与原回执续跑。断点会重置进程内的短期重复调用计数和局部计时，故单独标记。没有更改协议、候选或预算。

`phase5.formal` 为付费控制器，不属于离线核验。它在启动时校验冻结摘要，跳过已完成场，按回执恢复进行中的实验，所有场结束才锁表。运行时创建 `phase5/STOP` 可协作暂停，当次计算结束再停。需要恢复时把 STOP 移到独立归档名再从项目根运行 `python -u -m phase5.formal`。正式运行已结束时无需续跑。只在空白独立副本中复现实验，保留冻结源码、协议、计划和原版参数排除表，先 `python -m phase5.targets` 再按授权运行控制器，切勿在同一目录重新运行 pilot 或重置计划。模型服务采样不锁定，不保证新调用路径完全相同。
