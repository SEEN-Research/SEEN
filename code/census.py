"""Source-independent exposure accounting on run-one frames, with fresh byte checks."""
from pathlib import Path
import argparse,os,subprocess
import pandas as pd
def run():
    p=argparse.ArgumentParser()
    for k in ['exe','run1','source','table','dest']:p.add_argument(k,type=Path)
    a=p.parse_args()
    assert __debug__ and len(os.sched_getaffinity(0))==4
    a.dest.mkdir(parents=True,exist_ok=False)
    inp=pd.read_csv(a.table).set_index('dataset')
    path=a.dest/'frames.csv'
    keys=['dataset','frame','input','retained_rows','ranked_rows','scalars','channels','single_or_atom','ordinary','zero_test','ordered_channels','offered_values','tests','hits','invalid','after_hit','duplicate']
    for q in ['hit','test']:keys.extend(q+'_'+k for k in ['hold','label','other','key','alternate','shift'])
    with path.open('xb')as out:
        out.write((','.join(keys)+'\n').encode());out.flush()
        for k in inp.index:
            subprocess.run([a.exe,a.run1,a.source,k,'4'],check=True,stdout=out)
            print(k,'OK',flush=True)
    f=pd.read_csv(path)
    assert set(f.dataset)==set(inp.index)and not f.duplicated(['dataset','frame']).any()
    for k,x in f.groupby('dataset'):
        assert x.frame.tolist()==list(range(inp.at[k,'chunks']))and x.input.sum()==inp.at[k,'input']
    q=f.drop(columns='frame').groupby('dataset',sort=True).sum()
    assert (6*q.offered_values==q.tests+q.invalid+q.after_hit+q.duplicate).all()
    q.to_csv(a.dest/'counts.csv')
    print(len(f),len(q),q.sum().to_dict())
if __name__=='__main__':run()
