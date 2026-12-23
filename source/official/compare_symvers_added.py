from pathlib import Path
def rd(p):
 d={}
 for l in Path(p).read_text(errors='replace').splitlines():
  f=l.split('\t')
  if len(f)>=3 and f[0].startswith('0x'): d[f[1]]=(f[0].lower(),f[2])
 return d
a=rd(r'/mnt/e/test/k90u_revalidation/Module.symvers.clean_base')
b=rd(r'/mnt/e/test/k90u_revalidation/Module.symvers.official_memcomp')
print('baseline rows',len(a),'memcomp rows',len(b))
print('added:')
for k in sorted(set(b)-set(a)): print(k,b[k])
print('removed:')
for k in sorted(set(a)-set(b)): print(k,a[k])
print('changed:',[(k,a[k],b[k]) for k in sorted(set(a)&set(b)) if a[k]!=b[k]])

