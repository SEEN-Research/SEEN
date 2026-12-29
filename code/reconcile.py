"""Independently reconstruct the primary baseline table from verified filesystem state."""
from pathlib import Path
import argparse, json,sys,csv,re,math,statistics,datetime
import pandas as pd
import numpy as np

def obj(p):return json.loads(p.read_text())
def verify(basename,k,run,mode,tau,role='Logs'):
    d=Path("replay")/run/mode/k
    m=obj(d/'measured.json')
    iv=obj(d/'arguments.json')
    inv=iv["invocations"]
    q=Path('inputs')/role/k
    origin=obj(q/'origin.json')
    src=q/(k+'.log')
    t='4' if mode=='LNP' else '1'
    assert iv['cores']==sorted(set(iv['cores'])) and len(iv['cores'])==(16 if mode=='LNP' else 4)
    assert Path(inv[0][1]).name==src.name and inv[0][2:]==[k,'100000','4',t,t,str(tau)]
    assert Path(inv[0][0]).name=='LogNexus_compress'and Path(inv[1][0]).name=='LogNexus_decompress'
    assert inv[1][-1]==k and inv[1][2]==inv[2][3]and inv[2][2]==inv[0][1]
    assert Path(inv[2][1]).name=="verify_token_roundtrip.py"and inv[2][-2]=='--json'
    assert inv[1][1].endswith('/output_'+k+'_lognexus')
    v=obj(d/'verified.json')
    n=src.stat().st_size
    assert (k,mode,tau)==(m['dataset'],m['mode'],m['tau'])
    assert m['input']==origin['size']==n==v['original_bytes']
    assert m['lines']==origin['lines']
    assert v['original_line_count'] in (origin['lines'],origin['lines']-1)
    assert m['tokens']==v['token_count']==v['restored_token_count']
    assert m['token_match']is True and v['token_match']is True and v['original_token_stream_sha256']==v['restored_token_stream_sha256']
    # A byte length difference alone is a proof of inequality. Otherwise the authors'
    # verifier computes both byte digests and we bind the source to the origin metadata.
    assert v['original_sha256']in ('not_computed',origin['sha256'])
    if n==v['restored_bytes']:
        assert v['original_sha256']==origin['sha256'] and v['restored_sha256']!='not_computed'
    same=n==v['restored_bytes'] and v['original_sha256']==v['restored_sha256']
    assert same==v['byte_match']==m['byte_match']
    count=math.ceil(origin['lines']/100000)
    assert count==v['chunks']==m['chunks']
    folder=d/('output_'+k+'_lognexus')
    encoded=sorted(folder.glob('compressed_*.tar.xz'),key=lambda p:int(p.name[11:-7]))
    restored=sorted((d/'restored').glob('decompressed_chunk_*.log'),key=lambda p:int(p.stem.rsplit('_',1)[1]))
    assert [x.name for x in encoded]==[f'compressed_{i}.tar.xz'for i in range(count)]
    assert [x.name for x in restored]==[f'decompressed_chunk_{i}.log'for i in range(count)]
    assert set(folder.iterdir())==set(encoded)and all(x.is_file()and x.stat().st_size>0 for x in encoded)
    z=sum(x.stat().st_size for x in encoded);r=sum(x.stat().st_size for x in restored)
    assert z==m['archive']and r==m['restored']==v['restored_bytes']
    def timer(job):
        t=(d/(job+'.times')).read_text().strip().split(',')
        sec=m[job+'_ext_s']
        assert sec>0 and float(t[0])==m[job+'_wall_s'] and int(t[4])==m[job+'_rss_kib']
        assert abs(sec-float(t[0]))<=max(.5,sec*.01)
        return sec
    ec,dc=timer('encode'),timer('decode')
    np.testing.assert_allclose([n/z,n/2**20/ec,r/2**20/dc],[m['cr'],m['cs'],m['ds']],rtol=2e-15,atol=0)
    enc_log=(d/'encode.log').read_text(errors='replace')
    dec_log=(d/'decode.log').read_text(errors='replace')
    assert 'An exception occurred'not in enc_log and '--- Decompression Complete ---'in dec_log
    native=lambda label:float(re.search(r'^'+label+r':\s+([0-9.]+)',enc_log,re.M)[1])
    assert native('Compression Speed')==m['cs_native']and abs(native('Compression Ratio')-n/z)<=.00051
    assert native('Total Chunks')==count and native('Total compressed size')==z
    item={**m,'id':run,'replicate':basename,'cores':','.join(map(str,iv['cores'])),'started_utc':iv['start'],
           'missing_bytes':int(n-r),'input_id':origin['sha256'],'token_id':v['original_token_stream_sha256'],
           'decode_native_s':float(re.search(r'Time:\s+([0-9.]+)s',dec_log)[1])}
    return item
