"""Mechanical worker-bound substitution for the Denum encoder."""
from pathlib import Path
import difflib
def derive(source,new,changes):
    src=Path(source).read_text()
    out=src
    for a,b in changes:
        assert out.count(a)==1,(source,a,out.count(a))
        out=out.replace(a,b)
    for name,s in [(new,out),(new+'.diff',''.join(difflib.unified_diff(src.splitlines(True),out.splitlines(True),source,new)))]:
        with Path(name).open('x')as f:f.write(s)
derive('external/denum/denum_compress.cpp','source/denum_four.cpp',[
    ('            block.clear();', '''            // Cap newly launched block jobs at the four declared workers.
            if (futures.size() >= static_cast<size_t>(num_threads)) {
                futures.front().get();
                futures.erase(futures.begin());
            }
            block.clear();'''),
    ('        future.wait();','        future.get();')])
