# 第四阶段复现指南

[研究报告](../PHASE4_RESEARCH_REPORT.md) · [冻结协议](PROTOCOL.md) · [工具及原答](DIALOGUE.md) · [全量数值索引](all.csv)

从项目根目录使用 `.venv/bin/python`。本次数据在独立的 `phase4` 下。运行基线见 [archive/base](archive/base)，本地起始源文件保留在 archive/patternagent，交付版本以本地提交为准。项目中的求解器默认仍为边长 40。area 与 nn 在非 40 域的原始特征文件采用参考边长 40 的尺度，汇总 CSV 已按真实域长换算，尺度研究只用数量。动画由原场按固定色标生成。

## 本机离线复查

先检查文件摘要。审计、图表和报告重建会重新写派生文件，建议在完整副本内执行。无需真实 API。macOS 制图使用苹方字体。

```bash
source .venv/bin/activate
shasum -a 256 -c phase4/archive/files.sha256
python -m phase4.replay
python -m phase4.replay diag/r/0
python -m phase4.audit
python -m phase4.fig
python -m phase4.tables
python -m pytest -q
```

- `all.csv` 的 path 相对 phase4。每个计算目录有 m.json、meta.json、end.npz 和 u.png。NPZ 为浮点终场 u、v。重点轨迹另含演化采样 fields.npz 与 GIF。重放可直接传 path。
- `jobs.csv` 按任务对应 logs 下的原始 JSON，包含模型消息、工具参数与反馈、用量及核验状态。rows.json 记录候选序号与求解 ID 对照。后续追问可包含先前工具反馈，计算次数按新增事件统计。verified 在专项协议中只核验本轮证据与候选索引，原始解释可能有误。实际任务问题和顺序以这些文件为准。
- `all.csv` 中的 hit 对指定图片或数量任务才有意义。成斑分类使用 test.json 的 form 和 features。专项密度按目标 20 辅助打分。独立复核不允许在看到留出后重新选择。测试数据、历史旧图、目标生成和模型搜索分别存储。
- `private` 为对智能体隔离的本地真值。上传副本仅在 db，使用随机名。数值工具不接受文件路径。logs 和 DIALOGUE 包含真实模型的研究说明与更正。模型没有获得读取工程目录的工具。图像反演完成前未发送真值。
- 终场、逐点文件、数据库、动画等仅保存在本机。转移实验请复制完整 phase4 和项目代码，不要复制 .env。全项目数据不应只依赖 Git 副本。

## 新实验与原件保护

切勿在原目录重启付费驱动。若日后要做新实验，使用干净项目副本和独立授权额度，保留三阶段只读训练文件，另建空的 phase4 数据与日志目录，仅放源码和协议。脚本按本次固定设计列出，编号与参数由新会话重新产生，结果会不同。带模型决策的步骤会产生费用。诊断及追问脚本含本轮特定证据与编号，不能套用到新实验。

1. core、target 复算旧基准，生成独立目标与核验真值。
2. live 的命令行入参为六个图代号 pqrstx，真实模型逐会话探索。robust 对六项追问，完成探索和选择。hold 才读取锁定 A、B、C 做复验和最终测试。
3. predict 通过模型调用拟合工具。锁定后 testmodel 评估。paired 使用相同目标和共同初值比较三组。
4. dense 参数 0、1 对应原盒和另行登记的扩展盒。domain 是独立高密和尺度复核。confirm、diagnose、timecheck、modes 分别对应新种子确认、敏感性、t 联合加密和 f8 模态诊断。
5. discuss 和 correct 为本轮复议。audit、fig、tables 处理已有数据。本次的财务记录在独立 SQLite 和 calls.csv，不包含模型端实际账单。
