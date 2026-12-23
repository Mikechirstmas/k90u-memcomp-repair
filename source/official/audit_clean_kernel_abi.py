#!/usr/bin/env python3
"""Reconcile rebuilt kernel exports with every import of all 431 stock modules."""
import collections
import json
import pathlib
import re
import subprocess
import sys

E = pathlib.Path("/mnt/e/test/k90u_revalidation")
MODULES = E / "ramdisk_tree/lib/modules"
SYMVERS = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "/root/k90u_baseline_out/Module.symvers")
OUT = E / (sys.argv[2] if len(sys.argv) > 2 else "clean_kernel_abi_audit.json")

new = {}
for line in SYMVERS.read_text(errors="replace").splitlines():
    f = line.split("\t")
    if len(f) >= 2 and re.fullmatch(r"0x[0-9a-fA-F]{8}", f[0]):
        new[f[1]] = (f[0].lower(), f[2] if len(f) > 2 else "vmlinux")
stock = {}
for line in (E / "vendor_stock_module_exports.tsv").read_text().splitlines():
    if line.strip():
        m, s, c = line.split("\t")
        stock.setdefault(s, []).append((m, c))
expected = {}
for line in (E / "vendor_kernel_expected_symbols.tsv").read_text().splitlines():
    if line.strip():
        s, c, n = line.split("\t")
        expected[s] = c

matched = missing = mismatch = 0
companion_matched = 0
companion_providers = collections.Counter()
missing_syms = collections.Counter()
mismatch_syms = collections.Counter()
rows = []
for ko in sorted(MODULES.glob("*.ko")):
    dump = subprocess.check_output(["modprobe", "--dump-modversions", str(ko)], text=True)
    required = {}
    for line in dump.splitlines():
        m = re.fullmatch(r"(0x[0-9a-fA-F]+)\s+(\S+)", line.strip())
        if m:
            required[m.group(2)] = m.group(1).lower()
    km = kmm = ma = mm = un = conflicts = 0
    cm = 0
    unresolved_names = []
    conflict_names = []
    for sym, crc in sorted(required.items()):
        entry = new.get(sym)
        if entry is not None:
            new_crc, provider = entry
            pbase = provider.rsplit("/", 1)[-1] + ".ko"
            # Preserve every stock module we actually scanned. Rebuilt modules
            # with the same basename (zram/zsmalloc etc.) are not substitutes.
            # Only non-colliding rebuilt GKI companions may supply imports.
            is_companion = provider != "vmlinux" and pbase not in {p.name for p in MODULES.glob("*.ko")}
        else:
            new_crc = provider = None
            is_companion = False
        if entry is not None and new_crc == crc and (provider == "vmlinux" or is_companion):
            if provider == "vmlinux":
                km += 1; matched += 1
            else:
                cm += 1; companion_matched += 1
                companion_providers[provider] += 1
        elif entry is not None and provider == "vmlinux":
            # Even when another stock module exports the expected CRC, the
            # kernel's export has precedence in normal symbol lookup; flag it.
            mismatch += 1; mm += 1
            mismatch_syms[sym] += 1
            conflict_names.append(sym)
        elif sym in stock and any(c == crc for _, c in stock[sym]):
            ma += 1
        else:
            missing += 1; un += 1
            missing_syms[sym] += 1
            unresolved_names.append(sym)
    rows.append({"module": ko.name, "required": len(required), "kernel_match": km,
                 "new_gki_companion_match": cm, "kernel_crc_mismatch": mm, "stock_module_match": ma, "unresolved": un,
                 "unresolved_symbols": unresolved_names, "kernel_conflict_symbols": conflict_names})

vmlinux_only = {s for s, (_, provider) in new.items() if provider == "vmlinux"}
exp_present = set(expected) & vmlinux_only
exp_match = sorted(s for s in exp_present if new[s][0] == expected[s])
exp_mismatch = sorted(s for s in exp_present if new[s][0] != expected[s])
exp_missing = sorted(set(expected) - vmlinux_only)
report = {
    "symvers": str(SYMVERS), "symvers_export_rows": len(new), "new_vmlinux_export_count": len(vmlinux_only),
    "stock_modules_scanned": len(rows), "total_import_occurrences": sum(r["required"] for r in rows),
    "imports_kernel_crc_match": matched, "imports_kernel_crc_mismatch": mismatch,
    "imports_new_gki_companion_crc_match": companion_matched,
    "new_gki_companion_provider_occurrences": dict(companion_providers),
    "imports_stock_module_crc_match": sum(r["stock_module_match"] for r in rows),
    "imports_unresolved": missing,
    "fully_satisfied_modules": sum(1 for r in rows if not r["unresolved"] and not r["kernel_crc_mismatch"] and not r["kernel_conflict_symbols"]),
    "modules_with_any_gap_or_conflict": sum(1 for r in rows if r["unresolved"] or r["kernel_crc_mismatch"] or r["kernel_conflict_symbols"]),
    "unique_expected_kernel_symbols": len(expected),
    "expected_present_in_new_kernel": len(exp_present),
    "expected_crc_match": len(exp_match), "expected_crc_mismatch": len(exp_mismatch),
    "expected_absent_from_new_symvers": len(exp_missing),
    "expected_crc_mismatch_names": [{"symbol": s, "stock_crc": expected[s], "new_crc": new[s][0]} for s in exp_mismatch],
    "expected_missing_names": exp_missing,
    "unresolved_import_occurrences_by_symbol": missing_syms.most_common(),
    "kernel_crc_mismatch_import_occurrences_by_symbol": mismatch_syms.most_common(),
    "rows": rows,
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({k:v for k,v in report.items() if k not in {"rows", "expected_missing_names", "expected_crc_mismatch_names"}}, indent=2))
print("expected_missing_sample", exp_missing[:35])
print("expected_crc_mismatch_sample", exp_mismatch[:20])
print("unresolved_module_sample", [(r["module"], r["unresolved"], r["unresolved_symbols"][:8]) for r in rows if r["unresolved"]][:12])
