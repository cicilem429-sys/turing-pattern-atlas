from pathlib import Path
import sys,json,hashlib
from patternagent import Agent
d=Agent().db
jobs=d.rows("select * from jobs order by created")
assert all(j['state'] in ('done','stopped','error') for j in jobs)
def digest(row):
 return hashlib.sha256(json.dumps(row,sort_keys=True).encode()).hexdigest()
data=dict(sessions=d.sessions(),jobs={j['id']:digest(j) for j in jobs},events={j['id']:digest(d.events(j['id'])) for j in jobs},experiments={s['id']:digest(d.experiments(s['id'])) for s in d.sessions()},usage=d.usage())
root=Path(__file__).parent
(root/f'{sys.argv[1]}.json').write_text(json.dumps(data,indent=2,ensure_ascii=False))
print(len(data['sessions']),len(jobs),d.usage())
if sys.argv[1]=='after':
 print('same records:',json.loads((root/'before.json').read_text())==data)
