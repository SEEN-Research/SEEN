"""Recount ablations. Rebuild all three ratios and verify full-archive identity across repeats."""
from pathlib import Path
import argparse,json
import numpy as np,pandas as pd
from bench.compare import effect,read_trials,READ,METRICS
from filecmp import cmp
def verify_rep(area,mode,df):
    counts=0
    for k in df.itertuples(index=False):
        f=Path(area)/mode/'run1'/k.dataset/'frames'
        for i in range(2,k.repeats+1):
            g=Path(area)/mode/f'run{i}'/k.dataset/'frames'
            for j in range(k.chunks):
                name=f'chunk_{j}.ilc'
                assert cmp(f/name,g/name,shallow=False)
                counts+=1
    return counts
def collect(e,profile):
    out=e/'ablation_report'
    out.mkdir(exist_ok=False,parents=True)
    main=READ(e/'primary_report/metrics.csv').set_index('dataset')
    assert main.index.is_unique and len(main)==16
    modes=list(profile['arms'])+([profile['matched']] if profile.get('matched')else [])
    tables=[];raw=[];effects=[];stats=[]
    checks=0
    for m in modes:
        r,b=read_trials(e/'ablation',m,Path('inputs/Logs'),list(main.index),repeated=m in profile['arms'])
        checks+=verify_rep(e/'ablation',m,b)
        raw.append(r);tables.append(b)
        x=b.set_index('dataset').loc[main.index]
        assert x.input_id.equals(main.input_id)and x.lines.equals(main.lines) and x.chunks.equals(main.chunks)
        q=effect(main[list(METRICS)],x[list(METRICS)],main.index)
        q.insert(0,'removed',m);effects.append(q)
        stats.append(dict(mode=m,comparisons=len(main),frames=int(r.chunks.sum()), runs=len(r),
          bytes=int(x.archive.sum()),difference=int(x.archive.sum()-main.archive.sum()),
          byte_saving_pct=100*(1-main.archive.sum()/x.archive.sum()),exact=int(x.byte_match.sum()),
          host_input=int(main.input.sum())))
    for k,d in [('metrics',tables),('observations',raw),('contrasts',effects)]:
        pd.concat(d,ignore_index=True).to_csv(out/(k+'.csv'),index=False)
    pd.DataFrame(stats).to_csv(out/'savings.csv',index=False)
    print(pd.DataFrame(stats).to_string(index=False))
    print('Independent byte comparisons between repeated frames',checks)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('--profile',required=True,type=Path)
    a=p.parse_args()
    collect(a.folder,json.loads(a.profile.read_text()))
