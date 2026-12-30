# Dot 交付

这个文件夹与原「图灵图谱」研究目录分开。原 Codex 建立的代码、正式实验记录、日志和冻结数据不复制、不移动。第六轮正式成绩仍为 549 场结案、544 场提交、5 场失败。

## Dot 单独完成的课程总报告

- [PDF 审阅稿](PatternAgent_课程总实验报告_审阅稿.pdf) · [Markdown 源稿](PatternAgent_课程总实验报告_审阅稿.md)
- [排版脚本](build_report.py) · [报告统计复核脚本](reaggregate.py)
- 以上四个文件从原「课程总报告_审阅稿」实际移到此处，和 `phase6` 的相对位置未变。报告引用原有实验结果，不代表 Dot 执行了这些正式实验。

## 第六轮结案：Dot 根据正式档案完成的交付

- [第六轮结案报告](第六轮结案/PHASE6_RESEARCH_REPORT.md) · [证据分级表](第六轮结案/FINAL_EVIDENCE_TABLE.md) · [图册索引](第六轮结案/final_research_assets/README.md)
- [资源账本](第六轮结案/ledger.json) · [分组资源表](第六轮结案/tables/resources.csv) · [统一终选敏感性](第六轮结案/tables/sensitivity_selection.csv) · [会话审计计数](第六轮结案/tables/audit_counts.csv)
- 这里是结案副本。原协议、数据、配图、日志与结案原件仍在 [原 phase6 目录](../phase6/README.md)；副本中需要的证据链接回原项目。Markdown 副本仅按位置调整链接，对照见[副本对照表](第六轮结案/副本对照.tsv)。[原文件校验清单副本](第六轮结案/files.sha256)仍以原项目根目录为基准，覆盖源档案而非这个交付目录。

## 后续修复：独立于正式实验

- [修复和复盘说明](后续修复与失败复盘/README.md) · [五场事后复盘](后续修复与失败复盘/failure_recovery.json) · [图00备选](后续修复与失败复盘/same_target_alternative.json) · [恢复脚本](后续修复与失败复盘/rebuild_failure_recovery.py) · [四个模块及回归测试的差异补丁](后续修复与失败复盘/reliability.patch)
- 这些是 Dot 后续工作快照，不是完整的可运行副本。请在 Mac 上的并列项目 [图灵图谱-PatternAgent-后续版本](../../图灵图谱-PatternAgent-后续版本/README.md) 运行说明里的命令；该工作目录保留原路径。复盘未补记正式通过，也未将修复应用到正式原项目。
