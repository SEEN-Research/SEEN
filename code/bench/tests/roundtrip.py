"""Exact restoration, independent single-chunk decoding, boundary and process tests."""
import argparse,gzip,lzma,os,random,struct,subprocess,tempfile
from pathlib import Path

rng=random.Random(163701)
# No real data. Mixed-layout bytes, empty and partial rows, odd line counts.
smalls=[b'',b'\n',b'\n\nx',b'aa\nb\nc\n',b'no newline',b'\t \r\n 0 -0 65536 09876541\n\x00\n\n\r\n\xff',
        bytes(range(256))*117, b'9'*512+b'\n0\n'+b'123456789987654321'*90,
        (b'031 ; 4^9=0.\n'*181)+b'x\x00y\r\n'+b'X'*1024,
        '表\t🎵 0056.01/3.9\n\n'.encode()*33,
        b'\n'.join(rng.randbytes(i) for i in range(17,215)),
        b'v=+40000000, 99999.1 :0 003 ... 4\t\n'*1637]

smalls.extend([b'1',b'8\n',b'0:0',b'0:00:00',b'1.1.1.1',b'009.0.0.5\n'*2049,
               b'3:44:55.000 11-15-2026 009+999\n'*10240+b'003.0.8.9',
               b'1.'*128+b'\x00\x01\x02\x03\x04\n',b'0:0\n'*17+b'\n'*4096+b'0:0'])
def run(*args,failed=False):
    p=subprocess.run(list(map(str,args)),capture_output=True)
    assert (p.returncode==2 if failed else p.returncode==0),(args[:3],p.returncode,p.stderr.decode(errors='replace')[:360])
    assert not any(s in p.stderr for s in [b'Sanitizer',b'runtime error:',b'error: leak'])
    return p.stdout

def pieces(raw,K):
    pos=0;n=0
    for j,ch in enumerate(raw):
        if ch!=10:continue
        n+=1
        if n==K:
            yield raw[pos:j+1];pos=j+1;n=0
    if pos<len(raw) or not raw:yield raw[pos:]

def check(codec,method,raw,q,step,w,d,repeat):
    src=d/'source';src.write_bytes(raw)
    r=d/'restored';a=d/'coded'
    scores=run(codec,'enc',method,w,step,src,a)
    if repeat:
        assert scores==run(codec,'enc',method,1,step,src,d/'solo')
    src.unlink()
    back=run(codec,'dec',w,a,r)
    assert back==scores
    blocks=list(pieces(raw,step))
    assert len(blocks)==len(list(a.iterdir()))==len(list(r.iterdir()))==len(back.splitlines())
    for i,buf in enumerate(blocks):
        f=a/f'chunk_{i}.ilc'
        g=r/f'chunk_{i}.log'
        code=f.read_bytes()
        magic,flag,j,k,n,m=struct.unpack_from('<4sBIIQQ',code)
        assert magic==b'ILC1'and (i,len(blocks),len(buf),len(code)-29)==(j,k,n,m)
        assert list(map(int,scores.splitlines()[i].split(b',')))==[j,n,m+29,flag]
        assert g.read_bytes()==buf
        if flag==0:assert code[29:]==buf
        if flag==2:assert lzma.decompress(code[29:])==buf
        if flag==3:assert gzip.decompress(code[29:])==buf
        if repeat:assert (d/'solo'/f.name).read_bytes()==code
    idx=len(blocks)//2
    part=d/'standalone';(a/f'chunk_{idx}.ilc').rename(part)
    run(codec,'one',part,d/'one')
    assert (d/'one').read_bytes()==blocks[idx]
    run(codec,'dec',w,a,d/'broken',failed=True)
    (d/'cut').write_bytes(part.read_bytes()[:-1])
    run(codec,'one',d/'cut',d/'bad',failed=True)
    return len(blocks)
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('exe',type=Path)
    ap.add_argument('methods',nargs='+')
    ap.add_argument('--extra',default=0,type=int)
    a=ap.parse_args()
    data=list(smalls)
    data.extend(rng.randbytes(rng.randint(0,20220)) for _ in range(a.extra))
    for method in a.methods:
        total=0
        for q,raw in enumerate(data):
            step=3 if q<6 else (113 if q<10 else 259)
            with tempfile.TemporaryDirectory()as d:
                total+=check(a.exe.resolve(),method,raw,q,step,1+q%4,Path(d),q<12)
        print('PASS',method,len(data),'cases',total,'frames',flush=True)

if __name__=='__main__': main()
