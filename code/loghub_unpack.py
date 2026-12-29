"""Materialize full research log files on the compute host, preserving payloads in archive order."""
from loghub_get import base,entries,verify
from pathlib import Path
import os,sys,zipfile,tarfile,hashlib,json,time,collections
D=Path('inputs/Logs')
def ingest(k):
 begin=time.monotonic()
 info=entries[k];archive=base/info['key']
 assert verify(archive,info),k
 path=D/k;path.mkdir(exist_ok=True,parents=True)
 final=path/(k+'.log')
 meta=path/'origin.json'
 if final.exists()and meta.exists():assert final.stat().st_size==json.loads(meta.read_text())['size'];return
 part=path/(k+'.part')
 counts=collections.Counter()
 digest=hashlib.sha256()
 sources=[];prev=None
 def push(f,label,size,out):
  nonlocal prev
  if size==0:counts['empty']+=1;return
  counts['sources']+=1
  if prev is not None and prev!=10:
   counts['added_newlines']+=1;out.write(b'\n');digest.update(b'\n')
  offset=out.tell();s=0
  while True:
   buf=f.read(1<<22)
   if not buf:break
   out.write(buf);digest.update(buf);counts['newlines']+=buf.count(b'\n');prev=buf[-1];s+=len(buf)
  assert s==size
  sources.append(dict(name=label,start=offset,length=s))
 with part.open('xb')as out:
  if archive.suffix=='.zip':
   with zipfile.ZipFile(archive)as tree:
    for item in tree.infolist():
     if item.is_dir():continue
     name=item.filename
     if not name.lower().endswith('.log'):counts['other']+=1;continue
     with tree.open(item)as f:push(f,name,item.file_size,out)
  else:
   with tarfile.open(archive,'r|gz',bufsize=1<<20)as tree:
    for item in tree:
     if not item.isfile():continue
     if not item.name.lower().endswith('.log'):counts['other']+=1;continue
     with tree.extractfile(item) as f:push(f,item.name,item.size,out)
 assert counts['sources']>0
 d=dict(dataset=k,archive=info['key'],archive_digest=info['checksum'],order="archive",**counts,size=part.stat().st_size,lines=counts['newlines']+counts['added_newlines']+(prev!=10),sha256=digest.hexdigest(),members=sources)
 if k=='Linux':assert d['sha256']=='b541078328bf5402c254e7e8971a95963c464858031889ff6e15b6d1a857d490'
 with meta.open('x')as f:json.dump(d,f,indent=2)
 part.replace(final)
 print('BUILT',k,d['size'],d['lines'],d['sources'],'joins',counts['added_newlines'],'s',round(time.monotonic()-begin,2),flush=True)
if __name__=='__main__':
 for k in sys.argv[1:]:ingest(k)
