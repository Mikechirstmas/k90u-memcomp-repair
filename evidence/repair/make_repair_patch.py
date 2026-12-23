#!/usr/bin/env python3
"""Emit a plain unified diff of the tested private-allocator repair vs the failed candidate tree."""
import difflib, hashlib, pathlib, re
prod=pathlib.Path('/root/k90u_prod_memcomp'); rep=pathlib.Path('/root/k90u_repair_work')
paths=['mm/Kconfig','mm/Makefile','mm/memcomp.c','mm/memcomp_zsmalloc.c','mm/zsmalloc.c','include/linux/memcomp_zsmalloc.h']
out=[]; meta=[]
for rel in paths:
    a=(prod/rel).read_text().splitlines(keepends=True) if (prod/rel).exists() else []
    b=(rep/rel).read_text().splitlines(keepends=True)
    label_a='a/'+rel if a else '/dev/null'; label_b='b/'+rel
    out.extend(difflib.unified_diff(a,b,fromfile=label_a,tofile=label_b,n=3))
    meta.append((rel,len(a),len(b),hashlib.sha256((rep/rel).read_bytes()).hexdigest(), 'new' if not a else 'modified'))
p=pathlib.Path('/mnt/e/test/k90u_revalidation/repair/memcomp_private_allocator.patch')
p.write_text(''.join(out),encoding='utf-8')
print('patch',p.stat().st_size,hashlib.sha256(p.read_bytes()).hexdigest())
for m in meta: print(*m)
