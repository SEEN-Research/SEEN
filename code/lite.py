"""One central physical block per source for the independent LogLite streaming controls.
Use the untouched CLIs with a compiler include shim. No decision uses these outputs.
"""
import subprocess,json,math,time,sys,csv,hashlib
from pathlib import Path
from score_log import P,E,INPUT,TIMES
from bench.trial import persist,now
F=P/'inputs'/'Center'
def prepare(k):
    d=F/k;d.mkdir(parents=True,exist_ok=False)
    origin=json.loads((INPUT/k/'origin.json').read_text())
    q=P/'evidence'/'baselines'/'zstd3'/'run1'/k
    rows=[tuple(map(int,t))for t in csv.reader((q/'encode.csv').open())]
    assert sum(x[1]for x in rows)==origin['size']and len(rows)==math.ceil(origin['lines']/100000)
    i=(len(rows)-1)//2;length=rows[i][1];a=sum(x[1]for x in rows[:i])
    with (INPUT/k/(k+'.log')).open('rb')as f:
        f.seek(a);v=f.read(length)
    n=v.count(b'\n')+int(not v.endswith(b'\n'))
    assert n==min(100000,origin['lines']) and len(v)==length
    max_length=1+max(map(len,v.split(b'\n')))
    (d/(k+'.log')).write_bytes(v)
    persist(d/'origin.json',dict(dataset=k,first_chunk=i,lines=n,size=length,start=a,end=a+length,sources=1,parent=origin['sha256'],max_length=max_length,sha256=hashlib.sha256(v).hexdigest()))
def examine(k,v):
    src=F/k/(k+'.log');meta=json.loads((src.parent/'origin.json').read_text())
    d=P/'replay'/'center_aux'/('Lite_'+v)/k
    d.mkdir(exist_ok=False,parents=True)
    exe=E/('loglite_'+v)
    commands=[[exe,'--compress','--file-path',src,'--com-output-path','stream.bin'],
              [exe,'--decompress','--file-path','stream.bin','--decom-output-path','recover.log']]
    if v=='B':commands.extend([['zstd','-q','--single-thread','-3','stream.bin','-o','extra.zst'],['zstd','-q','-d','extra.zst','-o','test.zst.bin'],['xz','-k','-6','-T1','stream.bin'],['xz','-dc','-T1','stream.bin.xz']])
    persist(d/'arguments.json',dict(commands=[[str(i)for i in q]for q in commands],start=now()))
    result=dict(dataset=k,option=v,size=meta['size'],input_id=meta['sha256'],status='PENDING',byte_match=False)
    try:
        if meta['max_length']>=2**15:
            result['status']='unrepresentable length'
            return
        for j,cmd in enumerate(commands):
            with (d/f'run{j}.log').open('xb')as f:
                start=time.monotonic_ns()
                if j==5:
                    p=subprocess.run(cmd,cwd=d,stdout=subprocess.PIPE,stderr=f,timeout=240)
                    assert p.stdout==(d/'stream.bin').read_bytes()
                else:p=subprocess.run(cmd,cwd=d,stdout=f,stderr=f,timeout=240)
                result['wall_'+str(j)]=(time.monotonic_ns()-start)*1e-9
                if p.returncode!=0:
                    result['status']='step %d exit %d'%(j,p.returncode)
                    return
            if j==0:result['archive']=(d/'stream.bin').stat().st_size
            if j==1:
                r=(d/'recover.log').read_bytes()
                result['restored']=len(r);result['byte_match']=r==src.read_bytes()
                result['token_match']=r.split()==src.read_bytes().split()
            if j==3:
                assert (d/'test.zst.bin').read_bytes()==(d/'stream.bin').read_bytes()
                result['bz_archive']=(d/'extra.zst').stat().st_size
            if j==5:result['bl_archive']=(d/'stream.bin.xz').stat().st_size
        result['status']='OK' if result['byte_match']else 'different bytes'
    except subprocess.TimeoutExpired:result['status']='timeout'
    finally:
        persist(d/'measured.json',result)
        print(k,v,result['status'],result.get('archive'),result.get('bl_archive'),flush=True)
if __name__=='__main__':
    for k in TIMES:prepare(k)
    for k in TIMES:
        for v in ('B','b'):examine(k,v)
