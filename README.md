# PatternAgent

[第四阶段反演报告](PHASE4_RESEARCH_REPORT.md) · [六幅盲图](phase4/figures/atlas.png) · [数据与复现](phase4/README.md)

[第三阶段预实验报告](PHASE3_RESEARCH_REPORT.md) · [斑图合集](phase3/figures/panel.png) · [评价协议](phase3/PROTOCOL.md) · [决策与实验记录](phase3/TRANSCRIPT.md)

**基于大语言模型智能体的反应扩散方程斑图逆向设计与参数优化研究**

Inverse Pattern Design and Parameter Optimization of Reaction–Diffusion Equations Using Large Language Model Agents

本地 CPU 研究工作台。DeepSeek 通过函数调用选择数学工具、提出参数并查看实际反馈。Python 执行 Schnakenberg 数值求解与图案测量。所有示例场都可以从原始浓度数组核查。

## V2 可信研究

[第二轮验收报告](ACCEPTANCE_REPORT_V2.md) · [真实交互和逐次斑图](acceptance_v2/TRANSCRIPT.md) · [V1 原件](ACCEPTANCE_REPORT_V1.md)

任务卡可查看目标、种子及完成条件。模型提交结构化结论，工具调用的理由仅供审计。正式回答由核验器使用数据库和原始场生成。核验通过只确认对应任务的证据，近稳态和推荐资格另看标记。

沿用会话会继承目标。通过 Python / HTTP 的 options.criteria 或 CLI 的 --criteria 提交新版本，填写 reason 以及当前版本所需的完整配置，省略项用默认值。下例会调用真实 API。

```bash
python -m patternagent chat --message '寻找均匀圆斑' --criteria '{"reason":"独立比较圆度偏好","kind":"spots","weights":{"circularity":3},"T":300,"n":96,"dt":0.05}'
```

搜索与自动加密、步长验证、留出复验均计入 PDE 预算。用“刚才的候选”延续上次选择，用“验证最佳参数的鲁棒性”查同目标完整验证集的最低风险候选。没有可比排名时，当前候选不能称为全局最优。新开留出后本轮不再调参。详细规则见 [架构](AGENT_DESIGN.md)。

## 现在使用

在 Finder 双击 `启动工作台.command`，或在本目录运行下方命令。已有服务运行时直接访问 [中文工作台](http://127.0.0.1:8765)，无需重复启动。端口被占用时看终端打印的新地址。仅绑定回环地址。关掉启动进程会结束服务，数据留在磁盘。

```bash
source .venv/bin/activate
python -m patternagent check
python -m patternagent serve
```

新机器先安装 Python 3.13，再在项目根目录执行以下命令。当前机器已经完成。在 .env 第一行填入个人密钥，避免粘贴到会话。环境变量优先级高于文件。

```bash
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp -n .env.example .env
chmod 600 .env
```

网页左栏管理历史会话，窄窗口用左上菜单。Enter 发送，Shift+Enter 换行。点击回答前的轮次按钮切换任务。右栏可看图像、动画、原始矩阵、逐项误差和决策记录。窄窗口向下滚动。图片会沿用到本会话后续轮次，换目标时上传新图或新建会话。图片按正方形居中裁剪，上传时请保留完整花纹。图片原始字节不进入模型请求，任务文本、工具反馈和图像数值特征会送往 DeepSeek。锁定图片默认指标可防止模型额外加权。

在“模型与预算”中可选模型、先验、单任务调用次数、Token、费用和 PDE 尝试次数。默认除费用外均不另设总次数上限。默认项目数据库累计估算上限 100 元，含重试预留，设置只影响新任务。网页报价按高峰费率，实际费用见平台账单。若模型答复与程序核算表冲突，以原始矩阵和程序核算为准。长任务占用 CPU 与磁盘，首次建议小批量。

## 可直接测试的接口

```bash
python -m patternagent chat --message '解释当前数学模型，调用工具判断 a=0.1,b=0.9,d=10 的图灵条件。'
python -m patternagent chat --session-id <会话ID> --message '继续，模拟并分析主导波长。'
python -m patternagent chat --image results/validation/d10/pattern.png --lock-image --message '分析目标，采用带先验的贝叶斯搜索做4次模拟。'
python -m patternagent sessions
python -m patternagent history <会话ID>
python -m patternagent status <任务ID>
python -m patternagent events <任务ID>
python -m patternagent pause <任务ID>
python -m patternagent resume <任务ID>
python -m patternagent stop <任务ID>
python -m patternagent usage
```

尖括号部分替换为实际 ID。`chat` 支持 `--calls`、`--tokens`、`--cny`、`--pdes`、`--variant plain` 和 `--model`。CLI 开始时打印两个 ID，可从第二个终端控制。断电后用 `recover` 将孤立任务置为暂停，再继续。服务启动自动执行恢复检测。

```python
from patternagent import Agent
a = Agent()
sid = a.create_session('波长研究')
print(a.chat('请调用数学工具分析 a=0.1,b=0.9,d=10。', session_id=sid))
job = a.send('沿用参数，模拟到 T=400。', sid, options={'pdes':1})
print(job['state'], job['answer'], job['error'])
print(a.db.events(job['id']), a.db.experiments(sid))
```

HTTP 使用表单，返回 JSON，`chat` 异步执行。`options` 是 JSON 字符串，图片字段名 `image`。CLI、HTTP、网页和 Python 默认共用同一 SQLite 数据库。

```bash
curl -F 'message=请检验图灵失稳条件 a=0.1,b=0.9,d=10' -F 'options={"cny":1}' http://127.0.0.1:8765/api/chat
```

|请求|作用|
|---|---|
|GET /api/settings，POST /api/check|无密钥设置与模型连通性|
|GET /api/sessions，POST /api/sessions|列表及创建，可带 title|
|PATCH /api/sessions/{sid}|用 title 改名|
|POST /api/chat|发送 message，可带 session_id、options、image|
|GET /api/sessions/{sid}，其后加 /experiments|查对话或实验|
|GET /api/tasks/{id}，其后加 /events|查状态、回答、错误、费用或事件|
|POST /api/tasks/{id}/{action}|pause、resume、stop|
|GET /files/{实验ID}/{文件名}|pattern.png、evolution.gif、fields.npz、result.json|
|GET /files/{任务ID}/{文件名}|audit.json、report.md|

## 复核与文档

```bash
python -m pytest -q
python -m scripts.validate
python -m scripts.audit
```

三条命令均无需付费请求。validate 重新生成 `results/validation` 的指定基线，不修改会话。audit 对每个成功实验重读矩阵、核对原始配置、重算损失和计数，输出 `results/verified_v2.csv` 及 `field_hashes_v2.json`。`np.load('results/实验ID/fields.npz')` 包含 t、u、v、rate、config，u、v 第一轴为帧。复制或备份项目时单独保留 results 整个目录。该目录及密钥均未纳入 Git。

- [开发计划](PROJECT_PLAN.md) · [数学推导和损失定义](MATH_MODEL.md) · [智能体与预算](AGENT_DESIGN.md)
- [真实实验和勘误](EXPERIMENT_LOG.md) · [测试证据](TEST_REPORT.md) · [开发记录](DEVELOPMENT_LOG.md)
- [核算数据](results/verified_v2.csv) · [基础实验](results/validation/validation.json)

公式由本地 KaTeX 0.16.22 渲染，许可证见 `patternagent/web/katex/LICENSE`。本项目面向 macOS，任务互斥使用 POSIX 文件锁。没有配置远程仓库。
