"""Reserve complete physical windows from the independent Liberty archive."""
from pathlib import Path
import json,gzip,hashlib,sys
import pandas as pd
from bench.trial import persist
entry=json.load(open('catalog/Liberty.json'))
f=Path('inputs/comparison-sources/liberty2.gz')
assert f.stat().st_size==entry['length']
n=entry['lines']
w=min(100000,n//16)
assert w>0
starts=[(n-w)*i//15 for i in range(16)]
assert starts[-1]+w==n and all(b>=a+w for a,b in zip(starts,starts[1:]))
table=[]
# Consume large skips in byte blocks and track exact row starts inside each block.
seeks=sorted(set(starts+[s+w for s in starts]));want=set(seeks)
cuts={0:0};rows=cursor=0
with gzip.open(f,'rb')as g:
    while b:=g.read(4<<20):
        c=b.count(b'\n')
        for boundary in seeks:
            if rows<boundary<=rows+c:
                k=-1
                for _ in range(boundary-rows):k=b.index(b'\n',k+1)
                cuts[boundary]=cursor+k+1
        cursor+=len(b);rows+=c;last=b[-1]
    assert rows+(last!=10)==n and cursor==entry['uncompressed']
cuts[n]=cursor
assert set(cuts)==want
with gzip.open(f,'rb')as g:
    for i,start in enumerate(starts):
        k='LI%02d'%i
        d=Path('inputs/Independent')/k;d.mkdir(exist_ok=False)
        g.seek(cuts[start]);length=cuts[start+w]-cuts[start]
        payload=g.read(length)
        assert len(payload)==length and payload.count(b'\n')+int(not payload.endswith(b'\n'))==w
        h=hashlib.sha256(payload).hexdigest()
        with (d/(k+'.log')).open('xb')as out:out.write(payload)
        meta=dict(dataset=k,source='liberty2.gz',sources=1,size=length,start_rank=start,lines=w,group_index=i,available=n,sha256=h)
        persist(d/'origin.json',meta);table.append(meta)
    assert not g.read(1)
p=pd.DataFrame(table)
assert len(p)==16 and not (set(p.sha256)&set(pd.read_csv('evidence/ledgers/inputs.csv').sha256))
with Path('evidence/ledgers/LI_windows.csv').open('x')as out:p.to_csv(out,index=False)
print('LI',len(p),p['size'].sum(),p.sha256.nunique())
