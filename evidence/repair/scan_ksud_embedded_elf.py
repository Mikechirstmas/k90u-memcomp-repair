#!/usr/bin/env python3
from pathlib import Path
p=Path('/mnt/e/test/k90u_revalidation/phone_readonly_20261223/ksud.phone.bin')
b=p.read_bytes()
offs=[]; s=0
while True:
    i=b.find(b'\x7fELF',s)
    if i<0: break
    offs.append(i); s=i+1
print('ksud bytes',len(b),'ELF offsets',offs[:60],'count',len(offs))
for needle in [b'kernelsu.ko',b'kernelsu',b'module_layout',b'.modinfo',b'vermagic']:
    pos=[]; s=0
    while True:
        i=b.find(needle,s)
        if i<0: break
        pos.append(i); s=i+1
    print(needle,pos[:30],'count',len(pos))
print('tailhex',b[-96:].hex())
