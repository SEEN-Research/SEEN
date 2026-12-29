"""Paired process comparisons on disjoint telemetry and fixed four-chunk timing samples.
Reads the locked candidate and runs an unmodified LogNexus reference sequentially.
The caller controls CPU affinity, the order is specified by a seed, no retries for bad scores.
"""
import sys,os,json,platform,hashlib,random,time,datetime,csv,argparse,subprocess
from pathlib import Path
import pandas as pd
import score_log as ln
from bench.trial import measure,persist,now

DEFAULT=ln.INPUT
P=ln.P

def collection(kind,service):
    if kind=='timing':
        return [('Grid'+str(w),k)for w in (1,2,3)for k in ('BGL','HDFS','Spark','Thunderbird','Windows')]
    if kind=='external':
        if service=='JB':return [('Independent',service+f'{i:02}')for i in range(10)]
        assert service in ('OB','SS','TT','CR','OS','LI','LO')
        return [('Independent',service+f'{i:02}')for i in range(16)]
    if kind=='join':
        return [('Assembly','Hadoop')]
    if kind=='short':
        return [('Logs',k)for k in ln.TIMES if (DEFAULT/k/(k+'.log')).stat().st_size<=192*2**20]
    raise ValueError(kind)
def schedule(kind,service):
    tasks=collection(kind,service)
    g=random.Random(872343+['timing','external','join','short'].index(kind))
    g.shuffle(tasks)
    heads=['LN','trial']*(len(tasks)//2)+(['LN'] if len(tasks)%2 else [])
    g.shuffle(heads)
    return [(role,k,first)for (role,k),first in zip(tasks,heads)]
def warmed(path):
    with path.open('rb') as src:
        while src.read(4<<20):pass
def paired(folder,target,exe,method,kind):
    cpus=sorted(os.sched_getaffinity(0))
    assert len(cpus)==4
    schedule_list=schedule(kind,target)
    persist(folder/'schedule.json',dict(schedule=schedule_list,cores=cpus,start=now(),kind=kind,transfer=target))
    lng=[]
    for j,(role,k,first) in enumerate(schedule_list):
        seq=('LN','trial')if first=='LN'else('trial','LN')
        src=P/'inputs'/role/k/(k+'.log')
        item=json.loads((src.parent/'origin.json').read_text())
        assert item['dataset']==k
        # Separate fresh processes, pre-read the same bytes before each method.
        for job in seq:
            warmed(src)
            if job=='LN':
                tag=f'c_{folder.parent.name}_{kind}_{j:02}'
                ln.INPUT=P/'inputs'/role
                if kind=='external':ln.TIMES[k]='0.02'
                d=P/'replay'/tag/'LN'/k
                assert not d.exists()
                try:
                    ln.measure(k,'LN',tag)
                except (RuntimeError,AssertionError,subprocess.CalledProcessError) as err:
                    if kind!='external': raise
                    msg=type(err).__name__+' status '+str(getattr(err,'returncode','invalid'))
                    print('INCOMPATIBLE',role,k,msg,flush=True)
                    lng.append(dict(role=role,first=first,id=j,dataset=k,mode='LN',status=msg))
                    continue
                row=json.loads((d/'measured.json').read_text())
            else:
                row=measure(exe,method,src,folder/'proposed'/role/k)
            assert row['input']==item['size']and row['lines']==item['lines']
            assert row['token_match'] is True and (row['byte_match'] is True or job=='LN')
            keys=['dataset','mode','input','restored','archive','chunks','lines','cr','cs','ds','token_match','byte_match',
                  'encode_rss_kib','decode_rss_kib','encode_ext_s','decode_ext_s','encode_usr_s','decode_usr_s','encode_sys_s','decode_sys_s']
            lng.append(dict(role=role,first=first,id=j,status='OK',**{v:row[v]for v in keys}))
        # Write a durable, per-pair record as soon as the comparison is complete.
        persist(folder/f'pair_{j:02}.json',lng[-2:])
    tab=pd.DataFrame(lng)
    assert len(tab)==2*len(schedule_list)
    assert (tab[tab['mode']==method].status=='OK').all()
    tab.to_csv(folder/'observations.csv',index=False)
    complete=[]
    for i,g in tab.groupby('id'):
        assert len(g)==2 and g.dataset.nunique()==1
        if (g.status!='OK').any():continue
        z=g.set_index('mode');q=z.loc[method];r=z.loc['LN']
        assert q.input==r.input and q.lines==r.lines and q.chunks==r.chunks
        t=dict(id=i,role=q.role,dataset=q.dataset,first=q['first'],input=q.input)
        for metric in ['cr','cs','ds']:
            t[metric+'_test']=q[metric];t[metric+'_reference']=r[metric];t[metric+'_ratio']=q[metric]/r[metric]
        complete.append(t)
    print('validated',len(complete),'pairs of',len(schedule_list))
    pd.DataFrame(complete).to_csv(folder/'contrasts.csv',index=False)
    if len(complete)!=len(schedule_list) and kind!='external':raise RuntimeError("incomplete timing pair")
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('locked',type=Path)
    parser.add_argument('kind',choices=('external','short','join','timing'))
    a=parser.parse_args()
    block=json.loads(a.locked.read_text())
    exe=P/block['exe'];method=block['method']
    with exe.open('rb')as f:assert hashlib.file_digest(f,'sha256').hexdigest()==block['exe_id']
    location=P/'evidence'/block['key']/a.kind
    location.mkdir(parents=True,exist_ok=False)
    paired(location,block['application'],exe,method,a.kind)
