"""Reconstruct fixed endpoints. Results are always dataset-level, never averaged per archive."""
import os,json,argparse,sys,math,statistics,itertools,datetime
from pathlib import Path
import pandas as pd
import numpy as np

METRICS=('cr','cs','ds')
COLS=list(METRICS)
READ=lambda p:pd.read_csv(p,float_precision='round_trip')
def exact_sign(w,n):
    """Two-sided fair sign test conditional on the number of non-tied datasets."""
    if n==0:return 1.0
    assert 0<=w<=n
    return float(min(1.0,2*sum(math.comb(n,k)for k in range(min(w,n-w)+1))/2**n))
def holm(p):
    p=np.asarray(p,float)
    assert np.isfinite(p).all()and (p>=0).all()and (p<=1).all()
    order=np.argsort(p,kind='stable')
    res=np.empty(len(p))
    res[order]=np.minimum(1,np.maximum.accumulate(p[order]*(len(p)-np.arange(len(p)))))
    return res
def evidence(row,input_path):
    m=json.loads((input_path/row['dataset']/'origin.json').read_text())
    assert m['sha256']==row['input_id']and m['size']==row['input']and m['lines']==row['lines']
    assert row['workers']==4 and len(set(row['cores']))==4 and row['step']==100000
    assert row['byte_match']is True and row['token_match']is True and row['restored']==m['size']
    assert m['size']>0 and row['archive']>0 and row['chunks']==math.ceil(m['lines']/row['step'])
    n=m['size']
    for k,expected in [('cr',n/row['archive']),('cs',n/2**20/row['encode_ext_s']),('ds',n/2**20/row['decode_ext_s'])]:
        assert math.isfinite(row[k])and row[k]>0 and math.isclose(row[k],expected,rel_tol=2e-15,abs_tol=0)
def verify_frames(data,row):
    data=Path(data);arc=data/'frames'
    assert (data/'encode.csv').read_bytes()==(data/'decode.csv').read_bytes()
    records=np.loadtxt(data/'encode.csv',dtype=np.int64,delimiter=',',ndmin=2)
    assert records.shape==(row['chunks'],4)
    assert np.array_equal(records[:,0],np.arange(len(records)))
    assert np.all(records[:,2]>=29) and records[:,2].sum()==row['archive']
    assert records[:,1].sum()==row['input']
    assert np.all((records[:,3]>=0)&(records[:,3]<256))
    assert len(list(arc.iterdir()))==len(records)
    for j,b in enumerate(records[:,2]):assert (arc/f'chunk_{j}.ilc').stat().st_size==b
    for label in ('encode','decode'):
        wall,usr,sys,pct,rss=(data/(label+'.times')).read_text().strip().split(',')
        assert int(rss)==row[label+'_rss_kib']and float(wall)==row[label+'_wall_s']
        assert row[label+'_native_s']<=row[label+'_ext_s'] and row[label+'_native_s']>0
def read_trials(source,method,input_path,datasets,repeated=True):
    path=Path(source)/method
    obs=[];avg=[]
    for k in datasets:
        d=json.loads((input_path/k/'origin.json').read_text())
        times=3 if repeated and d['size']<=192*2**20 else 1
        group=[]
        for rep in range(1,times+1):
            inp=path/f'run{rep}'/k
            row=json.loads((inp/'measured.json').read_text())
            assert row['dataset']==k and row['mode']==method
            evidence(row,input_path);verify_frames(inp,row)
            row['replicate']=rep
            row['cores']=','.join(str(x)for x in row['cores'])
            obs.append(row);group.append(row)
        assert len({v['archive']for v in group})==1
        item={c:group[0][c]for c in ['mode','dataset','input','input_id','archive','restored','chunks','lines','byte_match','token_match']}
        item['repeats']=times
        for field in ['cr','cs','ds','encode_ext_s','decode_ext_s','encode_usr_s','encode_sys_s','decode_usr_s','decode_sys_s','encode_rss_kib','decode_rss_kib']:
            vals=[r[field]for r in group]
            item[field]=statistics.median(vals)
            if field in METRICS:
                item[field+'_lo']=min(vals);item[field+'_hi']=max(vals)
        avg.append(item)
    return pd.DataFrame(obs),pd.DataFrame(avg)
def plan(x,y,printed):
    x=np.asarray(x,float);y=np.asarray(y,float);printed=np.asarray(printed,float)
    assert x.shape==y.shape==printed.shape==(16,3)
    assert all(np.isfinite(q).all()and (q>0).all()for q in (x,y,printed))
    win=x>y
    # Compare to the top of the rounding interval, not to a rounded difference.
    target=x>np.round(printed+.0005,4)
    both=win&target
    logdelta=np.log(x)-np.log(y)
    lift=np.exp(logdelta.mean())
    gm=np.exp(logdelta.mean(axis=0))
    avg=(x.mean(axis=0)>y.mean(axis=0))
    pass_gate=bool(win.sum()>=44 and both.sum()>=44 and avg.all()and lift>1)
    return dict(wins=int(win.sum()),per_metric=win.sum(axis=0).tolist(),printed_wins=int(target.sum()),
        joint_wins=int(both.sum()),joint_per_metric=both.sum(axis=0).tolist(),ties=int((x==y).sum()),
        gm_ratio=float(lift),gm_by_metric=gm.tolist(),new=x.mean(axis=0).tolist(),
        replay=y.mean(axis=0).tolist(),printed=printed.mean(axis=0).tolist(),
        higher_macro=avg.tolist(),above_published_macro=(x.mean(axis=0)>printed.mean(axis=0)).tolist(),
        quantitative_gate=pass_gate)
