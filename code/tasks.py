"""Portable orchestration for measured panels. Run outside the source tree.
Every stage has a named input and destination. A failed stage is preserved.
"""
from pathlib import Path
import argparse,shutil,csv,hashlib,json,os,sys,subprocess
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
CODE=ROOT/'code'
CFG=json.loads((ROOT/'protocols'/'profile.json').read_text())
KEY=CFG['key'];METHOD=CFG['method']
ORDER='Linux Proxifier Apache Zookeeper Mac HealthApp HPC Hadoop OpenStack OpenSSH Android BGL HDFS Spark Windows Thunderbird'.split()
EXE=Path('env/bin/study')
def call(*args,affinity=None):
    cmd=[str(x)for x in args]
    if affinity:cmd=['taskset','-c',affinity,*cmd]
    print('+',*cmd,flush=True)
    subprocess.run(cmd,check=True)
def py(script,*args,parallel=False):
    call(sys.executable,CODE/script,*args,affinity=PARALLEL if parallel else FOUR)
def digest(p):
    with Path(p).open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def put(q,o):
    with q.open('x')as handle:json.dump(o,handle,indent=2)
def build():
    elf=EXE.absolute()
    call('bash',CODE/'bench/build.sh',CFG['header'],elf)
    meta=dict(key=KEY,method=METHOD,exe=str(EXE),exe_id=digest(EXE),application=CFG['external'])
    put(Path('records/executable.json'),meta)
def compile_cpp(src,dest):
    inc=['-idirafter',os.environ['CODEC_INCLUDE']]if os.getenv('CODEC_INCLUDE')else []
    flags=lambda name,default='':os.getenv(name,default).split()
    assert not dest.exists()
    call(os.getenv('CXX','g++'),'-std=c++20','-O3','-DNDEBUG','-pthread','-I'+str(CODE/'bench'),*inc,*flags('CPPFLAGS'),src,'-o',dest,
         *flags('LDFLAGS'),*flags('LDLIBS','-l:libzstd.so.1 -l:liblzma.so.5 -l:liblz4.so.1 -lz'))
def selftest():
    for test in CFG['checks']:
        exe=Path('env/bin')/('test_'+test)
        compile_cpp(CODE/'bench/tests'/(test+'.cpp'),exe)
        call(exe)
    py('bench/tests/score_test.py')
    py('bench/tests/roundtrip.py',EXE,*CFG['tests'])
    py('bench/tests/boundaries.py',EXE,METHOD,CFG['arms'][0])
def full(mode,area,repeat=True):
    times=['--repeats','3','--repeat-short']if repeat else []
    py('bench/trial.py',EXE,mode,'inputs/Logs',area,*ORDER,*times)
def center():
    from lite import prepare,TIMES
    for k in TIMES:prepare(k)
def check_inputs():
    items=pd.read_csv(ROOT/'protocols/inputs.csv')
    assert set(items.dataset)==set(ORDER)
    for v in items.itertuples(index=False):
        d=Path('inputs/Logs')/v.dataset
        actual=json.loads((d/'origin.json').read_text())
        assert actual['lines']==v.lines and actual['size']==v.size and actual['sha256']==v.sha256
        assert digest(d/(v.dataset+'.log'))==v.sha256
        print('aligned',v.dataset,v.size,flush=True)
    dest=Path('evidence/ledgers/inputs.csv')
    if not dest.exists():shutil.copyfile(ROOT/'protocols/inputs.csv',dest)
    assert digest(dest)==digest(ROOT/'protocols/inputs.csv')
def reference():
    short=[k for k in ORDER if (Path('inputs/Logs')/k/(k+'.log')).stat().st_size<=192*2**20]
    assert len(short)==11 and PARALLEL
    py('score_log.py','base01','LN',*ORDER)
    py('score_log.py','parallel01','LNP',*ORDER,parallel=True)
    for t in ['short2','short3']:py('score_log.py',t,'LN',*short)
    py('reconcile.py')
    py('lineaudit.py',*ORDER)
    py('ledger.py','operational')
