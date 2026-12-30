"""Package only the audited version, test artifacts and the associated experiment files."""
import re, json, subprocess, hashlib
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED
from patternagent.provider import config

root=Path('acceptance_v1')
report=Path('ACCEPTANCE_REPORT_V1.md')
key=config()[0].encode()
assert key
base=json.loads((root/'baseline.json').read_text())
assert subprocess.check_output(['git','rev-parse','HEAD']).decode().strip()==base['git']
subprocess.run(['git','diff','HEAD','--exit-code','--quiet'],check=True)
tracked=[Path(x.decode()) for x in subprocess.check_output(['git','ls-files','-z']).split(b'\0') if x]
files=set(tracked+[report])
files.update(p for p in root.rglob('*') if p.is_file() and '__pycache__' not in p.parts)
for line in (root/'field_files.sha256').read_text().splitlines():
 h,s=line.split('  ')
 f=Path(s)
 assert hashlib.sha256(f.read_bytes()).hexdigest()==h
 files.add(f)
for x in (root/'raw').glob('*.json'):
 obj=json.loads(x.read_text())
 if obj['job']['image']:files.add(Path('results')/obj['job']['image'])
 for name in ['report.md','audit.json']:
  files.add(Path('results')/x.stem/name)
files.add(Path('results/validation/d10/pattern.png'))
for doc in (report, root/'TRANSCRIPT.md'):
 for u in re.findall(r'\]\(([^)]+)\)',doc.read_text()):
  if not u.startswith(('http','#')):
   path=(doc.parent/u).resolve().relative_to(Path.cwd())
   assert path in files or path.is_dir(),u
summary={}
for path in sorted(files):
 assert not path.is_symlink() and '.env' not in path.parts and '.git' not in path.parts and path.suffix!='.sqlite'
 data=path.read_bytes()
 assert key not in data
 summary[str(path)]=hashlib.sha256(data).hexdigest()
f=Path('PatternAgent_V1_Evidence.zip')
with ZipFile(f,'w',compression=ZIP_DEFLATED,compresslevel=3) as z:
 for path in sorted(files):
  z.write(path,compress_type=ZIP_STORED if path.suffix in ('.png','.gif','.npz','.woff2') else ZIP_DEFLATED)
 z.writestr('MANIFEST.json',json.dumps(summary,ensure_ascii=False,indent=2))
with ZipFile(f) as z:
 assert z.testzip() is None
 assert all(hashlib.sha256(z.read(p)).hexdigest()==h for p,h in summary.items())
 print('verified',len(summary),'files. ZIP MiB',round(f.stat().st_size/2**20,2))
