#!/usr/bin/env python3
"""Export CRLF-normalized old/new text from the validated prior port into a staging tree.

Read-only on the old tree. Excludes unrelated files with line-ending-only material
changes. The resulting trees are for reviewing semantic diffs and applying them to
the clean official baseline, never for wholesale replacement of that baseline.
"""
from pathlib import Path
import subprocess

repo = Path('/root/k90u_patch_repo_exact')
root = Path('/root/k90u_memcomp_overlay')

# Whole source additions that implement memcomp or its tests.
add_top = [
    'include/crypto/internal/zstd-internal.h', 'include/linux/memcomp.h',
    'mm/memcomp.c', 'mm/memcomp_rmap.h', 'tools/testing/selftests/mm/memcomp.c',
]
mods = [
    'Documentation/admin-guide/kernel-parameters.txt',
    'crypto/zstd.c', 'fs/proc/task_mmu.c',
    'include/linux/memcontrol.h', 'include/linux/swap.h',
    'include/linux/swapops.h', 'include/linux/zsmalloc.h',
    'lib/kunit/test.c', 'mm/Kconfig', 'mm/Makefile',
    'mm/filemap.c', 'mm/hmm.c', 'mm/huge_memory.c', 'mm/internal.h',
    'mm/madvise.c', 'mm/memcontrol.c', 'mm/memory.c', 'mm/migrate.c',
    'mm/mincore.c', 'mm/page_io.c', 'mm/rmap.c', 'mm/shmem.c',
    'mm/swap.h', 'mm/swapfile.c', 'mm/userfaultfd.c', 'mm/vmscan.c',
    'mm/workingset.c', 'mm/zsmalloc.c',
]
names = subprocess.check_output(['git', '-c', 'safe.directory='+str(repo), '-C', str(repo), 'diff', '--cached', '--name-only', 'HEAD'], text=True).splitlines()
adds = [p for p in names if p.startswith('mm/memcomp/')] + add_top
assert all(p in names for p in adds+mods)

for which in ('old', 'new'):
    dest = root / which
    dest.mkdir(parents=True, exist_ok=True)
    for path in adds:
        data = (repo/path).read_bytes().replace(b'\r\n', b'\n')
        p = dest/path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    for path in mods:
        old = subprocess.check_output(['git', '-c', 'safe.directory='+str(repo), '-C', str(repo), 'show', 'HEAD:'+path])
        new = (repo/path).read_bytes()
        p = dest/path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes((old if which == 'old' else new).replace(b'\r\n', b'\n'))

out = root/'prior_semantic.diff'
with out.open('wb') as f:
    for path in adds+mods:
        old = root/'old'/path
        new = root/'new'/path
        oldarg = '/dev/null' if path in adds else str(old)
        label_old = '/dev/null' if path in adds else 'a/'+path
        r = subprocess.run(['diff', '-u', '--label', label_old, '--label', 'b/'+path, oldarg, str(new)], stdout=subprocess.PIPE)
        if r.returncode not in (0,1):
            raise RuntimeError((path,r.returncode))
        if r.stdout:
            f.write(r.stdout)
print('added',len(adds),'modified',len(mods),'diff_bytes',out.stat().st_size)
