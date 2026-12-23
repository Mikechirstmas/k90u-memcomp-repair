#!/usr/bin/env python3
"""Classify prior tree changes after CRLF normalization; never modifies the tree."""
from pathlib import Path
import subprocess, difflib

repo = Path('/root/k90u_patch_repo_exact')
root = Path('/mnt/e/test/k90u_revalidation')
out = root / 'prior_semantic_paths.txt'
ns = subprocess.check_output(['git', '-c', 'safe.directory='+str(repo), '-C', str(repo), 'diff', '--cached', '--name-status', 'HEAD'], text=True)
rows = []
for line in ns.splitlines():
    status, path = line.split('\t', 1)
    if status == 'A':
        rows.append((status, path, 'added'))
        continue
    if status != 'M':
        rows.append((status, path, status))
        continue
    old = subprocess.check_output(['git', '-c', 'safe.directory='+str(repo), '-C', str(repo), 'show', 'HEAD:'+path])
    new = (repo/path).read_bytes()
    oldn = old.replace(b'\r\n', b'\n')
    newn = new.replace(b'\r\n', b'\n')
    if oldn == newn:
        kind = 'line-ending-only'
    else:
        # Count actual opcodes ignoring blank-line and trailing-whitespace-only edits.
        a = [x.rstrip() for x in oldn.decode('utf-8', 'replace').splitlines()]
        b = [x.rstrip() for x in newn.decode('utf-8', 'replace').splitlines()]
        sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
        changes = [(tag,i1,i2,j1,j2) for tag,i1,i2,j1,j2 in sm.get_opcodes() if tag != 'equal' and not (tag == 'replace' and [x.strip() for x in a[i1:i2]] == [x.strip() for x in b[j1:j2]])]
        if not changes:
            kind = 'whitespace-only'
        else:
            kind = f'semantic chunks={len(changes)}'
    rows.append((status, path, kind))
out.write_text('\n'.join(f'{s}\t{k}\t{p}' for s,p,k in rows)+'\n')
for s,p,k in rows:
    if k.startswith('semantic') or k == 'added':
        print(f'{s}\t{k}\t{p}')
