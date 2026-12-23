#!/usr/bin/env python3
"""Pure renderer and safe applier for MEMCOMP's private zsmalloc copy.

The historical apply_private_allocator_fix.py is retained as the record of the
first repair. This is the maintenance entry point: it never edits the failed
candidate input, validates every transformation in memory, and defaults to a
read-only drift check. --apply writes only a disposable destination tree.
"""
from pathlib import Path
import argparse
import difflib
import os
import re
import sys
import tempfile

PUBLIC_API = [
    "zs_lookup_class_index", "zs_get_total_pages", "zs_map_object",
    "zs_unmap_object", "zs_huge_class_size", "zs_malloc", "zs_free",
    "zs_compact", "zs_pool_stats", "zs_create_pool", "zs_destroy_pool",
    "zs_obj_write",
]
RENAME = {name: "memcomp_priv_" + name for name in PUBLIC_API}


def render_private_allocator(public_source: str) -> str:
    src = public_source
    for old, new in RENAME.items():
        if old == "zs_pool_stats":
            src = re.sub(r"(?<!struct )\bzs_pool_stats\b", new, src)
        else:
            src = re.sub(rf"\b{re.escape(old)}\b", new, src)
    src, removed = re.subn(
        r"^EXPORT_SYMBOL_GPL\(memcomp_priv_zs_[a-z_]+\);\n", "", src, flags=re.M)
    if removed != 11:
        raise ValueError(f"expected 11 allocator exports in canonical input, removed {removed}")
    if not src.startswith("/*\n * zsmalloc memory allocator\n"):
        raise ValueError("canonical zsmalloc.c header changed; review generator")
    if "struct zs_pool_stats" not in src or "struct memcomp_zs_pool_stats" in src:
        raise ValueError("struct tag handling changed")
    include = "#include <linux/zsmalloc.h>\n"
    if src.count(include) != 1:
        raise ValueError("canonical zsmalloc include layout changed")
    src = src.replace(include, include + "#include <linux/memcomp_zsmalloc.h>\n", 1)

    init_pattern = re.compile(
        r"static int __init zs_init\(void\)\n\{.*?\n\}\n\n"
        r"static void __exit zs_exit\(void\)\n\{.*?\n\}", re.S)
    matches = init_pattern.findall(src)
    if len(matches) != 1:
        raise ValueError(f"expected one zs_init/zs_exit pair, got {len(matches)}")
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
    src = init_pattern.sub(lambda _m: private_hotplug_init, src, count=1)
    if src.count("module_init(zs_init);") != 1 or src.count("module_exit(zs_exit);") != 1:
        raise ValueError("canonical module init/exit registration changed")
    src = src.replace("module_init(zs_init);", "module_init(memcomp_priv_zs_init);", 1)
    src = src.replace("module_exit(zs_exit);", "module_exit(memcomp_priv_zs_exit);", 1)
    if "cpuhp_setup_state(CPUHP_MM_ZS_PREPARE" in src:
        raise ValueError("fixed CPU hotplug slot survived generation")
    if "zpool_register_driver(&zs_zpool_driver)" in src:
        raise ValueError("zpool driver registration survived generation")
    return """/*
 * Private zsmalloc implementation for built-in memcomp.
 * Derived from this tree's mm/zsmalloc.c. Public entry points are renamed
 * memcomp_zs_* and are not exported, so the original zsmalloc.ko can supply
 * zram without duplicate-export rejection or ABI interposition.
 */
""" + src


def render_header() -> str:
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
    for old, new in RENAME.items():
        prototypes += f"#define {old}(...) {new}(__VA_ARGS__)\n"
    prototypes += "#endif /* MEMCOMP_ZS_API_ALIASES */\n\n#endif /* _LINUX_MEMCOMP_ZSMALLOC_H */\n"
    return prototypes


