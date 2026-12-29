"""Physical record audit on ordered outputs only. Never read a partially decoded input."""
from pathlib import Path
import tempfile,subprocess,json,sys,csv
from score_log import P,INPUT,TIMES,E
fields='rows blank bytes out_rows out_blank out_bytes pairs token_rows line_index byte_offset exact_line exact_span'.split()
def audit(src,d,n):
    x=list(map(int,subprocess.check_output([E/'lineaudit',src,d,str(n)],text=True).strip().split(',')))
    assert len(x)==len(fields)
    return dict(zip(fields,x))
def fixtures():
    with tempfile.TemporaryDirectory()as t:
        d=Path(t)
        x=d/'a';a=d/'decompressed_chunk_0.log';b=d/'decompressed_chunk_1.log'
        x.write_bytes(b'a\n \nxx  y\nc')
        a.write_bytes(b'a\nxx y\n');b.write_bytes(b'c\n')
        v=audit(x,d,2)
        assert list(v.values())==[4,1,11,3,0,9,3,3,1,1,1,1],v
        a.write_bytes(b'a xx\ny\n')
        v=audit(x,d,2);assert v['token_rows']==1 and v['exact_span']==0
        a.write_bytes(b'a\n \nxx  y\n');b.write_bytes(b'c')
        assert audit(x,d,2)['exact_span']==3
        b.write_bytes(b'')
        assert audit(x,d,2)['pairs']==2
        print('fixtures PASS')
if __name__=='__main__':
    fixtures()
    for k in sys.argv[1:]:
        assert k in TIMES
        d=P/'replay/base01/LN'/k
        m=json.load((d/'measured.json').open())
        result=audit(INPUT/k/(k+'.log'),d/'restored',m['chunks'])
        assert (result['bytes'],result['out_bytes'],result['rows'])==(m['input'],m['restored'],m['lines'])
        out=P/'evidence'/'fidelity'/k
        out.mkdir(parents=True,exist_ok=False)
        with (out/'records.json').open('x')as s:json.dump(dict(dataset=k,**result),s,indent=2)
        print(k,result['rows'],result['pairs'],result['token_rows'],result['byte_offset'],result['exact_span'],flush=True)
