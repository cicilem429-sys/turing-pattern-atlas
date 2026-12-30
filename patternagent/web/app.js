'use strict'
const $=id=>document.getElementById(id), esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const pretty=x=>esc(JSON.stringify(x,null,2)), num=(v,n=3)=>v==null?'—':Number(v).toFixed(n)
const states={running:'研究中',paused:'已暂停',stopped:'已停止',pausing:'正在暂停',stopping:'正在停止',done:'模型已回答',verified:'研究结果已核验',insufficient:'证据不足',partial:'任务部分完成',error:'任务失败',legacy:'旧版记录 · 未核验'}
const busy=s=>['running','pausing','stopping'].includes(s)
let sid=localStorage.sid,jid='',eid='',tab='result',anim=false,jobs=[],runs=[],events=[],task,opts=JSON.parse(localStorage.opts||'{}'),timer,serial=0
function notice(s){$('notice').textContent=s;$('notice').hidden=false;setTimeout(()=>$('notice').hidden=true,5000)}
window.addEventListener('unhandledrejection',e=>notice(e.reason.message))
async function api(url,method='GET',body){
 const r=await fetch('/api/'+url,{method,body})
 const x=await r.json()
 if(!r.ok)throw Error(typeof x.detail==='string'?x.detail:JSON.stringify(x.detail))
 return x
}
function form(x){const f=new FormData();for(const [k,v] of Object.entries(x))if(v!=null)f.append(k,v);return f}
function math(){if(window.renderMathInElement)renderMathInElement($('messages'),{throwOnError:false,trust:false,delimiters:[{left:'$$',right:'$$',display:true},{left:'\\[',right:'\\]',display:true},{left:'\\(',right:'\\)',display:false},{left:'$',right:'$',display:false}]})}
function answer(s){
 return esc(s).replace(/^#{1,5} (.+)$/gm,'<b>$1</b>').replace(/\*\*(.+?)\*\*/g,'<strong>$1</strong>').replace(/(?:^\|.*\|[ \t]*(?:\n|$))+/gm,block=>{
 const rows=block.trim().split('\n').map(row=>row.trim().slice(1,-1).split('|'))
 if(rows.length<2||!rows[1].every(cell=>/^:?-+:?$/.test(cell.trim())))return block
 return '<div style="overflow:auto;white-space:normal"><table>'+rows.filter((_,i)=>i!==1).map(r=>'<tr>'+r.map(c=>'<td>'+c.trim()+'</td>').join('')+'</tr>').join('')+'</table></div>'
 })
}
function switchTo(id){sid=id;localStorage.sid=id;jid=eid='';anim=false;tab='result';document.querySelector('aside').classList.remove('open');refresh(true)}
async function refresh(scroll=false){
 clearTimeout(timer)
 const seq=++serial
 const [ss,conf]=await Promise.all([api('sessions'),api('settings')])
 if(seq!==serial)return
 if(!ss.find(s=>s.id===sid))sid=ss[0]?.id
 $('model').textContent=(conf.configured?'● ':'○ ')+(opts.model||conf.model)
 $('total').textContent=conf.usage.calls+' 次 · '+conf.usage.tokens.toLocaleString()+' Token · 预估 ¥'+num(conf.usage.cny,4)
 $('sessions').innerHTML=ss.map(s=>'<button class="'+(s.id===sid?'active':'')+'" data-sid="'+s.id+'">'+esc(s.title)+'</button>').join('')
 $('title').textContent=ss.find(s=>s.id===sid)?.title||'斑图实验室'
 const [jj,rr]=sid?await Promise.all([api('sessions/'+sid),api('sessions/'+sid+'/experiments')]):[[],[]]
 if(seq!==serial)return
 jobs=jj;runs=rr.map(r=>({...r.data,job:r.job}))
 if(!jobs.some(j=>j.id===jid))jid=jobs.at(-1)?.id
 const [t,ev]=jid?await Promise.all([api('tasks/'+jid),api('tasks/'+jid+'/events')]):[null,[]]
 if(seq!==serial)return
 task=t;events=ev
 const current=jobs.at(-1),s=current?.state
 if(jid===current?.id&&['verified','done'].includes(task?.state)&&tab==='trace'&&$('state').textContent==='研究中')tab='result'
 $('state').textContent=(s==='running'&&current.progress?.match(/^(实验正在执行|实验已执行，待核验|模型已回答，正在核验)/)?.[0])||states[s]||'就绪'
 $('progress').textContent=current?.progress||''
 $('send').disabled=busy(s)||s==='paused'
 $('pause').hidden=s!=='running'
 $('resume').hidden=!['paused','error'].includes(s)
 $('stop').hidden=!['running','pausing','paused'].includes(s)
 const el=$('messages'),bottom=el.scrollHeight-el.scrollTop-el.clientHeight<45
 el.innerHTML=jobs.length?jobs.map((j,i)=>'<div class="user bubble">'+(j.image?'<img class="thumb" src="/files/'+j.image+'"><br>':'')+esc(j.question)+'</div><button class="job '+(j.id===jid?'selected':'')+'" data-job="'+j.id+'">PatternAgent　·　第 '+(i+1)+' 轮　'+states[j.legacy?'legacy':j.state]+' ↗</button><div class="reply bubble '+(j.error?'error':'')+'">'+answer(j.answer||j.error||j.progress||states[j.state])+'</div>').join(''):
 '<div class="empty"><h2>从一个图案开始</h2><p>描述你想研究的形状、数量或参数，也可以上传目标图。</p>'+
 ['寻找 30 个大小相近、均匀分布的圆斑','研究扩散系数 d 对斑点数量的影响','比较理论主导波长与实测波长'].map(x=>'<button data-example="'+x+'">'+x+' ↗</button>').join('')+'</div>'
 math()
 if(scroll||bottom)el.scrollTop=el.scrollHeight
 render()
 timer=setTimeout(()=>refresh(),busy(s)?1200:20000)
}
const link=(path,label)=>'<a href="/files/'+path+'" download>'+label+'</a>'
const details=(label,obj)=>'<details><summary>'+esc(label)+'</summary><pre>'+pretty(obj)+'</pre></details>'
function plot(arr,color,best=false){
 const hi=Math.max(...arr),lo=Math.min(...arr),sx=i=>44+i*326/Math.max(1,arr.length-1),sy=v=>116-95*(v-lo)/(hi-lo||1)
 const line=(a,c)=>'<polyline fill="none" stroke="'+c+'" stroke-width="2" points="'+a.map((v,i)=>sx(i)+','+sy(v)).join(' ')+'"/>'
 return '<svg viewBox="0 0 390 145"><path d="M44 15V116H375" stroke="#bdcbd4" fill="none"/><g fill="#60758a" font-size="10"><text x="0" y="24">'+num(hi)+'</text><text x="0" y="119">'+num(lo)+'</text>'+arr.map((v,i)=>'<text x="'+sx(i)+'" y="136">'+(i+1)+'</text>').join('')+'</g>'+line(arr,color)+(best?line(arr.map((_,i)=>Math.min(...arr.slice(0,i+1))),'#e38339'):'')+arr.map((v,i)=>'<circle cx="'+sx(i)+'" cy="'+sy(v)+'" r="4" fill="'+color+'"><title>'+v+'</title></circle>').join('')+'</svg>'
}
function render(){
 document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('active',b.dataset.tab===tab))
 const box=$('panel'),pos=box.scrollTop,opened=[...box.querySelectorAll('details')].map(e=>e.open)
 const previewPrev=tab==='result'&&runs.length&&!runs.some(r=>r.job===jid)&&['verified','done'].includes(task?.state)
 const group=runs.filter(r=>r.job===(previewPrev?runs.at(-1).job:jid))
 const candidates=group.filter(r=>r.role==='search')
 const comparable=task?.state==='verified'&&candidates.length&&candidates.every(r=>!r.flagged&&JSON.stringify(r.objective)===JSON.stringify(candidates[0].objective)&&['n','dt','T','seed','eps'].every(k=>r.config[k]===candidates[0].config[k]))
 const m=group.find(r=>r.id===eid)||group.find(r=>r.id===events.find(e=>e.kind==='verified')?.data.focus)||group.at(-1)
 let h=''
 if(task){
  const u=task.usage
  h='<div class="muted">'+esc(task.opts.model)+' · '+u.calls+' 次请求 · '+u.tokens.toLocaleString()+' Token · 预估 ¥'+num(u.cny,4)+'</div>'
  if(task.opts.contract)h+=details('任务目标与完成条件 · v'+task.opts.contract.goal.version,task.opts.contract)
  if(!busy(task.state))h+='<div class="links">'+link(jid+'/report.md','研究报告 ↓')+link(jid+'/audit.json','完整记录 ↓')+'</div>'
 }
 if(tab==='trace'){
  const labels={holdout_lock:'锁定留出候选',refinement_failed:'加密复算失败',sealed:'原始场已登记',refinement:'异常加密复算',verification_rejected:'核验驳回',verified:'核验记录',control:'任务状态',request:'发出请求',response:'模型原文 · 未核验',feedback:'工具反馈',decision:'模型决策依据 · 待检验',error:'错误',api_error:'接口异常',attempt:'开始求解',failed_simulation:'求解失败'}
  h+=events.map(e=>'<article><small class="muted">'+new Date(e.ts*1000).toLocaleTimeString()+'　'+(labels[e.kind]||esc(e.kind))+'</small>'+(e.kind==='decision'?'<div><b>'+esc(e.data.tool)+'</b><br>'+esc(e.data.reason)+'</div>':'')+details(e.data.result?.error||'查看详情',e.data)+'</article>').join('')||'<p>发送任务后显示真实调用记录。</p>'
 }else if(tab==='table'){
  h+='<h3>会话实验 · '+runs.length+' 组</h3><p>点击任一行查看该次求解。</p><table><tr>'+['#','a','b','d','网格','种子','亮斑','损失','来源'].map(x=>'<th>'+x+'</th>').join('')+'</tr>'+runs.map((r,i)=>'<tr data-id="'+r.id+'">'+[i+1,...['a','b','d'].map(k=>num(r.config[k])),r.config.n,r.config.seed,r.features.count,num(r.score.loss),r.source].map(x=>'<td>'+esc(x)+'</td>').join('')+'</tr>').join('')+'</table>'
 }else if(!m){
  h+='<div class="empty"><h3>Schnakenberg 模型</h3><p>∂ₜu = Δu + a − u + u²v<br>∂ₜv = dΔv + b − u²v</p><p>区域 [0, 40]² · 零通量边界</p><p>本轮暂无数值结果。可在决策记录中查看过程，点击左侧轮次切换实验。</p></div>'
 }else if(tab==='plots'){
  const series=group.filter(r=>r.role==='search')
  h+='<p>横轴为本轮成功求解顺序，排除重复验证。不同目标或网格的数值应分开解读。</p>'
  if(series.length)h+=(comparable?'<b>损失 · 青色为单次，橙色为同条件探索最低</b>':'<b>损失 · 设置不同，未合并计算最优</b>')+plot(series.map(r=>r.score.loss),'#008a81',comparable)+['a','b','d'].map(k=>'<b>参数 '+k+'</b>'+plot(series.map(r=>r.config[k]),'#4266a3')).join('')
  else h+='<p>本轮只有重复验证。</p>'
 }else{
  if(previewPrev)h+='<p>本轮没有新求解，以下展示最近一轮模拟。</p>'
  const f=m.features,c=m.config
  h+='<p>'+esc(m.stage||'旧版未核验')+' · '+(m.flagged?'离散异常，禁止直接推荐':'单次求解')+' · '+esc(m.role||'历史')+'</p><div class="row"><select id="pick">'+group.map((r,i)=>'<option value="'+r.id+'" '+(r.id===m.id?'selected':'')+'>实验 '+(i+1)+' · '+r.source+' · loss '+num(r.score.loss)+'</option>').join('')+'</select><button id="animate">'+(anim?'静态图':'▷ 演化')+'</button></div>'
  h+='<div class="hero">'+(m.target_image?'<figure><img src="/files/'+m.target_image+'"><figcaption>目标图</figcaption></figure>':'')+'<figure><img src="/files/'+m.id+'/'+(anim?'evolution.gif':'pattern.png')+'"><figcaption>u 浓度 · '+c.n+'² · '+(anim?'演化':'t = '+c.T)+'</figcaption></figure></div>'
  h+='<div class="stats">'+[['a',num(c.a)],['b',num(c.b)],['d',num(c.d)],['亮斑数',f.count],['损失',num(m.score.loss)],['相似度',num(m.score.similarity*100,1)+'%']].map(([k,v])=>'<div><small>'+k+'</small><b>'+v+'</b></div>').join('')+'</div>'
  h+='<p>'+(m.theory.turing?'满足线性图灵条件':'不满足线性图灵条件')+' · '+(m.steady?'接近稳态':'未判定稳态')+' · seed '+c.seed+'<br>浓度色标　'+m.color_range.map(v=>num(v)).join(' → ')+'</p>'
  h+='<div class="links">'+[['pattern.png','斑图'],['evolution.gif','动画'],['fields.npz','原始矩阵'],['result.json','实验参数']].map(([k,v])=>link(m.id+'/'+k,v+' ↓')).join('')+'</div>'
  h+='<table><tr><th>特征</th><th>目标</th><th>实测</th><th>误差</th><th>权重</th></tr>'+Object.entries(m.score.terms).map(([k,v])=>'<tr><td>'+esc(k)+'</td><td>'+ (k==='spectrum'?'径向谱':num(v.target))+'</td><td>'+(k==='spectrum'?'径向谱':num(v.actual))+'</td><td>'+num(v.error)+'</td><td>'+v.weight+'</td></tr>').join('')+'</table>'+details('理论与数值诊断',m)
 }
 if(box.dataset.content===h)return
 box.dataset.content=h;box.innerHTML=h;box.scrollTop=pos
 box.querySelectorAll('details').forEach((e,i)=>e.open=!!opened[i])
 if($('pick'))$('pick').onchange=e=>{eid=e.target.value;render()}
 if($('animate'))$('animate').onclick=()=>{anim=!anim;render()}
}
document.addEventListener('click',e=>{
 const d=e.target.closest('button,tr')?.dataset
 if(!d)return
 if(d.sid)switchTo(d.sid)
 if(d.tab){tab=d.tab;render();$('panel').scrollTop=0}
 if(d.job){jid=d.job;eid='';refresh()}
 if(d.example){$('question').value=d.example;$('question').focus()}
 if(d.id){eid=d.id;jid=runs.find(x=>x.id===eid).job;tab='result';refresh()}
})
$('new').onclick=async()=>switchTo((await api('sessions','POST')).id)
$('rename').onclick=async()=>{if(!sid)return;const s=prompt('会话名称',$('title').textContent);if(s){await api('sessions/'+sid,'PATCH',form({title:s}));refresh()}}
$('menu').onclick=()=>document.querySelector('aside').classList.toggle('open')
$('image').onchange=()=>{
 const f=$('image').files[0]
 $('preview').innerHTML=f?'<img src="'+URL.createObjectURL(f)+'"><button id="remove">移除 ×</button>':''
 if(f)$('remove').onclick=()=>{$('image').value='';$('preview').innerHTML=''}
}
$('send').onclick=async()=>{
 const q=$('question').value.trim()
 if(!q)return
 $('send').disabled=true
 try{
  const r=await api('chat','POST',form({session_id:sid,message:q,image:$('image').files[0],options:JSON.stringify(opts)}))
  if(sid&&$('title').textContent==='新研究')await api('sessions/'+sid,'PATCH',form({title:q.slice(0,23)}))
  $('question').value='';$('image').value='';$('preview').innerHTML=''
  jid=r.id;sid=r.sid;localStorage.sid=sid;eid='';anim=false;tab='trace';await refresh(true)
 }catch(e){$('send').disabled=false;notice(e.message)}
}
$('question').onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();$('send').click()}}
for(const action of ['pause','stop','resume'])$(action).onclick=async()=>{
 await api('tasks/'+jobs.at(-1).id+'/'+action,'POST');jid=jobs.at(-1).id;refresh()
}
const fields=['cny','calls','tokens','pdes']
$('settings').onclick=async()=>{
 const c=await api('settings')
 $('endpoint').textContent=c.base+' · '+(c.configured?'密钥已配置':'未配置密钥')
 $('llm').innerHTML=Object.keys(c.prices).map(m=>'<option>'+esc(m)+'</option>').join('')
 $('llm').value=opts.model||c.model
 $('variant').value=opts.variant||'math'
 $('lock_image').checked=!!opts.lock_image
 for(const k of fields)$(k).value=opts[k]??(k==='cny'?100:0)
 $('config').showModal()
}
$('save').onclick=()=>{
 for(const k of fields)if(!$(k).value||!$(k).reportValidity())return
 opts={lock_image:$('lock_image').checked,model:$('llm').value,variant:$('variant').value}
 for(const k of fields)opts[k]=Number($(k).value)
 localStorage.opts=JSON.stringify(opts);$('config').close();refresh()
}
$('check').onclick=async()=>{
 try{const c=await api('check','POST');$('endpoint').textContent='可用模型 '+c.models.join(' · ')}
 catch(e){$('endpoint').textContent=e.message}
}
refresh(true)
