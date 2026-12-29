"""Descriptive, fixed-routing analysis. Each arm has zero weight in the primary score."""
from pathlib import Path
import argparse,sys,os,subprocess
import numpy as np,pandas as pd
def check(exe,folder,part,cores):
    arm=folder/'counterfactual'/part
    arm.mkdir(parents=True,exist_ok=False)
    path=arm/'frames.csv'
    if part=='primary':
        table=pd.read_csv(folder/'primary_report/metrics.csv')
        ref=folder/'primary/pulse/run1';source=Path('inputs/Logs')
    else:
        table=pd.read_csv(folder/'external/observations.csv').query('mode=="pulse"')
        ref=folder/'external/proposed/Independent';source=Path('inputs/Independent')
    table=table.set_index('dataset').sort_index()
    assert len(table)==16 and table.byte_match.all()
    cols=['dataset','frame','input','scalars','offered_values','ordered_channels']
    modes=['factual','repeat','impute','natural']
    for ty in ['mask','archive']:cols.extend(ty+'_'+k for k in modes)
    with path.open('xb')as w:
        w.write((','.join(cols)+'\n').encode());w.flush()
        for k in table.index:
            subprocess.run([exe,ref,source,k,str(cores)],stdout=w,check=True)
            print(part,k,flush=True)
    x=pd.read_csv(path)
    assert not x.duplicated(['dataset','frame']).any()
    for k,a in x.groupby('dataset'):assert a.frame.tolist()==list(range(table.loc[k,'chunks']))
    res=x.drop(columns='frame').groupby('dataset').sum().sort_index()
    assert (res.input==table.input).all() and (res.archive_factual==table.archive).all()
    if part=='primary':
        q=pd.read_csv(folder/'usage/counts.csv',index_col='dataset').sort_index()
        for field in ['offered_values','scalars','ordered_channels']:assert (q[field]==res[field]).all()
    res.to_csv(arm/'counts.csv')
    stats=[]
    for unit in ['mask','archive']:
        ours=res[unit+'_factual']
        for k in modes[1:]:
            ctrl=res[unit+'_'+k]
            tied=(ours==ctrl)
            stats.append(dict(unit=unit,mode=k,factual=int(ours.sum()),changed=int(ctrl.sum()),wins=int((ours<ctrl).sum()),ties=int(tied.sum()),losses=int((ours>ctrl).sum()),
                saving_pct=float(100*(1-ours.sum()/ctrl.sum())),bytes_saved=int(ctrl.sum()-ours.sum())))
    z=pd.DataFrame(stats)
    z.to_csv(arm/'effects.csv',index=False)
    print(z.to_string(index=False),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('exe',type=Path);p.add_argument('folder',type=Path)
    p.add_argument('parts',nargs='+',choices=['primary','external'])
    a=p.parse_args();cores=len(os.sched_getaffinity(0))
    assert 1<=cores<=12
    for part in a.parts:check(a.exe,a.folder,part,cores)
