# 测试记录 · 2026-12-20

## 可复现的本地检查

|命令|结果|
|---|---|
|`python -m pytest -q`|18 项通过。FastAPI TestClient 对当前 httpx 依赖发出一条未来兼容性警告。|
|`ruff check patternagent scripts tests`|通过项目配置的导入和错误规则，开发工具 Ruff 0.17.8。|
|`node --check patternagent/web/app.js`|语法通过。|
|`python -m scripts.validate`|两组指定参数、早期增长率、三档空间和三档时间比较通过。|
|`python -m scripts.audit`|重读 24 个实际成功实验的 NPZ，检验时间轴与形状、有限性、配置、计数和损失。全部一致。|

单测覆盖理论根、零通量差分、常数解、图案旋转和低对比度、两轮协议、图片上传与下载、同源限制、调用/Token/费用/PDE 预算、重试、暂停/继续/停止、进程恢复、四种候选建议、普通组过滤和锁定目标检查。协议替身只在隔离临时库，不计入真实实验。

## 在线证据

实际 DeepSeek Flash 共 4 个会话，9 个任务，50 次 Chat Completions 请求、71 条结构化工具决策、443157 Token。按高峰价格合计估算 0.28482152 元，未确认预扣为零。模型列表检查另计，不消耗对话 Token。实际账单以平台为准。

|入口与任务|证据|
|---|---|
|Python 首次研究，CLI 同会话更正|[原始](results/6e7fbb6fd24d4079/audit.json) · [复核](results/851ae66d3bf849a6/audit.json)|
|CLI 逆设计、重复扰动及步长复验|[搜索](results/71170ce1c1b649c3/report.md) · [步长](results/f05e6463116149da/report.md)|
|HTTP 实际暂停、恢复、贝叶斯工具和同会话续问|[模拟](results/4658f02dfd764119/audit.json) · [续问](results/ff9183976ae14d58/audit.json)|
|HTTP 上传指定测试图，CLI 继续复验|[初筛](results/c3c4daaf94444e95/audit.json) · [高分辨率](results/14b429864d6f4251/report.md) · [更正](results/ae8b333e09544e86/report.md)|

真实 HTTP 状态返回 pausing → paused → running → done。早期版本未单独保存每个控制事件，现已增加。浏览器核对了中文页面、数据表、搜索轨迹、目标与生成图、演化切换和重启后的会话。服务停机期间的轮询可能报连接失败，重载可恢复。真实发送通过 Python、CLI、HTTP 完成，未另以网页发送付费任务。主动停止与异常重试使用协议替身测试。

## 结论边界

实测 24 次生成有效场，另有 5 次候选在数值保护下中断，详情见[实验记录](EXPERIMENT_LOG.md)。未计入模型以外的独立验证和单元测试。没有对 Pro、Windows、长时间高并发、视觉模型、三维域或 Gray–Scott 做验证。条纹和迷宫有分型评分，尚未做系统逆设计评估。任何历史原文与核算表不一致，以原始矩阵复算和勘误为准。


## 2026-12-20 · V2

45 项测试通过，有一项测试客户端兼容性警告。原十一问后追加 CLI 与 HTTP 两次验收。原始调用和后续修订结果分开保存。 [第二轮验收](ACCEPTANCE_REPORT_V2.md)
