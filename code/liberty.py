"""Prepare the distributor's Liberty event archive without exposing any text.
Prefer an existing local copy in the study workspace. Pin the exact study bytes.
"""
from pathlib import Path
import gzip,json,hashlib,requests
folder=Path('inputs/comparison-sources')
path=folder/'liberty2.gz'
src=Path(__file__).resolve().parents[1]/'protocols'/'Liberty.json'
q=json.loads(src.read_text())
if not path.exists():
    temp=path.with_suffix('.partial')
    with requests.get(q['source'],timeout=(12,90),headers={'Accept-Encoding':'identity'},allow_redirects=False,stream=True)as r:
        assert r.status_code==200 and int(r.headers['Content-Length'])==q['length']
        with temp.open('xb')as out:
            for x in r.iter_content(1<<20):
                assert out.tell()+len(x)<=q['length']
                out.write(x)
    with temp.open('rb')as f:assert hashlib.file_digest(f,'sha256').hexdigest()==q['sha256']
    temp.rename(path)
assert path.stat().st_size==q['length']
with path.open('rb')as f:assert hashlib.file_digest(f,'sha256').hexdigest()==q['sha256']
with Path('catalog/Liberty.json').open('x')as out:json.dump(q,out)
print('Public Liberty archive aligned. The window maker reads the full gzip stream.')
