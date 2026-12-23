#!/usr/bin/env python3
"""Read-only ELF audit of the backed-up stock modules.

Imports (with modversions CRCs) come from modprobe --dump-modversions via the
earlier audit. Exported symbols and their CRC payloads are read directly from
the unstripped stock ELF modules. No stock file is modified.
"""
import collections
import json
import pathlib
import re
import struct
import subprocess

ROOT = pathlib.Path("/mnt/e/test/k90u_revalidation")
MODULES = ROOT / "ramdisk_tree/lib/modules"
AUDIT = ROOT / "vendor_crc_audit.json"
OUT = ROOT / "vendor_provider_audit.json"

sec_re = re.compile(r"^\s*\[\s*(\d+)\]\s+(\S+)\s+(\S+)\s+([0-9a-fA-F]+)\s+([0-9a-fA-F]+)\s+([0-9a-fA-F]+)")
sym_re = re.compile(r"^\s*(?:\d+:\s+)?([0-9a-fA-F]+)\s+\d+\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)")

def read_exports(path):
    sects = {}
    out = subprocess.check_output(["readelf", "-SW", str(path)], text=True)
    for line in out.splitlines():
        m = sec_re.match(line)
        if m:
            no, name, typ, addr, off, size = m.groups()
            sects[int(no)] = (name, int(addr, 16), int(off, 16), int(size, 16))
    data = path.read_bytes()
    syms = subprocess.check_output(["readelf", "-sW", str(path)], text=True)
    ks = []
    crcs = {}
    for line in syms.splitlines():
        m = sym_re.match(line)
        if not m:
            continue
        val, typ, bind, vis, ndx, name = m.groups()
        if not name:
            continue
        if name.startswith("__ksymtab_"):
            sym = name[len("__ksymtab_"):]
            if sym in ("gpl", "stringify", "gpl_future", "future", "strings"):
                continue
            ks.append(sym)
        elif name.startswith("__crc_") and ndx.isdigit():
            sec = sects.get(int(ndx))
            if not sec:
                continue
            sname, addr, off, size = sec
            if "kcrctab" not in sname:
                continue
            a = int(val, 16)
            pos = off + (a - addr)
            if off <= pos <= off + size - 4:
                crcs[name[len("__crc_"):]] = f"0x{struct.unpack_from('<I', data, pos)[0]:08x}"
    return {s: crcs.get(s) for s in sorted(set(ks))}

audit = json.loads(AUDIT.read_text(encoding="utf-8"))
rows = {row["module"]: row for row in audit["rows"] if "error" not in row}
exports = {}
duplicate_exports = collections.defaultdict(list)
for mod, row in sorted(rows.items()):
    exp = read_exports(MODULES / mod)
    exports[mod] = exp
    for s in exp:
        duplicate_exports[s].append(mod)

# Resolve every imported CRC against the stock module set first.
providers = collections.defaultdict(set)
for mod, exp in exports.items():
    for s in exp:
        providers[s].add(mod)

mod_provided_imports = []
mod_crc_mismatch = []
kernel_expected = collections.defaultdict(set)
unknown_required = []
for mod, row in sorted(rows.items()):
    required = row["matched_symbols"] + row["missing_symbols"] + row["mismatched_symbols"]
    required_crc = {}
    # Re-run only to retain CRC in this self-contained audit artifact.
    dump = subprocess.check_output(["modprobe", "--dump-modversions", str(MODULES / mod)], text=True)
    for line in dump.splitlines():
        m = re.fullmatch(r"(0x[0-9a-fA-F]+)\s+(\S+)", line.strip())
        if m:
            required_crc[m.group(2)] = m.group(1).lower()
    assert set(required) <= set(required_crc), (mod, set(required) - set(required_crc))
    for sym, crc in sorted(required_crc.items()):
        if sym in providers:
            if len(providers[sym]) > 1:
                # An import is satisfied by exactly one loaded export; retain ambiguity.
                pass
            if any(exports[p].get(sym) == crc for p in providers[sym]):
                mod_provided_imports.append({"importer": mod, "symbol": sym, "crc": crc, "providers": sorted(providers[sym])})
            else:
                mod_crc_mismatch.append({"importer": mod, "symbol": sym, "import_crc": crc, "providers": {p: exports[p][sym] for p in sorted(providers[sym])}})
        else:
            kernel_expected[sym].add((mod, crc))

crc_conflicts = {s: sorted({crc for _, crc in pairs}) for s, pairs in kernel_expected.items() if len({crc for _, crc in pairs}) != 1}
module_summary = []
for mod in sorted(rows):
    module_summary.append({
        "module": mod,
        "exports": len(exports[mod]),
        "exported_symbols_crc_missing": sorted(s for s, crc in exports[mod].items() if crc is None),
        "required_imports": rows[mod]["required"],
    })
out = {
    "stock_modules_scanned": len(rows),
    "stock_exports_total_occurrences": sum(len(x) for x in exports.values()),
    "stock_export_unique_symbols": len(providers),
    "duplicate_export_symbols": {s: m for s, m in duplicate_exports.items() if len(m) > 1},
    "imports_satisfied_by_stock_modules_occurrences": len(mod_provided_imports),
    "imports_satisfied_by_stock_modules_unique_symbols": len({x["symbol"] for x in mod_provided_imports}),
    "module_to_module_crc_mismatches": mod_crc_mismatch,
    "kernel_provided_import_occurrences": sum(len(v) for v in kernel_expected.values()),
    "kernel_provided_unique_symbols": len(kernel_expected),
    "kernel_provided_crc_conflicts": crc_conflicts,
    "kernel_expected": {s: {"crc": next(iter(pairs))[1], "importers": sorted({m for m, _ in pairs})} for s, pairs in sorted(kernel_expected.items())},
    "stock_exports": exports,
    "module_to_module_imports": mod_provided_imports,
    "modules": module_summary,
}
OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({k: v for k, v in out.items() if k not in {"kernel_expected", "stock_exports", "module_to_module_imports", "modules"}}, ensure_ascii=True, indent=2))
# Compact companion for fast later reconciliation.
compact = ROOT / "vendor_kernel_expected_symbols.tsv"
compact.write_text("".join(f"{s}\t{v['crc']}\t{len(v['importers'])}\n" for s, v in out["kernel_expected"].items()), encoding="utf-8")
compact2 = ROOT / "vendor_stock_module_exports.tsv"
compact2.write_text("".join(f"{m}\t{s}\t{crc}\n" for m, exp in exports.items() for s, crc in exp.items()), encoding="utf-8")
