"""Export aggregate evidence without raw paths, log tokens, launch paths or identities."""
from pathlib import Path
import csv,json,math,statistics,sys,os,subprocess
import numpy as np
import pandas as pd
from bench.compare import read_trials
from score_log import TIMES,INPUT
def read(p):return json.loads(Path(p).read_text())
def write(folder,name,records):
    path=folder/(name+'.csv')
    records=pd.DataFrame(records)
    assert len(records)>0
    records.to_csv(path,mode='x',index=False)
    print(name,len(records))
def provenance(folder):
    refs=[]
    for k,scope in [('lognexus','official RQ1 default and parallel'),('denum','four concurrent chunks and cstring header'),('loglite','fixed central chunks'),('logzip','cited only'),('logshrink','cited only')]:
        def git(*args):
            return subprocess.check_output(['git','-C','external/'+k,*args],text=True).strip()
        url=git('remote','get-url','origin')
        assert url.startswith('https://github.com/')
        refs.append(dict(name=k,repository=url,commit=git('rev-parse','HEAD'),scope=scope))
    write(folder,'upstream',refs)
    rec=read('catalog/loghub-record.json')
    entries={x['key']:x for x in rec['files']}
    files=[]
    for k in TIMES:
        m=read(INPUT/k/'origin.json')
        assert m['dataset']==k and m['archive_digest']==entries[m['archive']]['checksum']
        assert m['size']==sum(y['length']for y in m['members'])+m.get('added_newlines',0)
        q={x:m[x]for x in ['dataset','archive','archive_digest','order','sources','size','lines','sha256']}
        q.update(archive_bytes=entries[m['archive']]['size'],joins=m.get('added_newlines',0),empty=m.get('empty',0),chunks=math.ceil(m['lines']/100000))
        files.append(q)
    assert sum(x['size']for x in files)==65533532996 and sum(x['lines']for x in files)==378774984
    assert sum(x['chunks']for x in files)==3797
    write(folder,'inputs',files)
    zone=[]
    for r in range(1,4):
        for p in sorted(Path('inputs/Grid'+str(r)).glob('*/origin.json')):
            m=read(p)
            assert m['sources']==1 and m['chunks']==4 and m['lines']==400000
            assert files[list(TIMES).index(m['dataset'])]['sha256']==m['parent']
            zone.append(dict(quarter=r,**m))
    assert len(zone)==15
    write(folder,'timing_inputs',zone)
def small(folder):
    rows=[]
    for k in TIMES:
        q=read(Path('inputs/Center')/k/'origin.json')
        for opt in ('B','b'):
            v=read(Path('replay/center_aux')/('Lite_'+opt)/k/'measured.json')
            assert v['input_id']==q['sha256']and v['size']==q['size']
            for version,field in ([('B','archive'),('BZ','bz_archive'),('BL','bl_archive')]if opt=='B'else [('b','archive')]):
                arc=v.get(field)
                rows.append(dict(dataset=k,chunk=q['first_chunk'],method='LogLite-'+version,bytes=v['size'],archive=arc,
                    cr=v['size']/arc if arc else None,byte_match=v['byte_match'],token_match=v.get('token_match'),status=v['status']))
    write(folder,'lite_center',rows)
    a=pd.DataFrame(rows)
    print(a.groupby('method').agg({'cr':'mean','token_match':'sum','byte_match':'sum'}).to_string())
def operational(folder):
    rows=[]
    for k in TIMES:
        m=read(Path("evidence/fidelity")/k/'records.json')
        n=m['rows']-m['blank']
        assert m['pairs']==n==m['out_rows']-m['out_blank']and n==m['token_rows']
        assert 0<=m['exact_span']<=m['exact_line']<=n and m['exact_span']<=m['byte_offset']<=n
        assert m['line_index']<=n
        rows.append(m)
    write(folder,'physical_rows',rows)
def auxiliary(folder,name):
    if name=='Denum4':
        obs=[]
        for k in TIMES:
            p=Path('replay/sup01')/name/k
            m=read(p/'measured.json')
            origin=read(INPUT/k/'origin.json')
            assert origin['sha256']==m['input_id']and m['input']==origin['size']
            assert math.ceil(origin['lines']/100000)==m['chunks']
            files=list((p/'output'/k).glob('*.xz'))
            assert sum(t.stat().st_size for t in files)==m['archive']and len(files)==m['chunks']
            assert m['input']/m['archive']==m['cr']
            assert m['input']/2**20/m['encode_ext_s']==m['cs']
            assert m['ds']is None and m['byte_match']is None
            obs.append(m)
        tab=pd.DataFrame(obs)
    else:
        obs,tab=read_trials('evidence/baselines',name,INPUT,list(TIMES))
        assert len(obs)==38 and len(tab)==16
        write(folder,name+'_runs',obs)
    write(folder,name+'_summary',tab)
    print(name,tab.cr.mean(),tab.cs.mean(),tab.ds.mean()if name!='Denum4'else 'encode only')
if __name__=='__main__':
    folder=Path('evidence/ledgers')
    folder.mkdir(parents=True,exist_ok=True)
    for a in sys.argv[1:]:
        if a=='provenance':provenance(folder)
        elif a=='small':small(folder)
        elif a=='operational':operational(folder)
        else:auxiliary(folder,a)
