"""Only the 16 public Loghub archives named by the published LogNexus artifact."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import re,hashlib,time,sys,os,requests,json,csv
base=Path('inputs/loghub-archives');base.mkdir(exist_ok=True,parents=True)
metadata={f['key']:f for f in json.load(open('catalog/loghub-record.json'))['files']}
ds=[q['dataset']for q in csv.DictReader(open('external/lognexus/configs/paper_thresholds.csv'))]
entries={k.replace('Android_v1','Android').replace('HDFS_v1','HDFS').replace('SSH','OpenSSH').split('.')[0]:v for k,v in metadata.items() if k not in ('Android_v2.zip','HDFS_v2.zip','HDFS_v3_TraceBench.zip')}
assert set(entries)==set(ds)and len(entries)==16
def verify(p,o):
 if p.stat().st_size!=o['size']:return False
 with p.open('rb')as f:return hashlib.file_digest(f,'md5').hexdigest()==o['checksum'].split(':')[1]
def acquire(k):
 o=entries[k];key=o['key'];p=base/key;tmp=base/(key+'.partial')
 assert re.fullmatch('[A-Za-z0-9_]+[.](zip|tar[.]gz)',key)
 if p.exists():
  assert verify(p,o)
  return True
 urls=['https://zenodo.org/records/8196385/files/'+key+'?download=1',o['links']['self']]
 start=time.monotonic()
 for attempt in range(4):
  n=tmp.stat().st_size if tmp.exists()else 0
  if n==o['size']:break
  url=urls[attempt%2]
  try:
   headers={'Accept-Encoding':'identity'}
   if n:headers['Range']=f'bytes={n}-'
   with requests.get(url,headers=headers,stream=True,timeout=(10,65))as r:
    print(k,'status',r.status_code,'offset',n,'length',r.headers.get('Content-Length'),r.headers.get('Content-Range'),flush=True)
    if r.status_code==429:
     time.sleep(max(20,int(r.headers.get('Retry-After','30'))));continue
    r.raise_for_status()
    if r.status_code==206:assert r.headers.get('Content-Range','').startswith(f'bytes {n}-')
    else:assert r.status_code==200 and n==0
    assert 'text/'not in r.headers.get('Content-Type','')
    with tmp.open('ab')as f:
     for x in r.iter_content(2**20):
      if f.tell()+len(x)>o['size']:raise RuntimeError('response exceeded declared size')
      f.write(x)
    if tmp.stat().st_size==o['size']:break
  except Exception as e:
   print(k,repr(e)[:155],flush=True)
   time.sleep(2*(attempt+1))
 if not tmp.exists()or not verify(tmp,o):
  print('incomplete',k,tmp.stat().st_size if tmp.exists()else 0,o['size'],flush=True)
  return False
 tmp.replace(p)
 print('VERIFIED',k,o['size'],round(time.monotonic()-start,1),flush=True)
 return True
if __name__=='__main__':
 mode=sys.argv[1];keys=sorted(entries,key=lambda k:entries[k]['size'])
 if mode=='small':keys=[k for k in keys if entries[k]['size']<=2e8]
 elif mode=='large':keys=[k for k in keys if entries[k]['size']>2e8]
 elif mode!='all':keys=sys.argv[1:]
 with ThreadPoolExecutor(min(3,len(keys)))as ex:ok=list(ex.map(acquire,keys))
 print('verification',sum(ok),len(ok))
 if not all(ok):sys.exit(2)
