"""Direct tools only. Isolated storage, zero network. No model decisions."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
from patternagent import Agent
from patternagent.tools import Toolkit, TOOLS
from patternagent.agent import Options
from patternagent.media import dump
from patternagent.solver import solve
from patternagent.theory import theory
from patternagent.features import score
import json
os.environ['DEEPSEEK_API_KEY']=''
out={}
with TemporaryDirectory() as tmp:
 a=Agent(tmp)
 sid=a.create_session('offline')
 j=a.send('测试无密钥响应',sid)
 out['disabled']={k:j[k] for k in ('state','error','answer')}
 out['disabled']['ledger']=a.db.usage()
 img=a.upload('results/validation/d10/pattern.png')
 j=a.db.start(a.create_session(),'direct tool test',img,Options().model_dump(),[])
 tools=Toolkit(a.db,a.db.job(j),lambda:None)
 tests={}
 def run(name,**kwargs):
  res=tools.run(name,dict(reason='验收脚本直调，无模型参与',**kwargs),f'test_{len(tests)}')
  tests[f'{len(tests)}-{name}']=dict(input=kwargs,output=res)
  return res
 p=dict(a=.1,b=.9,d=10)
 for name in ['compute_equilibrium','compute_jacobian']:run(name,a=.1,b=.9)
 for name in ['check_turing_conditions','predict_wavelength']:run(name,**p)
 run('compute_dispersion_relation',**p,k=[0,.5,.9])
 run('analyze_target_image')
 r=run('solve_pde',**p,n=48,T=200,use_image=True)
 for name in ['extract_pattern_features','visualize_results','compare_patterns','evaluate_loss']:
  kw={'use_image':True} if name in ['compare_patterns','evaluate_loss'] else {}
  run(name,experiment_id=r['id'],**kw)
 for method in ['random','grid','local','bayes']:
  run('run_parameter_search',method=method,n=32,T=160,dt=.05,trials=3,bounds=[[.08,.12],[.9,1.1],[11,20]],seed=12)
 run('test_robustness',**p,n=32,T=160,seeds=[3,8])
 try:run('solve_pde',a=.2,b=2.5,d=130,n=64,T=300,dt=.05)
 except Exception as exc:out['invalid']=str(exc)
 history=run('query_experiment_history',limit=30)
 run('export_report')
 out['history']=dict(rows=len(history),attempts=len([e for e in a.db.events(j) if e['kind']=='attempt']))
 out['registered']=list(TOOLS)
 out['direct']=tests
 out['file_export']=(a.db.root/j/'report.md').is_file()
 assert len(set(x.split('-',1)[1] for x in tests))==15
 for kind in ('spots','stripes','maze'):
  out[kind]=score(r['features'],kind)['loss']
 out['relax']={}
 for n in (24,32,48,64,96):
  meta,x=solve(.1,.9,10,n=n,T=2,seed=42)
  out['relax'][n]=meta['linear']
 print({k:v for k,v in out.items() if k not in ['direct','registered']})
(Path(__file__).parent/'offline.json').write_text(dump(out))
