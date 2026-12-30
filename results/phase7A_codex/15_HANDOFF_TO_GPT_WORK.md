# 给独立审查与论文写作环境的交接

## 阅读顺序

先读[技术总报告](14_FINAL_TECHNICAL_REPORT.md)和[技术审查](12_TECHNICAL_AUDIT.md)，用[证据索引](11_EVIDENCE_TABLE.md)决定论断强度。再读[数学](02_MATHEMATICAL_RESULTS.md)、[经验式](03_EMPIRICAL_FORMULA.md)、[数值方法](09_NUMERICAL_METHODS.md)。写作实验章节之前阅读[统计](08_STATISTICAL_AUDIT.md)、[结果](07_EXPERIMENTAL_RESULTS.md)及[冻结方案](references/PHASE6_PROTOCOL.md)。模型活动引用[真实案例](05_AGENT_RESEARCH_CASES.md)。角色和工具见[架构](04_AGENT_ARCHITECTURE.md)。[图册](figures/README.md)逐图列出出处、用途和限制。

## 论断定位

- 02 第1节给无量纲化与积分恒等式，定理一给平衡及局部判据，定理二给线性化、Neumann本征基和开带，定理三给增长峰及波长严格下界，命题四给差分谱，命题五给观测压缩与损失性质。09 补足时间格式、线性放大和 EI。优先采用这些重推式，保留所有严格不等式。
- 03 的面积式和六变量式均是拟合。开发列集由模型提出，系数由程序拟合。模型选择分块MAE、普通留一和独立条件误差不可串成同一验证。第四阶段才是120场的生成阶段。独立测试有效参数28组。
- 主比较采用08第一、四行。两项敏感性必须注明事后。B1失败集中，45次搜索是15幅图，不应按45或225个独立图片做检验。S3自主执行360次动作，调度收益仍不确定。主目标、未知扰动、孪生图、数量任务分别报告。
- 第六阶段521次联合通过、23次有推荐未通过、5次无推荐。19次通过的推荐无扩散动力学已不稳定。不得改动原通过规则，也不得将所有成功图案称为经典图灵斑图。未证明严格参数多解、全局最优、斑数上限、非线性稳态或模型普遍优越。勿将项目内推演写成文献首创。
- 本包依据项目材料，未做系统外部文献检索。论文定稿需独立核对反应动力学、扩散失稳、数值方法和优化方法的原始出处，不把内部代码当成历史首创证明。

## 原始数据地图

以下路径以原项目根为基准，用[文件指纹](tables/file_index.csv)查原件。随包提供压缩后的统计数据和三个代表性案例。需要检查全部场时须同时挂载原项目。

|研究|原始位置|随包入口|
|---|---|---|
|一、二|`acceptance_v1/raw/`、`acceptance_v2/raw/`、`results/agent.sqlite`|[V1](tables/acceptance_v1_summary.csv)、[V2](tables/acceptance_v2_summary.csv)|
|三|`phase3/all.json`、`extra.json`（同目录）、`phase3/data/<ID>/fields.npz`、`phase3/checks/corrected.json`|[面积样本](tables/area3.csv)、[候选](tables/phase3_summary.csv)|
|四|`phase4/dev.json`、`phase4/test/<参数号>/<种子序号>/end.npz`、`phase4/hold/<图>/<方法>/<序号>/m.json`、`phase4/scale/`|[训练](tables/development.csv)、[全测试](tables/test120.csv)、[图像](tables/phase4_image_metrics.json)、[历史复算](tables/history.json)|
|五|`phase5/lock.json`、`phase5/runs/<场>/final.json`、`phase5/hold/<场>/<序号>/m.json`|[汇总](tables/phase5_summary.csv)、[方案](references/PHASE5_PROTOCOL.md)|
|六|`phase6/runs/<场>/<两位步骤>/receipt.json` 与同目录 end.npz、meta.json；场目录 final.json 与模型 audit.json；`phase6/db/agent.sqlite`|[计划](references/plan.json)、[推荐锁](references/lock.json)、[逐点](tables/trials.csv)、[逐场](tables/jobs.csv)|
|六验证|`phase6/hold/`、`recheck/`、`replay/`、`high/h0` 至 `h4`，均在 phase6 下|[留出](tables/hold.csv)、[复算](tables/fine.csv)、[高密度](tables/high.json)、[时间](tables/evolution.csv)|
|成本及模型|各阶段 SQLite 的 usage、events 表，工作台与正式实验分库|[任务索引](tables/api.csv)、[费用](references/ledger.json)、[案例事件](verified_dialogues/primary_04_1_B2.json)|

`references/source/` 为基线 Python 源码文本副本，用于审查。旧报告以 .txt 留存，其中原路径按历史目录解读。早期示例答案及历史假设可能已被纠正，以12的问题表与重新计算的数值为准。
