"""Evaluate a named, frozen executable once per case on an explicitly secondary panel.
All archives are charged. This script does not run or replace the primary score.
"""
from pathlib import Path
from bench.trial import now,measure,persist
from bench.compare import read_trials
import os,sys,hashlib,random,argparse,json
import pandas as pd

def panel(name):
    if name=='trace':
        return 'Development',[f'Trace{i:02d}'for i in range(14)if i not in (0,7)]
    if name=='JB':return 'Independent',[f'JB{i:02}'for i in range(10)]
    if name in ('OB','SS','TT','CR','OS','LI','LO'):
        return 'Independent',[f'{name}{i:02d}'for i in range(16)]
    if name=='center':
        return 'Center',pd.read_csv('catalog/published_rq1.csv').dataset.tolist()
    if name=='yarn':
        return 'Additional',['Yarn']
    if name=='tiny':
        return 'Logs',[k for k in pd.read_csv('catalog/published_rq1.csv').dataset if (Path('inputs/Logs')/k/(k+'.log')).stat().st_size<=192*2**20]
    raise ValueError('panel')
def run(a):
    assert __debug__ and len(os.sched_getaffinity(0))==4
    binary=a.binary.resolve(strict=True)
    names=a.modes
    assert len(names)==len(set(names))and names
    for k in names:assert k.replace('_','').isalnum()and k.isascii()
    part,order=panel(a.panel)
    dest=a.destination
    dest.mkdir(exist_ok=False,parents=True)
    folder=Path('inputs')/part
    tasks=[]
    rnd=random.Random(587479)
    # Each file forms one complete matched block. Archive any failure and stop on error.
    for k in order:
        jobs=list(names)
        rnd.shuffle(jobs)
        tasks+=[(k,t)for t in jobs]
    with binary.open('rb')as f:h=hashlib.file_digest(f,'sha256').hexdigest()
    persist(dest/'plan.json',dict(tasks=tasks,panel=a.panel,start=now(),weight=0,binary=h,seed=587479))
    for k,t in tasks:
        src=folder/k/(k+'.log')
        measure(binary,t,src,dest/'outputs'/t/'run1'/k)
    groups=[];details=[]
    for t in names:
        raw,tab=read_trials(dest/'outputs',t,folder,order,repeated=False)
        details.append(raw);groups.append(tab)
    summary=pd.concat(groups,ignore_index=True)
    assert summary.byte_match.all()and len(summary)==len(tasks)
    pd.concat(details,ignore_index=True).to_csv(dest/'observations.csv',index=False)
    summary.to_csv(dest/'summary.csv',index=False)
    print(summary.groupby('mode')[['input','archive','chunks']].sum().to_string())
    persist(dest/'complete.json',dict(count=len(tasks),finish=now()))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('binary',type=Path);p.add_argument('panel');p.add_argument('destination',type=Path)
    p.add_argument('modes',nargs='+')
    run(p.parse_args())
