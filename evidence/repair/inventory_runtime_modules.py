#!/usr/bin/env python3
"""Map read-only phone /proc/modules names to OEM DLKM files; no device I/O."""
import collections, hashlib, json, pathlib, sys
E = pathlib.Path('/mnt/e/test/k90u_revalidation')
phone = E/'phone_readonly_20261223/proc_modules.txt'
runtime = {}
for line in phone.read_text(errors='replace').splitlines():
    f=line.split()
    if f: runtime[f[0].lstrip('\ufeff')] = f[1:]
roots = [pathlib.Path('/root/k90u_stock_dlkm/tree_vendor'), pathlib.Path('/root/k90u_stock_dlkm/tree_system'), E/'ramdisk_tree/lib/modules']
files = collections.defaultdict(list)
for root in roots:
    for p in sorted(root.rglob('*.ko')):
        if p.is_file():
            files[p.stem.replace('-', '_')].append(p)
rows=[]; ambiguous=[]
for name in sorted(runtime):
    cand=files.get(name, [])
    # Different packaging copies of one module are common (flatten + versioned).
    byhash={}
    for p in cand:
        h=hashlib.sha256(p.read_bytes()).hexdigest()
        byhash.setdefault(h, []).append(p)
    rec={'name':name, 'runtime':runtime[name], 'copies':len(cand), 'distinct_hashes':len(byhash)}
    if len(byhash)>1:
        rec['variants']=[{'sha256':h,'size':ps[0].stat().st_size,'path':str(ps[0])} for h,ps in byhash.items()]
        ambiguous.append(name)
    elif len(byhash)==1:
        h=next(iter(byhash)); ps=byhash[h]
        # Prefer tree_vendor/modules or tree_system flatten/lib/modules.
        ps=sorted(ps,key=lambda p:(0 if p.is_relative_to(roots[0]) else 1,len(str(p)),str(p)))
        rec.update(path=str(ps[0]), sha256=h, size=ps[0].stat().st_size)
    rows.append(rec)
report={'runtime_count':len(runtime),'oem_files_stems':len(files),'mapped':sum('path' in r for r in rows),'ambiguous':ambiguous,'materialized_missing':[r['name'] for r in rows if 'path' not in r and r['name'] not in ambiguous],'rows':rows}
out=E/'repair/runtime_module_inventory.json'; out.write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
print('mapped_non_vendorboot_sample',[(r['name'],r['size'],r['sha256'][:12]) for r in rows if 'path' in r][:15])
