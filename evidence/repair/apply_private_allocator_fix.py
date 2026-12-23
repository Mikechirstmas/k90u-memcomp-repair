#!/usr/bin/env python3
"""Apply the K90U vendor-module coexistence repair to the disposable repair tree.

The failed candidate built zsmalloc into vmlinux under the same exported names as
Xiaomi's vendor zsmalloc.ko.  Keep the original zsmalloc code for CONFIG_ZSMALLOC=m,
but give memcomp a private, non-exported copy under memcomp_zs_* names.
"""
from pathlib import Path
import re
import shutil
import sys

root = Path(sys.argv[1] if len(sys.argv) > 1 else "/root/k90u_repair_work")
assert root.is_dir(), root
pristine = Path("/root/k90u_prod_memcomp")
assert root.resolve() != pristine.resolve(), "refusing to modify the preserved failed candidate"

# Make this generator idempotent. Always start the four existing files from the
# preserved failed candidate, so a rerun cannot accumulate edits or aliases.
for rel in ("mm/zsmalloc.c", "mm/memcomp.c", "mm/Kconfig", "mm/Makefile"):
    source = pristine / rel
    assert source.is_file(), source
    shutil.copyfile(source, root / rel)
for rel in ("mm/memcomp_zsmalloc.c", "include/linux/memcomp_zsmalloc.h"):
    (root / rel).unlink(missing_ok=True)

api = [
    "zs_lookup_class_index", "zs_get_total_pages", "zs_map_object",
    "zs_unmap_object", "zs_huge_class_size", "zs_malloc", "zs_free",
    "zs_compact", "zs_pool_stats", "zs_create_pool", "zs_destroy_pool",
    "zs_obj_write",
]
# memcomp.c already has static helpers named memcomp_zs_malloc/free. Use a
# distinct prefix so the allocator entry points cannot collide with them.
rename = {name: "memcomp_priv_" + name for name in api}

# 1. Private allocator translation unit: identical allocator logic, private
# global symbols, and no new exported KMI surface.
src = (root / "mm/zsmalloc.c").read_text()
for old, new in rename.items():
    if old == "zs_pool_stats":
        # zsmalloc has both a function and an unrelated struct tag with this
        # spelling. Rename only the function; leave `struct zs_pool_stats` as
        # declared by the public header and used inside the allocator.
        src = re.sub(r"(?<!struct )\bzs_pool_stats\b", new, src)
    else:
        src = re.sub(rf"\b{re.escape(old)}\b", new, src)
# These exports were needed only when this object was the built-in ZSMALLOC.
# memcomp links to its private copy directly; it must not register duplicate KMI.
src, removed = re.subn(r"^EXPORT_SYMBOL_GPL\(memcomp_priv_zs_[a-z_]+\);\n", "", src, flags=re.M)
assert removed == 11, f"expected 11 allocator exports, removed {removed}"
assert src.startswith("/*\n * zsmalloc memory allocator\n")
assert "struct zs_pool_stats" in src
assert "struct memcomp_zs_pool_stats" not in src
private_include = "#include <linux/zsmalloc.h>\n"
assert src.count(private_include) == 1
src = src.replace(
    private_include,
    private_include + "#include <linux/memcomp_zsmalloc.h>\n",
    1,
)

# The copied allocator is a library linked into memcomp, not a second
# zsmalloc driver. Its init function originally claimed the fixed
# CPUHP_MM_ZS_PREPARE slot. Keeping that claim would make Xiaomi's external
# zsmalloc.ko's init fail with -EBUSY. Reserve a private dynamic hotplug state
# instead and do not register a second zpool driver.
init_pattern = re.compile(
    r"static int __init zs_init\(void\)\n\{.*?\n\}\n\n"
    r"static void __exit zs_exit\(void\)\n\{.*?\n\}",
    re.S,
)
assert len(init_pattern.findall(src)) == 1
private_hotplug_init = """static int memcomp_priv_zs_cpuhp_state = CPUHP_INVALID;

static int __init memcomp_priv_zs_init(void)
{
\tint ret;

\t/* Do not claim CPUHP_MM_ZS_PREPARE: the vendor zsmalloc.ko owns it. */
\tret = cpuhp_setup_state(CPUHP_BP_PREPARE_DYN,
\t\t\t\t"mm/memcomp_priv_zs:prepare",
\t\t\t\tzs_cpu_prepare, zs_cpu_dead);
\tif (ret < 0)
\t\treturn ret;
\tmemcomp_priv_zs_cpuhp_state = ret;
\tzs_stat_init();
\treturn 0;
}

static void __exit memcomp_priv_zs_exit(void)
{
\tif (memcomp_priv_zs_cpuhp_state != CPUHP_INVALID) {
\t\tcpuhp_remove_state(memcomp_priv_zs_cpuhp_state);
\t\tmemcomp_priv_zs_cpuhp_state = CPUHP_INVALID;
\t}
\tzs_stat_exit();
}"""
src = init_pattern.sub(lambda _match: private_hotplug_init, src, count=1)
assert src.count("module_init(zs_init);") == 1
assert src.count("module_exit(zs_exit);") == 1
src = src.replace("module_init(zs_init);", "module_init(memcomp_priv_zs_init);", 1)
src = src.replace("module_exit(zs_exit);", "module_exit(memcomp_priv_zs_exit);", 1)
assert "cpuhp_setup_state(CPUHP_MM_ZS_PREPARE" not in src
assert "zpool_register_driver(&zs_zpool_driver)" not in src
src = """/*
 * Private zsmalloc implementation for built-in memcomp.
 * Derived from this tree's mm/zsmalloc.c. Public entry points are renamed
 * memcomp_zs_* and are not exported, so the original zsmalloc.ko can supply
 * zram without duplicate-export rejection or ABI interposition.
 */
""" + src
(root / "mm/memcomp_zsmalloc.c").write_text(src)

