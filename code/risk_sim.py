"""Multiple sources of exact agreement in one observed series. Post-lock only, no decision weight."""
from pathlib import Path
import random,sys,hashlib,json
import pandas as pd
from bench.trial import now,persist,measure
def sample(folder,key,s,k,style):
    target=folder/'data'/key;target.mkdir(parents=True)
    r=random.Random(s);n=49152;h=hashlib.sha256()
    prev=None;by_user={};nohit=redundant=matches=0
    with (target/(key+'.log')).open('xb')as f:
        for i in range(n):
            z=r.randrange(256)%k
            u=r.randrange(100)
            alias=r.randrange(100)
            a=r.randrange(10**11,10**12)
            fresh=r.randrange(10**11,10**12)
            last=by_user.get(z)
            if style=='aliased'and alias<82 and prev is not None:a=prev
            candidates=[v for v in [prev,last,a]if v is not None]
            if style=='novel':x=fresh
            elif style=='stays':x=prev if u<86 and prev is not None else fresh
            elif style=='copies':x=a if u<86 else fresh
            elif style in ('interleaved','aliased'):
                x=a if u<55 else last if u<75 and last is not None else prev if u<91 and prev is not None else fresh
            else:raise ValueError(style)
            redundant+=len(candidates)-len(set(candidates));nohit+=int(x not in candidates);matches+=candidates.count(x)
            token=chr(97+z//26)+chr(97+z%26)
            wire=f'group {token} event {a} destination {x} ok\n'.encode('ascii')
            h.update(wire);f.write(wire);by_user[z]=prev=x
        size=f.tell()
    doc=dict(seed=s,sources=1,labels=k,regime=style,size=size,lines=n,sha256=h.hexdigest(),dataset=key,miss=nohit,match=matches,repeated=redundant)
    persist(target/'origin.json',doc);return target/(key+'.log'),doc
def run(exe,folder):
    cases=[(s,k,c)for s in (37031,99733,502072)for k in (1,16,256)for c in ('novel','stays','copies','interleaved','aliased')]
    methods=['pulse','minimal','nooffer','natural','subset','zero','nocross','noids']
    folder.mkdir(exist_ok=False,parents=True)
    persist(folder/'spec.json',dict(start=now(),cases=cases,methods=methods,role='simulated',weight=0))
    rows=[]
    for i,(s,k,c)in enumerate(cases):
        key=f'V{i:02}';path,doc=sample(folder,key,s,k,c)
        for m in methods:rows.append({**doc,**measure(exe,m,path,folder/'trials'/m/key)})
    d=pd.DataFrame(rows);assert len(d)==len(cases)*len(methods)and d.byte_match.all()
    d.to_csv(folder/'raw.csv',index=False)
    h=d.pivot(index=['seed','labels','regime'],columns='mode',values='archive').reset_index()
    for m in methods[1:]:h['pct_'+m]=100*(1-h.pulse/h[m])
    h.to_csv(folder/'contrasts.csv',index=False)
    h.groupby(['labels','regime'])[['pct_'+m for m in methods[1:]]].mean().to_csv(folder/'summary.csv')
    persist(folder/'complete.json',dict(count=len(d),utc=now()))
if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))
