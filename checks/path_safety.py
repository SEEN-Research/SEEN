"""Test that setup_work.py and reproduce.sh refuse unsafe paths before the first write.

Usage: path_safety.py PACKAGE_ROOT
Works on a small copy in a temporary directory with an artificial source manifest. Standard library only.
"""
import hashlib, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

package = Path(sys.argv[1]).resolve()
done = 0


def snapshot(top):
    return {str(p.relative_to(top)): os.readlink(p) if p.is_symlink() else p.read_bytes() if p.is_file() else None for p in top.rglob('*')}


with tempfile.TemporaryDirectory() as t:
    t = Path(t).resolve()
    copy = t / 'area/release'
    for name in ('code/setup_work.py', 'reproduce.sh', 'paper/scripts/output_dir.py'):
        (copy / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(package / name, copy / name)
    source = b'// harmless\n'
    meta, mirror = t / 'elsewhere/upstream', t / 'mirror'
    (mirror / 'lognexus/src').mkdir(parents=True)
    (mirror / 'lognexus/src/a.cpp').write_bytes(source)
    manifest = {'lognexus': {'repo': 'https://github.com/example/example.git', 'commit': '0' * 40,
                             'files': [{'name': 'src/a.cpp', 'size': len(source), 'sha256': hashlib.sha256(source).hexdigest()}]}}
    for d in (meta, copy / 'protocols/upstream'):
        d.mkdir(parents=True)
        (d / 'upstream_sources.json').write_text(json.dumps(manifest))

    def setup(root, metadata=None):
        command = [sys.executable, copy / 'code/setup_work.py', root, '--mirror', mirror] + (['--metadata', metadata] if metadata else [])
        return subprocess.run(command, capture_output=True, text=True)

    def reproduce(*arguments):
        return subprocess.run(['bash', copy / 'reproduce.sh', *arguments], capture_output=True, text=True, env=dict(os.environ, PYTHON=sys.executable))

    def output_dir(out):
        return subprocess.run([sys.executable, copy / 'paper/scripts/output_dir.py', copy, out], capture_output=True, text=True)

    def refused(name, call, *args):
        global done
        before = snapshot(t)
        run = call(*args)
        assert run.returncode != 0, 'accepted: ' + name
        assert 'setup refused' in run.stderr or 'No file was written' in run.stderr, name + ' failed for another reason: ' + run.stderr
        assert snapshot(t) == before, 'wrote before refusing: ' + name
        done += 1

    alias = t / 'alias'
    alias.symlink_to(copy)
    occupied = t / 'occupied'
    occupied.mkdir()
    (occupied / 'numbers.json').write_text('keep')
    (t / 'file').write_text('keep')
    (t / 'broken').symlink_to(t / 'nowhere')
    places = {'package root': copy, 'new directory in the package': copy / 'within', 'package directory': copy / 'code', 'link into the package': alias / 'within',
              'parent of the package': copy.parent, 'occupied directory': occupied, 'file': t / 'file', 'file as parent': t / 'file/x', 'file system root': Path('/')}
    for name, path in places.items():
        refused('setup, ' + name, setup, path)
        refused('setup with other metadata, ' + name, setup, path, meta)
        refused('reproduce, ' + name, reproduce, path)
    refused('reproduce, broken link', reproduce, t / 'broken')
    refused('reproduce, empty name', reproduce, '')
    refused('reproduce, option in place of the directory', reproduce, '--pdf')
    refused('reproduce, unknown option', reproduce, t / 'fresh', '--other')
    refused('reproduce, missing font directory', reproduce, t / 'fresh', '--pdf', '--font-dir', t / 'nowhere')
    (t / 'empty').mkdir()
    before = snapshot(t)
    for name in ('fresh', 'fresh/deeper', 'empty'):
        run = output_dir(t / name)
        assert run.returncode == 0 and run.stdout == f'{t / name}\n', 'clean output directory ' + name
        done += 1
    assert snapshot(t) == before, 'the output check wrote a file'

    work, outside = t / 'work', t / 'outside'
    outside.mkdir()
    assert setup(work).returncode == 0 and (work / 'external/lognexus/src/a.cpp').read_bytes() == source, 'clean setup'
    first = snapshot(work)
    assert setup(work, meta).returncode == 0 and snapshot(work) == first, 'repeated setup changes nothing'
    done += 2
    for name in ('source', 'env', 'env/bin', 'external', 'external/lognexus', 'external/lognexus/src', 'catalog', 'STUDY_WORKSPACE'):
        hold = t / 'hold'
        (work / name).rename(hold)
        (work / name).symlink_to(hold if name == 'STUDY_WORKSPACE' else outside)
        refused('setup, redirected ' + name, setup, work)
        (work / name).unlink()
        hold.rename(work / name)
    (work / 'external/lognexus/src/a.cpp').write_bytes(b'changed')
    refused('setup, changed source file', setup, work)
print(f'PASS {done} path cases, nothing written before a refusal')
