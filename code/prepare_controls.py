"""Audit the public assembly choice and pre-defined timing blocks without sampling their content."""
from pathlib import Path
import sys,json,math,hashlib,os
from loghub_get import ds
from itertools import chain
D=Path('inputs')
def export(folder,k,payload,extra):
    d=D/folder/k
    d.mkdir(parents=True,exist_ok=False)
    with (d/(k+'.log')).open('xb')as w:w.write(payload)
    n=payload.count(b'\n')+int(not payload.endswith(b'\n'))
    rec=dict(dataset=k,size=len(payload),lines=n,sha256=hashlib.sha256(payload).hexdigest(),**extra)
    with (d/'origin.json').open('x')as s:json.dump(rec,s,indent=2)
    print(folder,k,len(payload),n,flush=True)
    return rec
def byte_ranges(src,wanted):
    pos,nl=0,0
    ids={0:0}
    with src.open('rb')as f:
        while buf:=f.read(4<<20):
            add=buf.count(b'\n')
            for i in wanted:
                if nl<i<=nl+add:
                    start=0
                    for j in range(i-nl):
                        offset=buf.find(b'\n',start);assert offset>=0;start=offset+1
                    ids[i]=pos+start
            nl+=add
            pos+=len(buf)
            if all(k in ids for k in wanted):break
    assert set(ids).issuperset(wanted)
    return ids
for k in ds:
    folder=D/'Logs'/k
    src=folder/(k+'.log')
    orig=json.loads((folder/'origin.json').read_text())
    n=src.stat().st_size
    assert n==orig['size']
    if orig.get('added_newlines',0)>0:
        data=src.read_bytes()
        bits=[data[m['start']:m['start']+m['length']]for m in orig['members']]
        assert n-sum(map(len,bits))==orig['added_newlines']
        r=export('Assembly',k,b''.join(bits),dict(sources=len(bits),policy='direct concatenation',parent=orig['sha256']))
        assert k=='Hadoop'and r['lines']==394308
    if n<=192*(2**20):continue
    count=math.ceil(orig['lines']/100000)
    starts=[(count-4)*i//4 for i in (1,2,3)]
    target={j*100000 for i in starts for j in (i,i+4)}
    assert max(target)<orig['lines']and len(target)==6
    index=byte_ranges(src,target)
    with src.open('rb') as stream:
        for j,first in enumerate(starts,1):
            a=index[first*100000];b=index[(first+4)*100000]
            stream.seek(a);buf=stream.read(b-a);assert len(buf)==b-a
            out=export('Grid'+str(j),k,buf,dict(sources=1,first_chunk=first,chunks=4,start=a,end=b,parent=orig['sha256']))
            assert out['lines']==400000
print('VERIFIED',flush=True)