def render_memcomp(text: str) -> str:
    needle = "#include <linux/zsmalloc.h>\n"
    if text.count(needle) != 1 or "memcomp_zsmalloc.h" in text:
        raise ValueError("canonical memcomp.c include layout changed")
    return text.replace(needle, needle
        + "\n/* Built-in memcomp uses its private allocator, not the vendor module. */\n"
        + "#define MEMCOMP_ZS_API_ALIASES 1\n"
        + "#include <linux/memcomp_zsmalloc.h>\n", 1)


def render_makefile(text: str) -> str:
    needle = "obj-$(CONFIG_MEMCOMP)\t+= memcomp.o\n"
    if text.count(needle) != 1:
        raise ValueError("canonical mm/Makefile insertion point changed")
    return text.replace(needle, "obj-$(CONFIG_MEMCOMP)\t+= memcomp_zsmalloc.o\n" + needle, 1)


def render_kconfig(text: str) -> str:
    old_comments = """\t# ZRAM=n: !ZRAM also permits ZRAM=m for this bool, so require it off.
\t#
\t# zsmalloc is selected below because memcomp is built-in code and needs
\t# its allocator available in the same kernel.
\t#
"""
    if text.count(old_comments) != 1:
        raise ValueError("canonical MEMCOMP Kconfig comment changed")
    text = text.replace(old_comments, """\t# MEMCOMP is built in and links memcomp_zsmalloc.o, its private
\t# non-exported allocator. It therefore does not select or require
\t# ZSMALLOC=y, and the vendor's external zsmalloc.ko/zram.ko can load.
\t#
""", 1)
    old_dep = "\tdepends on MMU && 64BIT && CRYPTO && SWAP && ZRAM=n && !ZSWAP\n\tselect ZSMALLOC\n\tselect XXHASH\n"
    if text.count(old_dep) != 1:
        raise ValueError("canonical MEMCOMP dependencies changed")
    return text.replace(old_dep, "\tdepends on MMU && 64BIT && CRYPTO && SWAP\n\tselect XXHASH\n", 1)


def render_all(source: Path) -> dict[str, str]:
    public = source / "mm/zsmalloc.c"
    return {
        "mm/zsmalloc.c": public.read_text(),
        "mm/memcomp_zsmalloc.c": render_private_allocator(public.read_text()),
        "include/linux/memcomp_zsmalloc.h": render_header(),
        "mm/memcomp.c": render_memcomp((source / "mm/memcomp.c").read_text()),
        "mm/Makefile": render_makefile((source / "mm/Makefile").read_text()),
        "mm/Kconfig": render_kconfig((source / "mm/Kconfig").read_text()),
    }


def atomic_write(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", newline="") as f:
            f.write(text)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="/root/k90u_prod_memcomp", help="preserved failed-candidate input tree")
    ap.add_argument("--dest", default="/root/k90u_repair_work", help="disposable repaired output tree")
    ap.add_argument("--mode", choices=["check", "apply"], default="check")
    a = ap.parse_args()
    source, dest = Path(a.source), Path(a.dest)
    if source.resolve() == dest.resolve():
        raise SystemExit("refusing in-place generation into the preserved input tree")
    try:
        wanted = render_all(source)
    except (ValueError, FileNotFoundError) as e:
        print(f"ALLOCATOR_CODEGEN FAIL render: {e}")
        return 1
    mismatches = []
    for rel, expected in wanted.items():
        target = dest / rel
        actual = target.read_text() if target.is_file() else ""
        if actual != expected:
            mismatches.append(rel)
            if a.mode == "check":
                diff = difflib.unified_diff(actual.splitlines(), expected.splitlines(),
                    fromfile=f"existing/{rel}", tofile=f"expected/{rel}", n=1)
                print("\n".join(list(diff)[:30]))
    if a.mode == "check":
        print(f"ALLOCATOR_CODEGEN CHECK {'PASS' if not mismatches else 'FAIL'} files={len(wanted)} mismatches={mismatches}")
        return 0 if not mismatches else 1
    for rel, expected in wanted.items():
        atomic_write(dest / rel, expected)
    print(f"ALLOCATOR_CODEGEN APPLIED dest={dest} files={len(wanted)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
