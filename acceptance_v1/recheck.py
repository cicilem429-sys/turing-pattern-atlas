"""Independent numerical check, never inserts runs into agent history."""
import numpy as np
from pathlib import Path
from patternagent.features import features,score
from patternagent.solver import solve
from patternagent.media import dump
from patternagent import Agent

d=Agent().db
base=Path(__file__).parent/'independent'
base.mkdir(exist_ok=True)
ids=['c69dc0708e1a44b9','6a366e28e1a4497a','96282644101a4934','047df6f2b0ab4df1','2d90c00be9e1491b','784274fcdd584a24','568752ff93984035','ffcc105641c849aa']
evidence={k:d.rows('SELECT id,job,sid FROM experiments WHERE id=?',k) for k in ids}
m=d.rows("select data from experiments where id=?",ids[0])[0]['data']
o=m['objective']
out=dict(ids=evidence,config=m['config'],objective=o,checks={})
print(evidence,m['config'])
for label,params in [('exact',{}),('rounded',dict(a=.089,b=1.30,d=35.04))]:
 rows=[]
 for seed in [42,7,13,99]:
  c={**m['config'],**params,'seed':seed}
  meta,x=solve(**c)
  f=features(x['u'][-1])
  loss=score(f,o['kind'],o['goal'],weights=o['weights'])['loss']
  if seed==7 and label=='exact':
   with np.load(d.root/ids[0]/'fields.npz') as recorded:
    out['u_replay_max_abs']=float(np.max(np.abs(recorded['u']-x['u'])))
  rows.append(dict(seed=seed,loss=loss,count=f['count'],area_cv=f.get('area_cv'),nn_cv=f.get('nn_cv'),mode=meta['measured_mode'],steady=meta['steady']))
  np.savez_compressed(base/f'{label}_{seed}.npz',config=dump(c),u=x['u'][-1],v=x['v'][-1])
 vals=[r['loss'] for r in rows]
 out['checks'][label]=dict(rows=rows,mean=np.mean(vals),std=np.std(vals),risk=np.mean(vals)+.5*np.std(vals))
 print(label,dump(out['checks'][label]))
(base/'verification.json').write_text(dump(out))
