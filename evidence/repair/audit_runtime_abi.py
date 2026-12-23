#!/usr/bin/env python3
"""Audit every materialized OEM module reported loaded on the stock phone.
Read-only ELF inspection of OEM files plus new vmlinux exports. Rebuilt GKI
module providers are deliberately ignored: this checks whether untouched OEM
modules can supply each other's imports, with the new built-in kernel exports.
"""
import collections, json, pathlib, re, struct, subprocess, sys
E=pathlib.Path('/mnt/e/test/k90u_revalidation')
inv=json.loads((E/'repair/runtime_module_inventory.json').read_text())
SYMVERS=pathlib.Path(sys.argv[1]); OUT=pathlib.Path(sys.argv[2])
sec_re=re.compile(r'^\s*\[\s*(\d+)\]\s+(\S+)\s+(\S+)\s+([0-9a-fA-F]+)\s+([0-9a-fA-F]+)\s+([0-9a-fA-F]+)')
sym_re=re.compile(r'^\s*(?:\d+:\s+)?([0-9a-fA-F]+)\s+\d+\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)')
def read_exports(path):
    out=subprocess.check_output(['readelf','-SW',str(path)],text=True)
    sects={}
    for line in out.splitlines():
        m=sec_re.match(line)
        if m:
            no,name,typ,addr,off,size=m.groups(); sects[int(no)]=(name,int(addr,16),int(off,16),int(size,16))
    syms=subprocess.check_output(['readelf','-sW',str(path)],text=True)
    data=path.read_bytes(); ks=[]; crcs={}
    for line in syms.splitlines():
        m=sym_re.match(line)
        if not m: continue
        val,typ,bind,vis,ndx,name=m.groups()
        if name.startswith('__ksymtab_'):
            sym=name[len('__ksymtab_'):]
            if sym not in ('gpl','stringify','gpl_future','future','strings'): ks.append(sym)
        elif name.startswith('__crc_') and ndx.isdigit():
            sec=sects.get(int(ndx))
            if not sec or 'kcrctab' not in sec[0]: continue
            sname,addr,off,size=sec; a=int(val,16); pos=off+(a-addr)
            if off<=pos<=off+size-4: crcs[name[len('__crc_'):]]=f'0x{struct.unpack_from("<I",data,pos)[0]:08x}'
    return {s:crcs.get(s) for s in sorted(set(ks))}
entries=[]
for r in inv['rows']:
    if 'path' in r: entries.append({'module':r['name'],'variant':'materialized','path':r['path']})
    else:
        for i,v in enumerate(r.get('variants',[])): entries.append({'module':r['name'],'variant':f'variant{i}','path':v['path']})
# vmlinux built-in exports only.
kern={}
for line in SYMVERS.read_text(errors='replace').splitlines():
    f=line.split('\t')
    if len(f)>=3 and re.fullmatch(r'0x[0-9a-fA-F]{8}',f[0]) and f[2]=='vmlinux': kern[f[1]]=f[0].lower()
providers=collections.defaultdict(list); rows=[]
for en in entries:
    p=pathlib.Path(en['path']); exp=read_exports(p)
    for s,c in exp.items(): providers[s].append((en['module'],en['variant'],c))
for en in entries:
    dump=subprocess.check_output(['modprobe','--dump-modversions',en['path']],text=True,stderr=subprocess.DEVNULL)
    req={}
    for line in dump.splitlines():
        m=re.fullmatch(r'(0x[0-9a-fA-F]+)\s+(\S+)',line.strip())
        if m: req[m.group(2)]=m.group(1).lower()
    km=mm=om=um=oc=0; missing=[]; mismatch=[]; oem_conflicts=[]
    for s,c in sorted(req.items()):
        if s in kern:
            if kern[s]==c: km+=1
            else: mm+=1; mismatch.append({'symbol':s,'required_crc':c,'kernel_crc':kern[s]})
        else:
            ps=[x for x in providers.get(s,[]) if not (x[0]==en['module'] and x[1]==en['variant'])]
            if any(x[2]==c for x in ps): om+=1
            elif ps: oc+=1; oem_conflicts.append({'symbol':s,'required_crc':c,'oem_exports':ps})
            else: um+=1; missing.append({'symbol':s,'required_crc':c})
    rows.append({'module':en['module'],'variant':en['variant'],'exports':len(read_exports(pathlib.Path(en['path']))),'required':len(req),'kernel_crc_match':km,'kernel_crc_mismatch':mm,'oem_provider_crc_match':om,'oem_provider_crc_mismatch':oc,'unresolved':um,'missing':missing,'kernel_mismatches':mismatch,'oem_conflicts':oem_conflicts})
# Duplicate export CRC ambiguities among OEM modules.
dupcrc={s:{'crcs':sorted({x[2] for x in ps if x[2] is not None}),'providers':[x[0]+'/'+x[1] for x in ps]} for s,ps in providers.items() if len({x[2] for x in ps})>1}
summ={'symvers':str(SYMVERS),'runtime_inventory_count':inv['runtime_count'],'materialized_oem_entries_audited':len(entries),'unmaterialized_custom_names':inv['materialized_missing'],'kernel_builtin_exports':len(kern),'oem_export_unique_symbols':len(providers),'total_required_imports':sum(r['required'] for r in rows),'kernel_crc_match':sum(r['kernel_crc_match'] for r in rows),'kernel_crc_mismatch':sum(r['kernel_crc_mismatch'] for r in rows),'oem_provider_crc_match':sum(r['oem_provider_crc_match'] for r in rows),'oem_provider_crc_mismatch':sum(r['oem_provider_crc_mismatch'] for r in rows),'unresolved':sum(r['unresolved'] for r in rows),'fully_satisfied_entries':sum(not(r['unresolved'] or r['kernel_crc_mismatch'] or r['oem_provider_crc_mismatch']) for r in rows),'entries_with_gap_or_conflict':sum(bool(r['unresolved'] or r['kernel_crc_mismatch'] or r['oem_provider_crc_mismatch']) for r in rows),'same_symbol_oem_crc_disagreements':dupcrc}
OUT.write_text(json.dumps({**summ,'rows':rows},indent=2),encoding='utf-8')
print(json.dumps(summ,indent=2))
print('problem_rows',[(r['module'],r['variant'],r['unresolved'],r['kernel_crc_mismatch'],r['oem_provider_crc_mismatch'],r['missing'][:5],r['kernel_mismatches'][:5]) for r in rows if r['unresolved'] or r['kernel_crc_mismatch'] or r['oem_provider_crc_mismatch']][:30])
