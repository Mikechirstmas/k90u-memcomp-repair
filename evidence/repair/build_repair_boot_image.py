#!/usr/bin/env python3
"""Build a QEMU-tested variant-B boot-only test candidate in WSL, not flash it.

Header/Avb layout follows the stock boot_a reference and the already-known
unlocked test-key procedure. This is not a release-signed OEM boot image.
Only a new kernel Image is placed in boot; original vendor_boot/init_boot are
not to be replaced. Output remains in /root until explicitly packaged.
"""
import hashlib, pathlib, shutil, struct, subprocess
E=pathlib.Path('/mnt/e/test/k90u_revalidation')
stock=E/'stock_boot_a_ref.img'
image=E/'repair/Image.repair2.img'
avbtool=E/'avbtool.py'
root=pathlib.Path('/root/k90u_repair_boot_build')
root.mkdir(exist_ok=True)
key=pathlib.Path('/root/k90u_flashable_build/unlocked_test_rsa4096.pem')
pub=pathlib.Path('/root/k90u_flashable_build/unlocked_test_rsa4096.pub.pem')
s=stock.read_bytes(); img=image.read_bytes()
assert s[:8]==b'ANDROID!' and len(s)==100663296
assert struct.unpack_from('<I',s,40)[0]==4
assert struct.unpack_from('<I',s,12)[0]==0  # stock boot has no ramdisk
assert len(img)>16_000_000 and img[56:60]==b'ARMd'  # arm64 Image header magic at offset 0x38
h=bytearray(s[:4096]); struct.pack_into('<I',h,8,len(img))
raw_unaligned=bytes(h)+img
pad=(-len(raw_unaligned))%4096
raw=bytearray(raw_unaligned+b'\0'*pad)
raw_path=root/'boot_memcomp_repair2_raw.img'; raw_path.write_bytes(raw)
out=root/'boot.img'; shutil.copyfile(raw_path,out)
salt=hashlib.sha256(img+b'k90u-repair2-avb-test-salt').hexdigest()
cmd=['python3',str(avbtool),'add_hash_footer','--image',str(out),'--key',str(key),
     '--algorithm','SHA256_RSA4096','--partition_name','boot','--partition_size','100663296',
     '--hash_algorithm','sha256','--salt',salt,'--rollback_index','1796083200',
     '--prop','com.android.build.boot.os_version:15',
     '--prop','com.android.build.boot.fingerprint:Redmi/warsaw/warsaw:15/AQ3A.250226.002/OS4.0.100.1.XHPCNXM:user/release-keys',
     '--prop','com.android.build.boot.security_patch:2026-12-01']
print('AVB_ADD',subprocess.check_output(cmd,text=True).strip())
print('verify_rc',subprocess.run(['python3',str(avbtool),'verify_image','--image',str(out),'--key',str(pub)]).returncode)
b=out.read_bytes(); assert len(b)==100663296 and b[:8]==b'ANDROID!'
assert struct.unpack_from('<I',b,8)[0]==len(img)
assert b[4096:4096+len(img)]==img
assert b.rfind(b'AVBf')==len(b)-64
assert b==out.read_bytes() and out.name=='boot.img'  # AVB wrote same-name output in place
for p in [image,stock,key,out,raw_path]: print(hashlib.sha256(p.read_bytes()).hexdigest(),p.name,p.stat().st_size)
print('footer_offset',len(raw),'raw_pad_bytes',pad,'salt',salt)
