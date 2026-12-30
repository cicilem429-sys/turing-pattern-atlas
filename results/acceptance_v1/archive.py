"""Read only the V1 jobs, check every artifact and export linked evidence."""
import json,csv,hashlib,shutil,re
from pathlib import Path
import numpy as np
from PIL import Image
from patternagent import Agent
from patternagent.features import features,score,read_target
from patternagent.provider import cost
from patternagent.media import dump
from .seven import questions
root=Path(__file__).parent
d=Agent().db
sid='6bbad230faaf4ac8'
jobs=d.rows('select * from jobs where sid=? order by created',sid)
assert [j['question'] for j in jobs]==questions
jobs.extend([d.job(j) for j in ('cd8eb18425754002','e60d7b1d634a4f37')])
raw=root/'raw'
raw.mkdir(exist_ok=True)
summary=[]
calls=[]
tools=[]
exps=[]
auditlog=[]
hist=[]
errors=[]
transcript=['# 七轮原始消息与模型应答、两项网页测试','以下逐字保留原文，包括公式、编号和错误。第六轮没有求解，不能引用其复验表。解释与勘误见[验收报告](../ACCEPTANCE_REPORT_V1.md)。模型非最终公开消息和原始函数参数见每轮 JSON。']
for i,j in enumerate(jobs,1):
 k=j['id']
 src=d.root/k/'audit.json'
 payload=json.loads(src.read_text())
 assert payload['job']==j and payload['events']==d.events(k)
 shutil.copyfile(src,raw/f'{k}.json')
 ev=payload['events']
 rows=payload['experiments']
 requests=[x['data'] for x in ev if x['kind']=='request']
 responses=[x['data'] for x in ev if x['kind']=='response']
 decisions=[x['data'] for x in ev if x['kind']=='decision']
 results=[x['data'] for x in ev if x['kind']=='feedback']
 u=d.usage(k)
 assert len(requests)==len(responses)==u['calls']
 assert sum(x['usage']['total_tokens'] for x in responses)==u['tokens']
 assert abs(sum(cost(x['model'],x['usage']) for x in responses)-u['cny'])<1e-9
 label=f'第 {i} 轮' if i<=7 else ('网页上传与求解' if i==8 else '网页暂停与停止')
 transcript.extend([f'## {label}',f"[审计原件](raw/{k}.json) · 请求 {u['calls']} 次 · {u['tokens']} Token · 估算 {u['cny']:.8f} 元 · 登记实验 {len(rows)} 组",'### Codex 原始消息',j['question'],'### PatternAgent 原始回答',j['answer'] or '（主动停止，未返回最终回答。）','### 工具与公开依据'])
 wanted=0
 for req,r in zip(requests,responses):
  assert req['request']==r['request']
  m=r['message']
  call_list=m.get('tool_calls',[])
  wanted+=len(call_list)
  calls.append(dict(turn=i,job=k,request=req['request'],requested=req['model'],returned=r['model'],reply_id=r['id'],finish=r['finish'],tools=','.join(c['function']['name'] for c in call_list),prompt=r['usage']['prompt_tokens'],hit=r['usage'].get('prompt_cache_hit_tokens',0),completion=r['usage']['completion_tokens'],tokens=r['usage']['total_tokens'],cny=cost(r['model'],r['usage'])))
  for c in call_list:
   cid=c['id']
   f=c['function']
   feedback=[x['result'] for x in results if x['call']==cid]
   ds=[x for x in decisions if x['call']==cid]
   if feedback and isinstance(feedback[0],dict) and 'error' in feedback[0]:
    errors.append((i,f['name'],feedback[0]))
   tools.append(dict(turn=i,job=k,request=r['request'],call=cid,name=f['name'],arguments=f['arguments'],dispatch=ds,feedback=feedback))
   transcript.extend([f"**请求 {r['request']} · {f['name']}**",ds[0]['reason'] if ds else '无已校验的决策记录','原始参数','```json\n'+f['arguments']+'\n```', '工具返回（JSON 展开见逐次工具记录）' if feedback else '任务主动中断，未返回。'])
 if not decisions:transcript.append('没有工具调用。')
 for row in rows:
  m=row['data'];eid=row['id'];o=m['objective'];c=m['config']
  assert d.rows('SELECT data FROM experiments WHERE id=?',eid)[0]['data']==m
  exp=d.root/eid
  with np.load(exp/'fields.npz') as x:
   assert json.loads(str(x['config']))==c and np.isfinite(x['u']).all() and np.isfinite(x['v']).all()
   assert x['u'].shape==x['v'].shape==(len(x['t']),c['n'],c['n'])
   f=features(x['u'][-1])
  target=features(read_target(d.root/m['target_image']),True,o['polarity']) if o['use_image'] else None
  s=score(f,o['kind'],o['goal'],target,o['weights'])
  assert abs(s['loss']-m['score']['loss'])<1e-10 and f['count']==m['features']['count']
  for name in ['pattern.png','evolution.gif','result.json','fields.npz']:
   p=exp/name
   hist.append(hashlib.sha256(p.read_bytes()).hexdigest()+'  results/'+eid+'/'+name)
  assert Image.open(exp/'evolution.gif').n_frames>1
  exps.append(dict(turn=i,job=k,id=eid,source=m['source'],**c,count=f['count'],components=f['components'],circularity=f.get('circularity'),nn_cv=f.get('nn_cv'),area_cv=f.get('area_cv'),steady=m['steady'],mode=m['measured_mode'],space_only=m['linear']['space_only'],loss=s['loss'],similarity=s['similarity'],seconds=m['seconds'],objective=dump(o)))
 if rows:
  transcript.append('### 程序登记的真实实验')
  transcript.append('|编号|参数 a、b、d|网格 / 种子|斑数|损失|文件|\n|---|---|---|---:|---:|---|\n'+'\n'.join(f"|{r['id']}|{r['a']:.6g}, {r['b']:.6g}, {r['d']:.6g}|{r['n']} / {r['seed']}|{r['count']}|{r['loss']:.6f}|[图](../results/{r['id']}/pattern.png) · [动画](../results/{r['id']}/evolution.gif) · [矩阵](../results/{r['id']}/fields.npz)|" for r in exps if r['turn']==i))
 auditlog.append(dict(turn=i,job=k,ids_in_answer={eid:len(d.rows('select id from experiments where id=?',eid)) for eid in set(re.findall(r'\b[0-9a-f]{16}\b',j['answer']))}))
 summary.append(dict(turn=i,job=k,session=j['sid'],state=j['state'],**u,requested_tools=wanted,decisions=len(decisions),feedback=len(results),pde_attempts=sum(x['kind']=='attempt' for x in ev),experiments=len(rows)))
for name,data in [('calls',calls),('experiments',exps),('summary',summary)]:
 with (root/f'{name}.csv').open('w',encoding='utf-8-sig',newline='') as fp:
  w=csv.DictWriter(fp,fieldnames=list(data[0]))
  w.writeheader()
  w.writerows(data)
(root/'tools.json').write_text(json.dumps(tools,ensure_ascii=False,indent=2))
(root/'references.json').write_text(json.dumps(auditlog,ensure_ascii=False,indent=2))
(root/'field_files.sha256').write_text('\n'.join(hist)+'\n')
(root/'TRANSCRIPT.md').write_text('\n\n'.join(transcript))
for n in (7,9):print(n,{k:sum(x[k] for x in summary[:n]) for k in ['calls','tokens','cny','requested_tools','decisions','feedback','pde_attempts','experiments']})
print('errors',errors,'unique models',set(x['returned'] for x in calls),'spatial flags',sum(r['space_only']>0 for r in exps[:32]))
print('unmatched IDs',[(r['turn'],k) for r in auditlog for k,v in r['ids_in_answer'].items() if v==0])
