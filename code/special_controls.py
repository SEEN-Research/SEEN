"""Auxiliary artifacts. Execute only on fixed benchmark names under new private working directories."""
import os,re,sys,json,subprocess,shutil,math,csv,time,datetime,hashlib
from pathlib import Path
from score_log import TIMES,INPUT,P,E
from bench.trial import persist,now
def run(cmd,d,job):
    with (d/(job+'.log')).open('xb')as f:
        tic=time.monotonic_ns()
        env=os.environ.copy()
        for k in ('XZ_OPT','XZ_DEFAULTS','TAR_OPTIONS','GZIP'):env.pop(k,None)
        env["LC_ALL"]="C"
        p=subprocess.run(['/usr/bin/time','-f','%e,%U,%S,%P,%M','-o',job+'.times',*cmd],
                cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT)
        t=(time.monotonic_ns()-tic)*1e-9
    if p.returncode:raise RuntimeError(f'{job} exit {p.returncode}')
    row=(d/(job+'.times')).read_text().strip().split(',')
    return {job+'_ext_s':t,job+'_rss_kib':int(row[-1]),job+'_usr_s':float(row[1]),job+'_sys_s':float(row[2])}
def verify(k,mode,root):
    assert k in TIMES and re.fullmatch('[A-Za-z0-9]+',k)and len(os.sched_getaffinity(0))==4
    source=INPUT/k/(k+'.log')
    m=json.loads((source.parent/'origin.json').read_text())
    n=source.stat().st_size
    assert m['size']==n
    count=math.ceil(m['lines']/100000)
    d=P/'replay'/root/mode/k
    d.mkdir(parents=True,exist_ok=False)
    (d/'Logs'/k).mkdir(parents=True)
    (d/'Logs'/k/(k+'.log')).symlink_to(source)
    (d/'output').mkdir()
    dest=d/'output'/k
    assert not dest.exists()
    assert mode=='Denum4'or(mode=='Denum'and count<=4)
    cmd=[str(E/('denum_four'if mode=='Denum4'else'denum_hdr')),k,'100000','1']
    second=None
    files=[dest/f'compressed{i}.xz'for i in range(count)]
    start=now()
    persist(d/'arguments.json',dict(invocations=[cmd,second],cores=sorted(os.sched_getaffinity(0)),timestamp=start))
    print('begin',mode,k,m['size'],count,flush=True)
    met=run(cmd,d,'encode')
    archived=list(dest.glob('*.xz'))
    assert len(archived)==len(files)==count and set(archived)==set(files)and all(f.is_file()and f.stat().st_size>0 for f in files)
    z=sum(f.stat().st_size for f in files)
    row=dict(mode=mode,dataset=k,start=start,input=n,lines=m['lines'],input_id=m['sha256'],archive=z,chunks=count,
        cr=n/z,cs=n/2**20/met['encode_ext_s'],ds=None,byte_match=None,**met)
    persist(d/'compressed.json',row)
    if second:
        met=run(second,d,'decode')
        restored=d/'restored.log'
        length=restored.stat().st_size
        with restored.open('rb')as f:h=hashlib.file_digest(f,'sha256').hexdigest()
        ok=length==n and h==m['sha256']
        row.update(restore_id=h,byte_match=ok,restored=length,ds=(length/2**20/met['decode_ext_s'])if ok else None,**met)
    row['finish']=now()
    persist(d/'measured.json',row)
    print('observed',mode,k,round(row['cr'],3),round(row['cs'],2),row['byte_match'],flush=True)
    if row['byte_match'] is True:restored.unlink()
    if row['byte_match'] is False:raise RuntimeError('restoration mismatch '+k)
if __name__=='__main__':
    root,mode,*names=sys.argv[1:]
    assert re.fullmatch('[a-zA-Z0-9_]+',root)and mode in ('Denum','Denum4')
    errors=[]
    for name in names:
        try:verify(name,mode,root)
        except (RuntimeError,AssertionError,OSError)as ex:
            print('FAILED',name,type(ex).__name__,str(ex)[:110],flush=True);errors.append(name)
    if errors:
        print('failures',errors);sys.exit(1)