def controls():
    for mode in ['zstd3','zstd19','xz6','gzip6','lz4']:
        full(mode,'evidence/baselines')
        py('ledger.py',mode)
    for mode in ['Denum4']:
        py('special_controls.py','sup01',mode,*ORDER)
        py('ledger.py',mode)
    # The same lower central segments also serve as the codec ablation inputs.
    py('lite.py')
    py('ledger.py','small')
def extra():
    if CFG['external']=='LI':
        py('liberty.py')
        py('cfdr_hold.py')
    else:
        py(CFG['external_build'])
def actions(stage):
    e=Path('evidence')/KEY
    if stage=='build':build()
    elif stage=='selftest':selftest()
    elif stage=='baselines':
        call('bash',CODE/'compile_references.sh','--all-controls')
    elif stage=='download':py('loghub_get.py','all')
    elif stage=='extract':
        py('loghub_unpack.py',*ORDER)
        check_inputs()
        py('prepare_controls.py')
    elif stage=='verify-inputs':check_inputs()
    elif stage=='reference':reference()
    elif stage=='primary':
        full(METHOD,e/'primary')
        py('bench/compare.py','--source',e/'primary','--method',METHOD,'--inputs','inputs/Logs',
           '--baseline','evidence/replay_v1/same_host.csv','--output',e/'primary_report')
    elif stage=='other-systems':controls()
    elif stage=='ablate':
        for mode in CFG['arms']:full(mode,e/'ablation')
        if CFG.get('matched'):full(CFG['matched'],e/'ablation',False)
    elif stage=='sample':
        if not Path('inputs/Center').is_dir():center()
        py('postpanel.py',EXE,'center',e/'center_controls',*CFG['center'])
    elif stage=='timing':
        for kind in ['short','timing','join']:py('crossover.py','records/executable.json',kind)
    elif stage=='transfer':
        extra()
        py('crossover.py','records/executable.json','external')
        py('postpanel.py',EXE,CFG['external'],e/'transfer_controls',*CFG['extarms'])
    elif stage=='mechanism':
        if CFG.get('sim'):py(CFG['sim']+'.py',EXE,e/'sim')
        if 'census.cpp'in CFG['kits']:
            exe=Path('env/bin/census')
            compile_cpp(CODE/'census.cpp',exe)
            py('census.py',exe,e/'primary'/METHOD/'run1','inputs/Logs',e/'primary_report/metrics.csv',e/'usage')
    elif stage=='fixed-routes':
        exe=Path('env/bin/intervention')
        compile_cpp(CODE/'intervention.cpp',exe)
        py('intervention.py',exe,e,'external','primary')
    elif stage=='aligned':
        py('aligned.py',e,'--profile',ROOT/'protocols/profile.json')
    else:raise ValueError(stage)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Run without Python optimization flags')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work',type=Path)
    parser.add_argument('stage',nargs='+',choices=['build','selftest','baselines','download','extract','verify-inputs','reference','primary','other-systems','ablate','sample','timing','transfer','mechanism','fixed-routes','aligned'])
    parser.add_argument('--cores',default='0-3',help='four different physical cores')
    parser.add_argument('--parallel',default='0-15',help='sixteen cores for LogNexus parallel')
    a=parser.parse_args()
    FOUR=a.cores;PARALLEL=a.parallel
    w=a.work.resolve()
    assert (w/'STUDY_WORKSPACE').is_file()and not w.is_relative_to(ROOT)
    os.chdir(w);os.umask(0o077)
    os.environ.update(I=str(w),TMPDIR=str(w/'tmp'),PYTHON=sys.executable,
        PYTHONDONTWRITEBYTECODE='1',PYTHONPATH=str(CODE),LC_ALL='C',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
    for p in ['evidence/ledgers','inputs/Independent','inputs/comparison-sources']:(w/p).mkdir(exist_ok=True)
    src=ROOT/'protocols/published_rq1.csv';dest=w/'catalog/published_rq1.csv'
    if not dest.exists():shutil.copyfile(src,dest)
    assert digest(dest)==digest(src)
    for step in a.stage:
        if step not in ['build','baselines','download','extract','verify-inputs','reference']:
            assert digest(EXE)==json.loads(Path('records/executable.json').read_text())['exe_id']
        actions(step)
