"""Paired control for turn 4. Separate from LLM-generated evidence."""
import numpy as np
from pathlib import Path
from patternagent import Agent
from patternagent.solver import solve
from patternagent.media import dump
from patternagent.features import features,score
d=Agent().db
root=Path(__file__).parent/'independent'
ref=d.rows('select data from experiments where id=?','5fedddc79f0041e3')[0]['data']
obj=ref['objective']
out={}
for key in ('base','candidate'):
 rows=[]
 for seed in (42,7,13,99):
  if key=='base':
   m,x=solve(.1,1.2,30,n=96,dt=.05,T=300,seed=seed)
   f=features(x['u'][-1])
   np.savez_compressed(root/f'paired_{seed}.npz',config=dump(m['config']),u=x['u'][-1],v=x['v'][-1])
  else:
   m=next(r['data'] for r in d.rows('select data from experiments where job=?','a5f6fb9e01b644f0') if r['data']['config']=={**ref['config'],'seed':seed})
   f=m['features']
  rows.append(dict(config=m['config'],default=score(f)['loss'],alternate=score(f,obj['kind'],obj['goal'],weights=obj['weights'])['loss'],count=f['count'],steady=m['steady']))
 out[key]={'rows':rows}
 for field in ['default','alternate']:
  vals=[r[field] for r in rows]
  out[key][field]=dict(mean=np.mean(vals),std=np.std(vals),risk=np.mean(vals)+.5*np.std(vals))
  print(key,field,dump(out[key][field]))
(root/'paired.json').write_text(dump(out))