def effect(x,y,names,seed=268317,draws=32768):
    x=np.asarray(x,float);y=np.asarray(y,float);names=list(names)
    assert x.shape==y.shape==(len(names),3)and len(set(names))==len(names)>0
    assert np.isfinite(x).all()and np.isfinite(y).all()and (x>0).all()and (y>0).all()
    n=len(x);rnd=np.random.default_rng(seed)
    delta=np.log(x)-np.log(y)
    idx=rnd.integers(0,n,size=(draws,n))
    infer=np.exp(delta[idx].mean(axis=1))
    table=[]
    for j,q in enumerate(METRICS):
        win=int((x[:,j]>y[:,j]).sum());loss=int((x[:,j]<y[:,j]).sum())
        vals=x[:,j]/y[:,j]
        low,high=np.quantile(infer[:,j],[0.025,0.975])
        table.append(dict(endpoint=q,wins=win,ties=n-loss-win,losses=loss,ratio=np.exp(delta[:,j].mean()),
            low=low,high=high,p_sign=exact_sign(win,win+loss),worst=names[np.argmin(vals)],
            min_ratio=vals.min(),max_ratio=vals.max(),seed=seed,draws=draws))
    out=pd.DataFrame(table)
    out['p_holm']=holm(out.p_sign)
    return out
def sensitivities(x,y,ds):
    # Stable domain relationships: Distributed storage/compute, host systems,
    # mobile workloads, HPC clusters, networking/web and cloud coordination.
    families={'cluster':{'HDFS','Hadoop','Spark'},'hosts':{'Mac','Linux','Windows'},
              'mobile':{'HealthApp','Android'},'HPC':{'HPC','BGL','Thunderbird'},
              'network':{'Apache','OpenSSH','Proxifier'},'services':{'Zookeeper','OpenStack'}}
    assert set(ds)==set.union(*families.values())and sum(map(len,families.values()))==len(ds)==16
    out=[]
    for drop,group in {'none':set(),'Windows':{'Windows'},**families}.items():
        mask=np.array([d not in group for d in ds])
        a=x[mask];b=y[mask]
        for j,m in enumerate(METRICS):
            out.append(dict(excluded=drop,endpoint=m,datasets=len(a),wins=int((a[:,j]>b[:,j]).sum()),
                new=a[:,j].mean(),old=b[:,j].mean(),gmr=np.exp(np.log(a[:,j]/b[:,j]).mean())))
    return pd.DataFrame(out)
def compare(ref,summary,output):
    base=ref.set_index('dataset');new=summary.set_index('dataset').loc[base.index]
    assert len(new)==len(summary)==16 and new.index.is_unique and base.index.is_unique
    assert (base['bytes']==new.input).all() and (base.lines==new.lines).all()and (base.chunks==new.chunks).all()
    assert new.byte_match.all()and base.token_match.all() and np.array_equal(new.repeats,base.repeats)
    x=new[COLS].to_numpy(float);y=base[COLS].to_numpy(float)
    pub=base[['printed_'+k for k in METRICS]].to_numpy(float)
    p=base[['p_'+k for k in METRICS]].to_numpy(float)
    idx=list(base.index)
    result=plan(x,y,pub)
    result.update(parallel_sensitivity=(x>p).sum(axis=0).tolist(),parallel_total=int((x>p).sum()),metrics=COLS,
        single_corpus_cr=float(new.input.sum()/new.archive.sum()),reference_corpus_cr=float(base['bytes'].sum()/base.archive.sum()),
        total_archive=int(new.archive.sum()),reference_total=int(base.archive.sum()),cells=48)
    cells=[]
    for i,k in enumerate(idx):
        for j,m in enumerate(METRICS):
            cells.append(dict(dataset=k,metric=m,method=new.iloc[0]['mode'],candidate=x[i,j],published=pub[i,j],replay=y[i,j],
                parallel=p[i,j],fold=x[i,j]/y[i,j],host_win=x[i,j]>y[i,j],print_win=x[i,j]>round(pub[i,j]+.0005,4),
                joint=x[i,j]>max(y[i,j],round(pub[i,j]+.0005,4))))
    cell=pd.DataFrame(cells)
    assert result['joint_wins']==cell.joint.sum()and result['wins']==cell.host_win.sum()
    assert len(cell)==48 and not cell[['dataset','metric']].duplicated().any()
    effect(x,y,idx).to_csv(output/'paired.csv',index=False)
    sensitivities(x,y,idx).to_csv(output/'exclusions.csv',index=False)
    cell.to_csv(output/'endpoints.csv',index=False)
    with (output/'gate.json').open('x') as f:json.dump(result,f,allow_nan=False,indent=2)
    return result
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    for name in ['source','inputs','baseline','output']:a.add_argument('--'+name,type=Path,required=True)
    a.add_argument('--method',required=True);args=a.parse_args()
    ref=READ(args.baseline)
    raw,summary=read_trials(args.source,args.method,args.inputs,list(ref.dataset))
    args.output.mkdir(exist_ok=False,parents=True)
    raw.to_csv(args.output/'observations.csv',index=False);summary.to_csv(args.output/'metrics.csv',index=False)
    print(json.dumps(compare(ref,summary,args.output),indent=2))
