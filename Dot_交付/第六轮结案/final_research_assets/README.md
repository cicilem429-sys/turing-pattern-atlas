# 最终课程图表与动画索引

所有图来自项目已有的正式/探索数值结果或明确标注的理论计算，未重新生成场或替换原样本。下列文件可直接插入报告；有 PDF 的图优先使用 PDF，浓度阵列属于嵌入位图。图像颜色不代表原参数值。各历史图使用当时协议，不能和第六阶段结果拼作同一独立样本。

|图号与下载|来源|数学含义、建议章节|
|---|---|---|
|01 [PNG](../../../phase6/final_research_assets/01_formation.png) · [PDF](../../../phase6/final_research_assets/01_formation.pdf)|[H3 标准场](../../../phase6/high/h2/g0/fields.npz)，六个时间采样，共用浓度色标|从均匀态微扰到有限时斑图；模型与数值方法|
|02 [PNG](../../../phase6/final_research_assets/02_space.png)|[第三阶段参数扫描](../../../phase3/figures/scatter.png)|参数变化与有限时图样类别；盆地与搜索设置|
|03 [PNG](../../../phase6/final_research_assets/03_dispersion.png) · [PDF](../../../phase6/final_research_assets/03_dispersion.pdf)|[色散计算](../../../phase6/art.py)、[定理二](../../../phase6/MATHEMATICAL_RESULTS.md)，同 \(a=.1,b=.9\) 对照 \(d=1,10\)|允许平方波数与连续失稳带，重根只画一次；数学模型|
|04 [PNG](../../../phase6/final_research_assets/04_wave.png)|[第三阶段波长图](../../../phase3/figures/wavelength.png)|波长尺度与实测数量；经验关系，非数量上界|
|05 [PNG](../../../phase6/final_research_assets/05_model.png) · [PDF](../../../phase6/final_research_assets/05_model.pdf)|[预测复验](../../../phase6/tables/predict4.csv)，第四阶段 120 场中 56 个符合条件|旧/新预测 MAE 1.140/.609；先验发现与冻结|
|06 [PNG](../../../phase6/final_research_assets/06_fifth.png)|[第五阶段六法](../../../phase5/figures/overview.png)|此前六法公平对照；研究动机，不能分离模型决策|
|07 [PNG](../../../phase6/final_research_assets/07_inverse.png) · [PDF](../../../phase6/final_research_assets/07_inverse.pdf)|[正式逐场](../../../phase6/tables/runs.csv)，目标准入编号00、05、10第一次重复|实算盲图反演，按图归一化；主结果示例，红标不达标|
|08 [PNG](../../../phase6/final_research_assets/08_priors.png) · [PDF](../../../phase6/final_research_assets/08_priors.pdf)|[主图汇总](../../../phase6/tables/summary.csv)、[配对区间](../../../phase6/tables/pairs.csv)|六组损失、搜索轨迹、先验对照；第三、四章|
|09 [PNG](../../../phase6/final_research_assets/09_actions.png) · [PDF](../../../phase6/final_research_assets/09_actions.pdf)|[S1–S3统计](../../../phase6/tables/summary.csv)、[主检验](../../../phase6/tables/primary_tests.csv)|同预算、同信息、同动作集合下的调度；第五章|
|10 [PNG](../../../phase6/final_research_assets/10_generalization.png) · [PDF](../../../phase6/final_research_assets/10_generalization.pdf)|[按目标汇总](../../../phase6/tables/by_target.csv)；15幅图每幅3次|独立盲图的各层泛化与个别失败；第六章|
|11 [PNG](../../../phase6/final_research_assets/11_similar.png)|[第四阶段近似解](../../../phase4/figures/alias.png)|不同参数的相似归一化输出；弱可辨识性，不是精确多解|
|12 [PNG](../../../phase6/final_research_assets/12_sensitivity.png) · [PDF](../../../phase6/final_research_assets/12_sensitivity.pdf)|[100次新初值](../../../phase6/tables/density.csv)、[延时](../../../phase6/tables/evolution.csv)|按组初值敏感性与延长终时的数值结果；第七章|
|13 [PNG](../../../phase6/final_research_assets/13_refine.png) · [PDF](../../../phase6/final_research_assets/13_refine.pdf)|[35场离散复核](../../../phase6/tables/sensitivity.csv)|典型20/22斑跨网格、步长与分割设置的敏感性；第七章|
|14 [PNG](../../../phase6/final_research_assets/14_cases.png)|[第五阶段真实案例](../../../phase5/figures/cases.png)|成功、失败及近似匹配的对照；案例和局限|
|15 [GIF](../../../phase6/final_research_assets/15_evolution.gif)|[H3 标准场](../../../phase6/high/h2/g0/fields.npz)，41帧|原始22斑轨迹，适合答辩动态展示；不代表细网格或稳态|

章编号指[本轮报告](../PHASE6_RESEARCH_REPORT.md)。[证据分级表](../FINAL_EVIDENCE_TABLE.md)给出是否用于结论和建议措辞。
