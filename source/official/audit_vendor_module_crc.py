#!/usr/bin/env python3
"""Read-only audit: stock vendor_boot module imports vs rebuilt kernel exports."""
import collections
import json
import pathlib
import re
import subprocess
import sys

SYMVERS = pathlib.Path("/root/k90u66_out/Module.symvers")
MODULES = pathlib.Path("/mnt/e/test/k90u_revalidation/ramdisk_tree/lib/modules")
OUT = pathlib.Path("/mnt/e/test/k90u_revalidation/vendor_crc_audit.json")

exported = {}
for line in SYMVERS.read_text(encoding="utf-8").splitlines():
    fields = line.split("\t")
    if len(fields) >= 2 and re.fullmatch(r"0x[0-9a-fA-F]{8}", fields[0]):
        exported[fields[1]] = fields[0].lower()

rows = []
needed_by = collections.Counter()
for module in sorted(MODULES.glob("*.ko")):
    proc = subprocess.run(
        ["modprobe", "--dump-modversions", str(module)],
        check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    if proc.returncode != 0:
        rows.append({"module": module.name, "error": proc.stderr.strip()})
        continue
    req = {}
    for line in proc.stdout.splitlines():
        m = re.fullmatch(r"(0x[0-9a-fA-F]+)\s+(\S+)", line.strip())
        if m:
            req[m.group(2)] = m.group(1).lower()
    matched = sorted(s for s, crc in req.items() if exported.get(s) == crc)
    mismatched = sorted(s for s, crc in req.items() if s in exported and exported[s] != crc)
    missing = sorted(s for s in req if s not in exported)
    for s in missing:
        needed_by[s] += 1
    rows.append({
        "module": module.name, "required": len(req),
        "matched": len(matched), "mismatched": len(mismatched),
        "missing": len(missing),
        "matched_symbols": matched, "missing_symbols": missing, "mismatched_symbols": mismatched,
    })

ok = [r for r in rows if "error" not in r and r["mismatched"] == 0 and r["missing"] == 0]
errs = [r for r in rows if "error" in r]
summary = {
    "rebuilt_module_symvers": str(SYMVERS), "rebuilt_exports": len(exported),
    "stock_modules_scanned": len(rows), "dump_errors": len(errs),
    "fully_satisfied": len(ok), "not_fully_satisfied": len(rows) - len(ok) - len(errs),
    "total_import_occurrences": sum(r.get("required", 0) for r in rows),
    "matched_occurrences": sum(r.get("matched", 0) for r in rows),
    "mismatched_crc_occurrences": sum(r.get("mismatched", 0) for r in rows),
    "missing_export_occurrences": sum(r.get("missing", 0) for r in rows),
    "unique_needed_symbols": len({s for r in rows for s in r.get("matched_symbols", []) + r.get("missing_symbols", []) + r.get("mismatched_symbols", [])}),
    "unique_missing_symbols": len(needed_by),
    "top_missing": needed_by.most_common(25),
    "fully_satisfied_modules": [r["module"] for r in ok],
    "rows": rows,
}
OUT.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({k: v for k, v in summary.items() if k != "rows"}, ensure_ascii=True, indent=2))
