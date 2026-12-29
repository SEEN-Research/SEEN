"""RQ1 replay for the exact 100k, four concurrent chunks, paper threshold profile."""
import os,sys,subprocess,time,csv,json,math,re,datetime as dt
from pathlib import Path
P=Path(os.environ["I"])
S=P/"external/lognexus"
E=P/"env/bin"
INPUT=P/'inputs/Logs'
TIMES={k['dataset']:k['threshold_ratio']for k in csv.DictReader((S/'configs/paper_thresholds.csv').open())}
def run(cmd,cwd,log,env=None):
 with (cwd/log).open('xb')as f:
  tic=time.monotonic_ns()
  subprocess.run([str(x)for x in cmd],cwd=cwd,stdout=f,stderr=subprocess.STDOUT,check=True,env=env)
 return (time.monotonic_ns()-tic)*1e-9
def measure(k,mode,tag):
 assert re.fullmatch('[a-zA-Z0-9_-]+',tag)and mode in ('LN','LNP') and k in TIMES
 d=P/'replay'/tag/mode/k
 d.mkdir(exist_ok=False,parents=True)
 orig=INPUT/k/(k+'.log')
 meta=json.loads((orig.parent/'origin.json').read_text())
 assert meta['size']==orig.stat().st_size
 tau=TIMES[k];t=1 if mode=='LN' else 4
 out=d/('output_'+k+'_lognexus')
 assert not out.exists()
 env=os.environ.copy()
 for x in ['XZ_DEFAULTS','XZ_OPT','TAR_OPTIONS','GZIP']:env.pop(x,None)
 env['LC_ALL']='C'
 env['LOGNEXUS_VERIFY_CACHE_DIR']=str(P/'cache'/('verify_'+tag))
 cmd=[E/'LogNexus_compress',orig,k,100000,4,t,t,tau]
 cmd2=[E/'LogNexus_decompress',out,d/'restored',k]
 cmd3=[sys.executable,S/'scripts/verify_token_roundtrip.py',orig,d/'restored','--json',d/'verified.json']
 def timed(cmd,role):
  tm=run(['/usr/bin/time','-f','%e,%U,%S,%P,%M','-o',role+'.times',*cmd],d,role+'.log',env)
  elapsed,ut,st,cpu,rss=(d/(role+'.times')).read_text().strip().split(',')
  return dict(ext_s=tm,usr_s=float(ut),sys_s=float(st),wall_s=float(elapsed),pct=cpu,rss_kib=int(rss))
 (d/'arguments.json').write_text(json.dumps(dict(invocations=[[str(y) for y in x]for x in (cmd,cmd2,cmd3)],cores=sorted(os.sched_getaffinity(0)),start=dt.datetime.now(dt.timezone.utc).isoformat()),indent=2))
 print('begin',k,mode,meta['size'],flush=True)
 enc=timed(cmd,'encode');z=(d/'encode.log').read_text(errors='replace')
 def field(key):return float(re.search('^'+re.escape(key)+r':\s+([0-9.]+)',z,re.M)[1])
 files=list(out.glob('compressed_*.tar.xz'))
 n=sum(x.stat().st_size for x in files)
 assert n>0 and field('Total compressed size')==n
 assert field('Original log size')==meta['size']and len(files)==field('Total Chunks')==math.ceil(meta['lines']/100000)
 cr=meta['size']/n
 assert abs(cr-field('Compression Ratio'))<.000501
 dec=timed(cmd2,'decode')
 verifytime=run(cmd3,d,'verify.log',env)
 v=json.loads((d/'verified.json').read_text())
 assert v['token_match'] is True and v['chunks']==len(files)and v['original_bytes']==meta['size']
 result=dict(dataset=k,mode=mode,tau=tau,input=meta['size'],lines=meta['lines'],sources=meta['sources'],archive=n,chunks=len(files),cr=cr,cs_native=field('Compression Speed'),cs=meta['size']/2**20/enc['ext_s'],ds=v['restored_bytes']/2**20/dec['ext_s'],tokens=v['token_count'],token_match=v['token_match'],byte_match=v['byte_match'],restored=v['restored_bytes'],verification_s=verifytime,**{'encode_'+a:b for a,b in enc.items()},**{'decode_'+a:b for a,b in dec.items()})
 with (d/'measured.json').open('x')as f:json.dump(result,f,indent=2)
 print('PASS',k,mode,n,round(cr,4),round(result['cs'],2),round(result['ds'],2),result['token_match'],result['byte_match'],flush=True)
if __name__=='__main__':
 tag,mode,*keys=sys.argv[1:]
 for k in keys:measure(k,mode,tag)
