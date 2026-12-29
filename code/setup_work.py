"""Stage manifests and pinned third-party source files in a separate Linux work tree.
Run inside the supplied package on a research host. This script never executes
downloaded code. Inspect the source files before compiling them.
"""
from pathlib import Path
import argparse,hashlib,sys,os,re,json,shutil,subprocess
RELEASE=Path(__file__).resolve().parents[1]
MARKER=b'Independent log compression replay workspace\n'
STAGING=['source','catalog','tmp','cache','external','env','env/bin','inputs','logs','records','replay','evidence','archive']
def plain(root,path):
    """Refuse a path that leaves the workspace through a link at any level below its root."""
    for part in [path,*path.parents]:
        if part==root:return
        if part.is_symlink():raise ValueError(f'{part.relative_to(root)} is a link. The workspace must hold real files and directories')
    raise ValueError('path outside the workspace')
def workspace(root,groups):
    """Decide whether root can be used. Reads only, so a refused path is left untouched."""
    root=root.resolve()
    if root in (Path(root.anchor),Path.home().resolve()):raise ValueError('use a dedicated workspace directory')
    if root.is_relative_to(RELEASE)or RELEASE.is_relative_to(root):raise ValueError('use a workspace outside the release')
    if not root.exists():
        if not next(p for p in root.parents if p.exists()).is_dir():raise ValueError('a parent of the workspace is a file')
        return root
    if not root.is_dir():raise ValueError('the workspace path is not a directory')
    marker=root/'STUDY_WORKSPACE'
    if marker.is_symlink()or marker.exists()and not(marker.is_file()and marker.read_bytes()==MARKER):raise ValueError('foreign STUDY_WORKSPACE file')
    if not marker.exists()and any(root.iterdir()):raise ValueError('the first launch requires a new or empty workspace')
    for name in [*STAGING,*('external/'+k for k in groups)]:
        path=root/name;plain(root,path)
        if path.exists()and not path.is_dir():raise ValueError(name+' is not a directory')
    return root
def write_once(root,path,b):
    plain(root,path)
    path.parent.mkdir(exist_ok=True,parents=True)
    if path.exists():
        if path.read_bytes()!=b:raise ValueError('conflict in '+path.name)
    else:
        with path.open('xb')as f:f.write(b)
def verify(data,q):
    if len(data)!=q['size']or hashlib.sha256(data).hexdigest()!=q['sha256']:raise ValueError('source mismatch '+q['name'])
def setup(root,metadata,groups,mirror):
    os.umask(0o077)
    if not __debug__:raise RuntimeError('assertions are required')
    root=workspace(root,groups)
    root.mkdir(exist_ok=True,parents=True)
    write_once(root,root/'STUDY_WORKSPACE',MARKER)
    for k in STAGING:(root/k).mkdir(parents=True,exist_ok=True)
    for path in sorted(metadata.glob('*.json')):
        if path.stem=='loghub-record' or re.fullmatch(r'z\d+',path.stem):
            write_once(root,root/'catalog'/path.name,path.read_bytes())
    manifest=json.loads((metadata/'upstream_sources.json').read_text())
    for k in groups:
        spec=manifest[k]
        match=re.fullmatch(r'https://github.com/([a-zA-Z0-9./_-]+)\.git',spec['repo'])
        assert match and re.fullmatch('[0-9a-f]{40}',spec['commit'])
        prefix='https://raw.githubusercontent.com/'+match[1]+'/'+spec['commit']+'/'
        j=0
        for item in spec['files']:
            name=item['name']
            assert '..' not in Path(name).parts and not Path(name).is_absolute()
            path=root/'external'/k/name;plain(root,path)
            if path.exists():
                content=path.read_bytes()
            elif mirror:
                content=(mirror/k/name).read_bytes()
            else:
                import requests  # needed only to fetch
                with requests.get(prefix+name,timeout=(20,90))as response:
                    response.raise_for_status()
                    content=response.content
            verify(content,item)
            write_once(root,path,content);j+=1
        print(k,spec['commit'],j,'source files verified')
    print('ready',root)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('--metadata',type=Path,default=Path(__file__).resolve().parents[1]/'protocols'/'upstream')
    p.add_argument('--mirror',type=Path,help='read the verified files from an existing source tree instead')
    p.add_argument('--all-controls',action='store_true')
    a=p.parse_args()
    try:setup(a.root,a.metadata,['lognexus','denum','loglite']if a.all_controls else ['lognexus'],a.mirror)
    except ValueError as e:sys.exit(f'setup refused: {e}')