def evaluate(limit=False):
    path=Path('external/lognexus/configs/paper_thresholds.csv')
    settings={x['dataset']:x['threshold_ratio']for x in csv.DictReader(path.open())}
    pub=pd.read_csv("catalog/published_rq1.csv",float_precision='round_trip').set_index('dataset')
    assert list(settings)==pub.index.tolist()and len(pub)==16
    results=[]; rows=[]
    for k,tau in settings.items():
        profiles=[(1,'base01','LN'),(1,'parallel01','LNP')]
        if (Path('inputs/Logs')/k/(k+'.log')).stat().st_size<=192*(2**20):
            profiles.extend([(2,'short2','LN'),(3,'short3','LN')])
        if limit and not all((Path('replay')/id/md/k/'measured.json').exists()for _,id,md in profiles):continue
        values=[verify(i,k,id,md,tau)for i,id,md in profiles]
        results.extend(values)
        assert len({i['token_id']for i in values})==1
        assert len({i['input_id']for i in values})==1
        group=[v for v in values if v['mode']=='LN']
        p=values[1];q=values[0]
        r=dict(dataset=k,tau=tau,bytes=q['input'],lines=q['lines'],chunks=q['chunks'],restored=q['restored'],tokens=q['tokens'],token_match=q['token_match'],byte_match=q['byte_match'],p_byte_match=p['byte_match'],repeats=len(group),archive=q['archive'])
        for m in ('cr','cs','ds'):
            cell=[x[m]for x in group]
            for stat,f in [('',statistics.median),('_lo',min),('_hi',max)]:
                r[m+stat]=f(cell)
            r['first_'+m]=q[m]
            r['printed_'+m]=float(pub.loc[k,'ln_'+m])
            r['p_'+m]=p[m]
        r.update(first_native_cs=q['cs_native'],p_native_cs=p['cs_native'],printed_p_cs=pub.loc[k,'lnp_cs'],rel_cr_pct=100*(r['cr']/r['printed_cr']-1))
        rows.append(r)
    print('complete sets',len(rows),'verified runs',len(results))
    tab=pd.DataFrame(rows);raw=pd.DataFrame(results)
    assert len(tab)>0
    print(tab[['dataset','cr','printed_cr','rel_cr_pct','cs','ds','byte_match']].round(4).to_string(index=False))
    vals={k:float(tab[k].mean()) for k in ('cr','cs','ds','printed_cr','printed_cs','printed_ds','first_native_cs','first_cs','first_ds','p_cr','p_cs','p_native_cs','p_ds')}
    vals.update({k:int(tab[k].sum())for k in ('lines','tokens','bytes','restored','chunks','byte_match','p_byte_match','token_match')})
    vals.update(max_abs_cr_pct=tab.rel_cr_pct.abs().max(),macro_cr_rel_pct=100*(vals['cr']/vals['printed_cr']-1))
    print(json.dumps(vals,indent=1))
    if not limit:
        assert len(tab)==16 and len(raw)==54
        assert vals['token_match']==16 and vals['chunks']==3797 and vals['bytes']==65533532996
        assert vals['max_abs_cr_pct']<2 and abs(vals['macro_cr_rel_pct'])<1
        folder=Path('evidence/replay_v1')
        folder.mkdir(parents=True,exist_ok=False)
        raw.to_csv(folder/'observations.csv',index=False)
        tab.to_csv(folder/'same_host.csv',index=False)
        (folder/'values.json').write_text(json.dumps(vals,indent=2,allow_nan=False)+'\n')
        print('WROTE',folder)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--partial',action='store_true')
    evaluate(p.parse_args().partial)
