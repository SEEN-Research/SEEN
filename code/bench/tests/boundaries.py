"""Verify exact 100k-line cuts and independence under chunk reordering."""
from pathlib import Path
import tempfile,random,subprocess,argparse,os,sys
from roundtrip import pieces,run,check
def examine(exe,m,folder):
    # A variable number of digits and mixed byte separators. Include all byte codes except LF.
    rng=random.Random(30719)
    def test_block(j):
        prefix=bytes([12+j,128+j,0,31])
        body=b''.join(prefix+('%012d'%i).encode()+b'\tvalue='+str((i//11+j)%803).encode()+b' '*int(i%23==1)+b'\r\n'
                      for i in range(100000))
        assert body.count(b'\n')==100000
        return body
    a,b=test_block(0),test_block(1)
    # A third block exercises literal byte values, long strings and zero-length lines.
    tail=bytes(i for i in range(256)if i!=10)+b'\n\n\t\n'+b'001907 '*(1<<15)+rng.randbytes(123456).replace(b'\n',b'\0')+b'..'
    u=folder/'batch'
    v=folder/'reverse'
    u.mkdir();v.mkdir()
    assert check(exe,m,a+b+tail,0,100000,4,u,True)==3
    assert check(exe,m,b+a+tail,0,100000,2,v,True)==3
    def payload(d,i):
        raw=(d/'coded'/('chunk_'+str(i)+'.ilc') if i!=1 else d/'standalone').read_bytes()
        # Ignore position only. All other header and payload fields must agree.
        return raw[:5]+raw[9:]
    assert payload(u,0)==payload(v,1)and payload(u,1)==payload(v,0)and payload(u,2)==payload(v,2)
    with tempfile.TemporaryDirectory(dir=folder)as d:
        assert check(exe,m,a+b,0,100000,4,Path(d),False)==2
    print('PASS',m,'mixed separators, full tail, 100k boundaries, chunk independence and deterministic parallelism',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('exe',type=Path);p.add_argument('methods',nargs='+');a=p.parse_args()
    for m in a.methods:
        with tempfile.TemporaryDirectory()as d:examine(a.exe.resolve(),m,Path(d))
