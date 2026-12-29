"""Measure actual independent processes. No original content is passed to the decoder."""
import argparse, datetime, json,math, os, subprocess, time, csv, sys, re, tempfile
from pathlib import Path

def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()
def persist(path,payload):
    with path.open("x")as stream:
        json.dump(payload,stream,indent=2,allow_nan=False);stream.write('\n')
def check_file(raw,data,restore,manifest,step):
    """Check the physical line cut, archive charge and exact bytes, including an unterminated tail."""
    charged=list(data.iterdir())
    out=list(restore.iterdir())
    size=raw.stat().st_size
    assert len(charged)==len(manifest)==len(out)>0
    assert all(f.is_file() and not f.is_symlink()for f in [*charged,*out])
    bytes_seen,lines,compressed=0,0,0
    with raw.open('rb')as r:
        for j,(idx,n,z,codec)in enumerate(manifest):
            assert j==idx and 0<=codec<=255 and 29<=z
            block=restore/f"chunk_{j}.log"
            assert block.stat().st_size==n
            assert (data/f"chunk_{j}.ilc").stat().st_size==z
            local=0;nl=0;last=b''
            with block.open("rb")as f:
                while chunk:=f.read(4<<20):
                    if r.read(len(chunk))!=chunk:raise RuntimeError("byte mismatch at chunk "+str(j))
                    local+=len(chunk);nl+=chunk.count(b'\n');last=chunk[-1:]
            assert local==n
            count=nl+int(last not in (b'',b'\n'))
            if j+1<len(out):assert count==step and last==b'\n'
            else:assert int(size>0)<=count<=step
            lines+=count;bytes_seen+=n;compressed+=z
        assert not r.read(1)
    assert size==bytes_seen and compressed==sum(p.stat().st_size for p in charged)
    return bytes_seen,lines,compressed

def measure(exe,method,src,d,workers=4,step=100_000):
    assert __debug__ and workers>0 and step>0
    src=Path(src).resolve(strict=True)
    origin=json.loads((src.parent/'origin.json').read_text())
    assert src.stat().st_size==origin['size']>0
    assert src.stem==origin['dataset'] and src.is_file()
    exe=Path(exe).resolve(strict=True)
    d=Path(d).absolute()
    d.mkdir(parents=True,exist_ok=False)
    data=d/'frames';temp=Path(tempfile.mkdtemp(prefix='verify_',dir=d))
    restore=temp/'restored'
    cmd=[str(exe),'enc',method,str(workers),str(step),str(src),str(data)]
    inv=[str(exe),'dec',str(workers),str(data),str(restore)]
    start=now()
    cores=sorted(os.sched_getaffinity(0))
    persist(d/'arguments.json',dict(timestamp=start,cores=cores,load=os.getloadavg(),invocations=[cmd,inv]))
    def timed(lst,role):
        with (d/(role+'.csv')).open('xb')as out,(d/(role+'.log')).open('xb')as err:
            args=['/usr/bin/time','-f','%e,%U,%S,%P,%M','-o',role+'.times',*lst]
            tic=time.monotonic_ns()
            p=subprocess.run(args,stdout=out,stderr=err,cwd=d)
            wall=time.monotonic_ns()-tic
        if p.returncode:
            raise RuntimeError(f'{role} failed in {d.name} with status {p.returncode}')
        fields=(d/(role+'.times')).read_text().strip().split(',')
        elapsed,ut,st,cpu,rss=fields
        native,peak=re.fullmatch(r'elapsed_ns=(\d+) rss_kib=(\d+)\s*',(d/(role+'.log')).read_text()).groups()
        assert 0<int(native)<=wall and abs(float(elapsed)-wall*1e-9)<max(.3,wall*1e-9*.10)
        return dict(ext_s=wall*1e-9,native_s=int(native)*1e-9,usr_s=float(ut),sys_s=float(st),wall_s=float(elapsed),pct=cpu,rss_kib=int(rss),native_kib=int(peak))
    enc=timed(cmd,'encode')
    dec=timed(inv,'decode')
    tic=time.monotonic_ns()
    assert (d/'encode.csv').read_bytes()==(d/'decode.csv').read_bytes()
    with (d/'encode.csv').open()as f:manifest=[tuple(map(int,row))for row in csv.reader(f)]
    n,lines,z=check_file(src,data,restore,manifest,step)
    assert lines==origin['lines']and len(manifest)==math.ceil(lines/step)
    verify=(time.monotonic_ns()-tic)*1e-9
    answer=dict(dataset=origin['dataset'],mode=method,timestamp=start,finish=now(),workers=workers,
        step=step,cores=cores,input=n,restored=n,archive=z,lines=lines,chunks=len(manifest),input_id=origin['sha256'],
        cr=n/z,cs=n/2**20/enc['ext_s'],ds=n/2**20/dec['ext_s'],
        cs_native=n/2**20/enc['native_s'],ds_native=n/2**20/dec['native_s'],byte_match=True,token_match=True,
        verification_s=verify,**{'encode_'+k:v for k,v in enc.items()},**{'decode_'+k:v for k,v in dec.items()})
    persist(d/'measured.json',answer)
    # Retain all archives, commands, failure artifacts, measurements, source and scripts.
    # Only successful scratch copies that were just compared byte-for-byte are transient.
    for i in range(len(manifest)):(restore/f'chunk_{i}.log').unlink()
    restore.rmdir();temp.rmdir()
    print('PASS',method,src.stem,n,z,round(answer['cr'],4),round(answer['cs'],2),round(answer['ds'],2),round(verify,2),flush=True)
    return answer
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("exe",type=Path)
    ap.add_argument("method")
    ap.add_argument("folder",type=Path)
    ap.add_argument("output",type=Path)
    ap.add_argument("datasets",nargs='+')
    ap.add_argument('--step',type=int,default=100000)
    ap.add_argument('--workers',type=int,default=4)
    ap.add_argument('--repeats',type=int,default=1)
    ap.add_argument('--repeat-short',action='store_true')
    a=ap.parse_args()
    assert re.fullmatch(r'[A-Za-z0-9_.+-]+',a.method)
    assert len(set(a.datasets))==len(a.datasets)
    assert a.repeats>=1
    for rep in range(1,a.repeats+1):
        for k in a.datasets:
            assert re.fullmatch(r'[A-Za-z0-9_-]+',k)
            src=a.folder/k/(k+'.log')
            if a.repeat_short and rep>1 and src.stat().st_size>192*(2**20):continue
            root=a.output/a.method/f'run{rep}'/k
            result=measure(a.exe,a.method,src,root,a.workers,a.step)
            if rep>1:
                prev=json.load((a.output/a.method/"run1"/k/"measured.json").open())
                assert prev['archive']==result['archive'] and prev['input_id']==result['input_id']
if __name__=='__main__':main()
