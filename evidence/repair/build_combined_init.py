#!/usr/bin/env python3
"""Create the disposable combined stress init from the reviewed harness source."""
from pathlib import Path
src = Path("/mnt/e/test/memcomp_k90u/host_harness/init.c").read_text()
needle = '\tprintf("MCINIT begin memcomp runtime harness\\n");\n'
assert src.count(needle) == 1
insert = needle + '''
	/* Disposable coexistence test: load byte-identical Xiaomi zsmalloc.ko and
	 * zram.ko while memcomp and its private allocator are active. */
	if (!load_module("/vendor/zsmalloc.ko") && !load_module("/vendor/zram.ko"))
		printf("MCINIT vendor zsmalloc/zram loaded while memcomp active\\n");
	else
		printf("MCINIT vendor zsmalloc/zram load FAILED\\n");
'''
out = Path("/mnt/e/test/k90u_revalidation/repair/combined_init.c")
out.write_text(src.replace(needle, insert, 1))
print(out)
