"""Fresh controls, independent checks, no LLM."""
from pathlib import Path
import csv
import numpy as np
from scipy.fft import dctn,idctn
from PIL import Image, ImageDraw,ImageFont
from patternagent.solver import solve
from patternagent.theory import eigenvalues,growth
from patternagent.features import features
from patternagent.media import render,dump
base=Path(__file__).parent/'math'
base.mkdir(exist_ok=True)
out={}
series={}
J=np.array([[.8,1.],[-1.8,-1.]])
modes=[]
times=[0,10,50,100,150,200,300,400]
with (base/'modes.csv').open('w') as fp:
 w=csv.writer(fp)
 w.writerow(['d','m','n','mu','mu_h','real1','imag1','real2','imag2','unstable'])
 for d in [1,10]:
  for m,n in np.ndindex(11,11):
   q=(m*m+n*n)*(np.pi/40)**2
   la=np.linalg.eigvals(J-q*np.diag([1,d]))
   assert abs(la.real.max()-growth(.1,.9,d,q))<1e-10
   pos=la.real.max()>1e-10
   if pos:modes.append((d,m,n,q,la.real.max()))
   w.writerow([d,m,n,q,eigenvalues(96)[m,n],la[0].real,la[0].imag,la[1].real,la[1].imag,int(pos)])
out['modes']=modes
z=np.random.default_rng(5).normal(size=(96,96))
lap=idctn(-eigenvalues(96)*dctn(z))
pad=np.pad(z,1,mode='edge')
direct=(pad[1:-1,:-2]+pad[1:-1,2:]+pad[:-2,1:-1]+pad[2:,1:-1]-4*z)*(96/40)**2
out['boundary']=dict(max_error=abs(lap-direct).max(),sum=float(lap.sum()),corners=abs(lap-direct)[::95,::95].max())
for d in [1,10]:
 meta,x=solve(.1,.9,d,n=96,dt=.05,T=400,seed=42,frames=81)
 series[d]=x
 ix=(x['t']>=10)&(x['t']<=50)
 amp=abs(dctn(x['u'],axes=(-2,-1),norm='ortho')[:,4,6])
 if d==10:meta['fit46']=np.polyfit(x['t'][ix],np.log(amp[ix]),1)[0]
 meta['count']=features(x['u'][-1])['count']
 render(base/f'd{d}',meta,x)
 with (base/f'd{d}'/'stats.csv').open('w') as fp:
  w=csv.writer(fp)
  w.writerow(['t','mean_u','sd_u','min_u','max_u','mean_v','sd_v','min_v','max_v','abs_DCT_u46'])
  for t,u,v,r in zip(x['t'],x['u'],x['v'],amp):
   w.writerow([t,u.mean(),u.std(),u.min(),u.max(),v.mean(),v.std(),v.min(),v.max(),r])
 out[f'd{d}']=meta
 print(d,meta['std'],meta['measured_mode'],meta['linear'],flush=True)
assert all(np.array_equal(series[1][key][0],series[10][key][0]) for key in ('u','v'))
out['same_initial']=True
for key in ['u','v']:
 # All frames share the same concentration scale for a given species.
 lo=min(x[key].min() for x in series.values())
 hi=max(x[key].max() for x in series.values())
 lut=np.array([[13,26,56],[24,81,122],[18,153,161],[127,226,183],[255,238,143]])
 colors=np.stack([np.interp(np.linspace(0,4,256),np.arange(5),c) for c in lut.T],1).astype('uint8')
 img=Image.new('RGB',(1430,505),'white')
 pen=ImageDraw.Draw(img)
 font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',19)
 def label(pos,s):pen.text(pos,s,font=font,fill='#102a44')
 label((16,12),f'{key}(x,y,t)     |     Schnakenberg     /     96 x 96     /     seed 42     /     dt = 0.05')
 label((870,12),f'{lo:.4f}')
 img.paste(Image.fromarray(colors[None]).resize((310,16)),(947,16))
 label((1270,12),f'{hi:.4f}')
 for i,d in enumerate((1,10)):
  label((12,141+i*217),f'd = {d}')
  for j,t in enumerate(times):
   u=series[d][key][t//5]
   px,py=81+j*168,78+i*217
   if i==0:label((px+43,48),f't = {t}')
   img.paste(Image.fromarray(colors[np.rint(255*(u-lo)/(hi-lo)).astype('uint8')]).resize((156,156),Image.Resampling.NEAREST),(px,py))
   label((px+9,py+163),f'SD {u.std():.3e}')
 img.save(base/f'{key}.png')
out['convergence']={}
fields={}
for n,dt in [(48,.05),(96,.05),(192,.05),(96,.1),(96,.025)]:
 if (n,dt)==(96,.05):
  x=series[10]
 else:
  m,x=solve(.1,.9,10,n=n,dt=dt,T=400,seed=42,frames=21)
  np.savez_compressed(base/f'n{n}_dt{dt}.npz',**x,config=dump(m['config']))
 fields[n,dt]={t:dctn(x['u'][np.argmin(abs(x['t']-t))],norm='ortho')[:32,:32]/n for t in [60,400]}
 out['convergence'][f'n{n}_dt{dt}']=dict(sd=x['u'][-1].std(),count=features(x['u'][-1])['count'])
for t in (60,400):
 for typ,keys in [('space',[(48,.05),(96,.05),(192,.05)]),('time',[(96,.1),(96,.05),(96,.025)])]:
  diffs=[np.linalg.norm(fields[i][t]-fields[j][t]) for i,j in zip(keys,keys[1:])]
  out['convergence'][f'{typ}_{t}']=dict(diffs=diffs,order=np.log2(diffs[0]/diffs[1]))
print(out['convergence'],flush=True)
(base/'checks.json').write_text(dump(out))
