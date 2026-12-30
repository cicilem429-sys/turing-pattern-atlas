# 论文证据索引

A 经典理论，B 本项目解析推导，C 经验拟合，D 数值观察，E 待证猜想。本表与第六阶段旧证据表字母语义不同。

|类与结论|证据、样本、复核|论文使用边界|
|---|---|---|
|A 齐次平衡与 ODE 判据|[定理一](02_MATHEMATICAL_RESULTS.md)，正参数，2500点数值复核|严格负迹，临界另论|
|A 有界图灵判据|[定理二](02_MATHEMATICAL_RESULTS.md)，方形零通量|严格开带须含允许值|
|B 连续峰位置和波长下界|[定理三](02_MATHEMATICAL_RESULTS.md)，1549个失稳样本数值旁证|径向线性峰，不推斑数上界|
|A/B 差分谱、观测信息损失|[命题四五](02_MATHEMATICAL_RESULTS.md)|场的非单射性不推出参数严格非唯一|
|C 面积律|[原表](tables/area3.csv)，18/29，留一1.580|经验基线|
|C 六变量模型|[开发](tables/development.csv)183组，[测试](tables/test120.csv)28组56场|条件MAE下降46.55%，密集层仅3场|
|C 域尺度近似|[拟合](references/scale_fit.json)，两参数组×5域×3重复|面积项1.4681，加入边界项后留一域MAE 1.326→1.284，证据弱|
|D 早期虚构与核验改进|[一](tables/acceptance_v1_summary.csv)、[二](tables/acceptance_v2_summary.csv)第六问|0场到8场，不能保证自由文字正确|
|D 三阶段数量试验|[重聚合](tables/history.json)各5个留出|10与15斑精确命中，25与30未达标|
|D 真参数更换扰动|[历史复算](tables/history.json)，k7、m2、f8各5次|4、1、1次通过；与反演候选分开|
|D 鲁棒候选异质性|[历史复算](tables/history.json)，6图×3候选×10|s 真值/鲁棒风险 .06947/.05592，r 为 .03885/.09719|
|D 五阶段六法|[原表](tables/phase5_summary.csv)与[复核](tables/history.json)，10目标|M5综合最低，M6留出通过最高，整体策略比较|
|D 经典先验与额外预测|[对照](tables/contrasts.csv)，15图×3重复|A1−A0跨零。经验排序有利，B2−B1受失败影响|
|D 严格调度|[配对](08_STATISTICAL_AUDIT.md)，135场|校正 p=.591，优势尚未确认|
|D 特征反演与布局、参数|[逐场](tables/jobs.csv)，主图270场|A2/B2各45次通过，恢复2和1次|
|D 未知扰动及离散|[配对](tables/phase6_pairs.csv)，6图及3对图|SSIM明显下降，跨精度效应样本小|
|D 弱可辨识性|[x](tables/phase4_image_metrics.json)、[04](05_AGENT_RESEARCH_CASES.md)|不同参数可产生相似图案|
|D 高密度|[离散](tables/sensitivity.csv)、[新种子](tables/density.csv)、[延时](tables/evolution.csv)，140场|H4/H5跨离散保持20，H3的22敏感|
|D 资源消耗|[账本](references/ledger.json)与[复算](tables/audit.json)|2199次为六阶段当轮含预试及探索，金额按费率估算|
|D 7A 机制审查|[逐场谱](tables/classification.csv)，544推荐|19个形态达标点无扩散已不稳定|
|E 初始频谱、边界与模态竞争|[原始猜想](verified_dialogues/hypothesis.md)|仅作机制讨论，单个模态能量未显示一致正关联|
|E 严格多解、稳态存在及数量上界|[数学范围](02_MATHEMATICAL_RESULTS.md)|不得作为已证结论|