# 2. Private declarations plus translation macros visible only to memcomp.c.
prototypes = """/* SPDX-License-Identifier: GPL-2.0 */
#ifndef _LINUX_MEMCOMP_ZSMALLOC_H
#define _LINUX_MEMCOMP_ZSMALLOC_H

#include <linux/zsmalloc.h>

/*
 * Private zsmalloc ABI for built-in memcomp. These symbols are linked inside
 * vmlinux and deliberately not exported: vendor zsmalloc.ko owns the public
 * zs_* namespace in the production configuration.
 */
struct zs_pool *memcomp_priv_zs_create_pool(const char *name);
void memcomp_priv_zs_destroy_pool(struct zs_pool *pool);
void *memcomp_priv_zs_map_object(struct zs_pool *pool, unsigned long handle,
                            enum zs_mapmode mm);
void memcomp_priv_zs_unmap_object(struct zs_pool *pool, unsigned long handle);
unsigned long memcomp_priv_zs_malloc(struct zs_pool *pool, size_t size, gfp_t flags);
void memcomp_priv_zs_free(struct zs_pool *pool, unsigned long handle);
unsigned long memcomp_priv_zs_get_total_pages(struct zs_pool *pool);
unsigned int memcomp_priv_zs_lookup_class_index(struct zs_pool *pool, unsigned int size);
unsigned long memcomp_priv_zs_huge_class_size(struct zs_pool *pool);
unsigned long memcomp_priv_zs_compact(struct zs_pool *pool);
void memcomp_priv_zs_pool_stats(struct zs_pool *pool, struct zs_pool_stats *stats);
void memcomp_priv_zs_obj_write(struct zs_pool *pool, unsigned long handle,
                          const void *handle_mem, size_t mem_len);

/* memcomp.c includes this header after <linux/zsmalloc.h>. Scope the aliases
 * only to that translation unit; zram and other callers keep the public ABI.
 */
"""
prototypes += "\n#ifdef MEMCOMP_ZS_API_ALIASES\n"
for old, new in rename.items():
    # Function-like aliases rewrite calls only. In particular, the unrelated
    # `struct zs_pool_stats` tag must keep its original spelling.
    prototypes += f"#define {old}(...) {new}(__VA_ARGS__)\n"
prototypes += "#endif /* MEMCOMP_ZS_API_ALIASES */\n\n#endif /* _LINUX_MEMCOMP_ZSMALLOC_H */\n"
(root / "include/linux/memcomp_zsmalloc.h").write_text(prototypes)

# 3. Include the private-ABI alias header only in memcomp's translation unit.
mc = root / "mm/memcomp.c"
s = mc.read_text()
needle = "#include <linux/zsmalloc.h>\n"
assert s.count(needle) == 1
assert "memcomp_zsmalloc.h" not in s
s = s.replace(
    needle,
    needle
    + "\n/* Built-in memcomp uses its private allocator, not the vendor module. */\n"
    + "#define MEMCOMP_ZS_API_ALIASES 1\n"
    + "#include <linux/memcomp_zsmalloc.h>\n",
    1,
)
mc.write_text(s)

# 4. Build the private allocator only with memcomp; leave public zsmalloc alone.
mk = root / "mm/Makefile"
s = mk.read_text()
needle = "obj-$(CONFIG_MEMCOMP)\t+= memcomp.o\n"
assert s.count(needle) == 1
s = s.replace(needle, "obj-$(CONFIG_MEMCOMP)\t+= memcomp_zsmalloc.o\n" + needle, 1)
mk.write_text(s)

# 5. MEMCOMP no longer hijacks the zram/zsmalloc module configuration.
kc = root / "mm/Kconfig"
s = kc.read_text()
old_comments = """\t# ZRAM=n: !ZRAM also permits ZRAM=m for this bool, so require it off.
\t#
\t# zsmalloc is selected below because memcomp is built-in code and needs
\t# its allocator available in the same kernel.
\t#
"""
assert s.count(old_comments) == 1
s = s.replace(old_comments, """\t# MEMCOMP is built in and links memcomp_zsmalloc.o, its private
\t# non-exported allocator. It therefore does not select or require
\t# ZSMALLOC=y, and the vendor's external zsmalloc.ko/zram.ko can load.
\t#
""", 1)
old_dep = "\tdepends on MMU && 64BIT && CRYPTO && SWAP && ZRAM=n && !ZSWAP\n\tselect ZSMALLOC\n\tselect XXHASH\n"
assert s.count(old_dep) == 1
s = s.replace(old_dep, "\tdepends on MMU && 64BIT && CRYPTO && SWAP\n\tselect XXHASH\n", 1)
kc.write_text(s)

print("repair applied at", root)
print("renamed APIs:", ", ".join(api))
print("removed exports from private allocator:", removed)
