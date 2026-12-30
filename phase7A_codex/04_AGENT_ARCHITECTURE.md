# PatternAgent 的实际执行机制

![系统图](figures/18_architecture.png)

## 职责与边界

人类研究者确定逆问题、模型、研究优先级、预算与公平性要求。Codex 编写并冻结面板、组织提问、运行检查和统计、独立审查。PatternAgent 是包括会话、模型、工具、反馈和核验的整个系统。DeepSeek 在允许的函数集内生成工具名、参数、批次和公开理由，并依据反馈选择下一步。Python 执行数值算法、封存结果、实施预算和统计规则。模型选 bayes 时，实际最大化 EI 的是程序。人类读者不能把所有求解次数都记入模型自主选点。

## 两种入口

通用入口用 [Agent.send 与 loop](references/source/patternagent/agent.py.txt)。Python、CLI、FastAPI 与网页共用 Agent。任务合同通过 [goals](references/source/patternagent/goals.py.txt) 对原文、上传图和选项做规则识别，确定任务类别、最小工作量、目标版本和 baseline。系统消息写入方程、公开 reason、允许的输出结构、可用图片、预算和合同。math 变体提示稳定性先验，plain 变体过滤先验。模型解释剩余语义，未实现普适的自然语言到数学公式编译器。

SQLite 的 sessions/jobs/events/experiments/usage 记录会话、合同与回答、请求事件、带序号回执和计费。通用入口读取结构记忆，默认传最近4条历史摘要。搜索与改进时剔除相应复核摘要中的留出信息，要求最佳参数复验时可取固定验证集最低风险者。历史查询可回看失败、未核验任务和假设。图像在本机转成数值特征。核验经 evidence、verdict 和 formulas 处理，候选、字段、实验条件、目标和矩阵摘要由程序校对。

正式研究面板直接配置消息并调用同一 loop，以各阶段独立数据库和场内历史限制信息。尤其[第六阶段](references/source/phase6/trial.py.txt)的目标、特征、动作集合与预算在模型请求前确定。模型只看待解决问题所允许的特征和实验回执。盲图真参数只供生成与揭盲统计。网页日常库 results 不自动列出这些会话。面板替代通用 judge，核验范围有所收窄。早期版本见迭代表。

## 工具目录

通用工具各有必填 reason。以下 θ=(a,b,d)，数值选项为 n、dt、T、eps，ID 指本会话实验。精确字段、可选值、默认值见[17个函数的 JSON Schema](references/tools.json)及[实现](references/source/patternagent/tools.py.txt)。可用性受任务与变体约束。

|函数|输入与调用条件|回执功能|
|---|---|---|
|compute_equilibrium|a,b 正|正齐次平衡|
|compute_jacobian|a,b 正|平衡处矩阵|
|check_turing_conditions|θ，开放理论工具|ODE、区间、模态、最快峰|
|predict_wavelength|θ|连续及允许波长，依失稳条件|
|compute_dispersion_relation|θ，1至100个非负 k|对应增长率|
|solve_pde|θ、数值选项、可选延时和种子|积分、登记场、特征、误差和告警|
|analyze_target_image|上传图，极性|本地提取几何和谱|
|extract_pattern_features|ID|读取已存特征|
|compare_patterns|ID、use_image|与目标逐项比较|
|evaluate_loss|ID、use_image|重算损失与分项|
|run_parameter_search|范围、方法、1至24次、种子、先验开关及数值设置|随机、网格、局部或贝叶斯搜索的实际回执|
|test_robustness|ID、2至20个新种子、review|留出样本及可选复核|
|review_candidate|ID|验证种子、细网格、半步长|
|compare_candidates|本轮ID、合同基线|统一条件的配对评价|
|query_experiment_history|limit 1至30|历史、版本、候选和失败信息|
|visualize_results|ID|场、动画、数据引用|
|export_report|当前任务|报告引用|

研究专用接口按阶段安装，名称与通用工具不同。

|面板|工具输入与实际输出|
|---|---|
|第四阶段|theory(points) 至多10点的线性分析，experiment(points 或 method,n,bounds,prior,wavelength) 回传求解结果，image() 读取匿名目标。fit(columns) 返回分块误差、系数和最坏点。scan() 读取预计算理论扫描，screen 按数量及范围预筛候选。见 [live](references/source/phase4/live.py.txt)、[开发](references/source/phase4/predict.py.txt)、[配对](references/source/phase4/paired.py.txt)。|
|第五、六阶段自由组|history() 读本场，search(points 或 method,n,bounds,screened) 执行一批，prior(points) 返回下一池预览与至多3点分析。以各场 schema 为准，B0 无 prior，B1 只有理论，B2 可查预测与 pred。|
|严格 S3|act(step,method,reason) 每轮一个动作，返回实际点与下一序号，四个公共点后共8步。|
|高密度追问|inspect 读取已完成复核摘要，核对第10点，不开放追加积分。[追问](references/source/phase6/review.py.txt)|

## 真实决策与控制

调用 DeepSeek 兼容 Chat Completions 的函数接口。第六阶段 deepseek-flash，关闭思考，单请求最多4096输出 Token，非流式，重试性异常最多合计3次尝试。按请求预留预算，成功后按回包结算。历史回包不能锁定服务端权重版本。请求日志与公开回复见[案例](05_AGENT_RESEARCH_CASES.md)。

函数参数经验证，执行后以 tool 消息返回。模型可更换搜索器、候选或边界，B 组也可提前结束。最近8次内相同签名超过3次、连续4次工具错误、反复提交不合规答案、预算或会话过长均可能中止。S3 使用强制函数选择，首4点后只可在 pred、space、local、bayes、random 中调度。P2 排序由程序统一执行。A 与 S 组从无告警点联合优先再最低损失，平局取最早。B 按模型提交的合法本场序号终选，模型可错过更优点。

可复用策略包括理论预筛、基于历史反馈的局部细化、GP-EI、分块验证、候选锁定和配对留出。它们分布在函数、面板和实验脚本中。未见独立 Skill 注册执行器、自动训练策略、跨实验自更新知识库或通用定理证明器。模型反思的证据来自行为变化与公开说明。序号通过校验仍可能伴随错误文字，见案例三。
