#!/usr/bin/env python3
"""Static acceptance gate for the K90U MEMCOMP coexistence repair.

This is deliberately independent of the QEMU harness: it checks the pinned
source, compiler outputs, exported KMI, configuration delta and vendor ABI
audit artifact. QEMU runtime coverage is a separate required gate.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
TOOLS = Path("/root/official_clang_r510928/bin")
PIN = json.loads((HERE / "allocator_pinning.json").read_text())
checks = []


def check(name, ok, detail=""):
    checks.append({"name": name, "ok": bool(ok), "detail": str(detail)})


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def output(cmd):
    return subprocess.check_output([str(x) for x in cmd], text=True, errors="replace")


def nm_object(path, mode):
    rows = output([TOOLS / "llvm-nm", mode, path]).splitlines()
    result = []
    for line in rows:
        p = line.split()
        if len(p) == 2 and p[0] == "U":
            result.append((None, p[1]))
        elif len(p) >= 3:
            result.append((p[-2], p[-1]))
    return result


def parse_config(path):
    state = {}
    for line in Path(path).read_text().splitlines():
        m = re.match(r"^# (CONFIG_[A-Za-z0-9_]+) is not set$", line)
        if m:
            state[m.group(1)] = "unset"
        elif "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            if k.startswith("CONFIG_"):
                state[k] = v
    return state


def parse_symvers(path):
    rows = []
    for line in Path(path).read_text().splitlines():
        p = line.split("\t")
        if len(p) >= 4:
            rows.append({"crc": p[0], "symbol": p[1], "module": p[2],
                         "export": p[3], "namespace": p[4] if len(p) > 4 else ""})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="/root/k90u_repair_work")
    ap.add_argument("--out", default="/root/k90u_repair_nosig_out")
    ap.add_argument("--profile", choices=["A", "B"], required=True)
    ap.add_argument("--baseline-out", default="/root/k90u_baseline_out")
    ap.add_argument("--pristine", default="/root/k90u_prod_memcomp")
    ap.add_argument("--audit")
    ap.add_argument("--json")
    a = ap.parse_args()
    src, out, base = Path(a.src), Path(a.out), Path(a.baseline_out)

    # Pinned input identity. Updating any hash is an explicit maintenance act.
    for rel, expected in PIN["sources"].items():
        p = src / rel
        check(f"pinned_source:{rel}", p.is_file() and sha(p) == expected,
              sha(p) if p.is_file() else "missing")
    check("public_zsmalloc_matches_failed_candidate_input",
          (src / "mm/zsmalloc.c").read_bytes() == (Path(a.pristine) / "mm/zsmalloc.c").read_bytes(),
          "public source is the pinned overlay copy, not upstream in-place mutation")
    configured_tool = output([TOOLS / "clang", "--version"]).splitlines()[0]
    check("official_toolchain", PIN["toolchain"]["clang"] in configured_tool, configured_tool)

    # Source-level ownership boundaries.
    private = (src / "mm/memcomp_zsmalloc.c").read_text()
    public = (src / "mm/zsmalloc.c").read_text()
    hdr = (src / "include/linux/memcomp_zsmalloc.h").read_text()
    mc = (src / "mm/memcomp.c").read_text()
    public_exports = re.findall(r"^EXPORT_SYMBOL_GPL\((zs_[a-z_]+)\);$", public, re.M)
    check("public_source_exports_exact11", set(public_exports) == set(PIN["public_zsmalloc_api"]) and len(public_exports) == 11,
          ",".join(public_exports))
    check("private_source_no_exports", re.search(r"^\s*EXPORT_SYMBOL", private, re.M) is None)
    check("private_source_dynamic_hotplug",
          "cpuhp_setup_state(CPUHP_BP_PREPARE_DYN" in private
          and "memcomp_priv_zs_cpuhp_state = ret" in private
          and "cpuhp_remove_state(memcomp_priv_zs_cpuhp_state)" in private
          and re.search(r"cpuhp_setup_state\s*\(\s*CPUHP_MM_ZS_PREPARE", private) is None)
    check("private_source_no_zpool_driver_registration",
          re.search(r"^\s*zpool_register_driver\s*\(", private, re.M) is None)
    check("private_alias_scope", "#ifdef MEMCOMP_ZS_API_ALIASES" in hdr
          and "#define MEMCOMP_ZS_API_ALIASES 1\n#include <linux/memcomp_zsmalloc.h>" in mc)
    check("public_zsmalloc_still_built_as_module",
          (out / "mm/zsmalloc.ko").is_file() and (out / "mm/zsmalloc.o").is_file())

    # Object-level evidence from the actual build directory.
    priv_obj, mc_obj = out / "mm/memcomp_zsmalloc.o", out / "mm/memcomp.o"
    if priv_obj.is_file():
        syms = nm_object(priv_obj, "--defined-only")
        defined = {n for typ, n in syms if typ == "T" and n.startswith("memcomp_priv_zs_")}
        check("private_object_defines_exact12", defined == set(PIN["private_zsmalloc_api"]),
              f"defined={len(defined)}")
        weird = {n for typ, n in syms if typ in "BDGRS" and n.startswith(("memcomp_priv_zs_", "zs_"))}
        check("private_object_no_global_data_leak", not weird, ",".join(sorted(weird)))
        undef = {n for typ, n in nm_object(priv_obj, "-u")}
        check("private_object_no_public_zs_dependencies", not (undef & set(PIN["public_zsmalloc_api"])),
              ",".join(sorted(undef & set(PIN["public_zsmalloc_api"]))))
        sections = output([TOOLS / "llvm-readelf", "-SW", priv_obj])
        ks = [x for x in sections.splitlines() if re.search(r"\.ksymtab|__ksymtab|__kcrctab", x)]
        check("private_object_no_ksymtab_sections", not ks, f"matched_sections={len(ks)}")
    else:
        check("private_object_exists", False, str(priv_obj))
    if mc_obj.is_file():
        undef_mc = {n for typ, n in nm_object(mc_obj, "-u")}
        check("memcomp_object_no_public_zs_dependencies", not (undef_mc & set(PIN["public_zsmalloc_api"])),
              ",".join(sorted(undef_mc & set(PIN["public_zsmalloc_api"]))))
        private_used = undef_mc & set(PIN["private_zsmalloc_api"])
        check("memcomp_links_only_expected_private_symbols", private_used == set(PIN["memcomp_uses_private_symbols"]),
              ",".join(sorted(private_used)))
    else:
        check("memcomp_object_exists", False, str(mc_obj))

    # Exported KMI must be exactly the original clean baseline, not merely similar.
    for fn, pin_key in (("Module.symvers", "baseline_Module.symvers_sha256"),
                        ("vmlinux.symvers", "baseline_vmlinux.symvers_sha256")):
        got = sha(out / fn) if (out / fn).is_file() else "missing"
        want = PIN["kmi"][pin_key]
        check(f"kmi_exact_baseline:{fn}", got == want and got == sha(base / fn), got)
    syms = parse_symvers(out / "Module.symvers")
    public_rows = [r for r in syms if r["symbol"] in PIN["public_zsmalloc_api"]]
    check("symvers_public_zs_owner_is_module_only",
          len(public_rows) == 11 and all(r["module"] == "mm/zsmalloc" and r["export"] == "EXPORT_SYMBOL_GPL" for r in public_rows),
          ",".join(f"{r['symbol']}->{r['module']}" for r in public_rows))
    check("symvers_no_private_or_extra_public_zs",
          all(r["module"] == "mm/zsmalloc" for r in syms if r["symbol"].startswith("zs_"))
          and not any("memcomp_priv_zs_" in r["symbol"] for r in syms)
          and not any(r["symbol"] == "zs_obj_write" for r in syms))
    vrows = parse_symvers(out / "vmlinux.symvers")
    check("vmlinux_symvers_no_duplicate_zs_api",
          not any(r["symbol"] in PIN["public_zsmalloc_api"] or r["symbol"].startswith("memcomp_priv_zs_") for r in vrows))
    check("whitelist_exact", sha(out / "abi_symbollist.raw") == PIN["kmi"]["abi_symbollist_sha256"])

    # Configuration: baseline + only the explicitly understood exceptions.
    cfg, bcfg = parse_config(out / ".config"), parse_config(base / ".config")
    delta = {k: (bcfg.get(k, "<absent>"), v) for k, v in cfg.items() if bcfg.get(k, "<absent>") != v}
    wanted_delta = {
        "CONFIG_MEMCOMP": "<absent>", "CONFIG_MEMCOMP_DEFAULT_COMPRESSOR": "<absent>",
        "CONFIG_MEMCOMP_DEBUG_STATS": "<absent>", "CONFIG_MEMCOMP_PROACTIVE_CONTROLLER": "<absent>",
    }
    if a.profile == "B":
        wanted_delta["CONFIG_MODULE_SIG_PROTECT"] = "y"
    got_delta = {k: old for k, (old, new) in delta.items()}
    check("config_delta_allowlist", got_delta == wanted_delta, json.dumps(delta, sort_keys=True))
    required = {
        "CONFIG_MEMCOMP": "y", "CONFIG_MEMCOMP_DEFAULT_COMPRESSOR": '"zstd"',
        "CONFIG_ZSMALLOC": "m", "CONFIG_ZRAM": "m", "CONFIG_ZSWAP": "unset",
        "CONFIG_MEMCOMP_DEBUG_STATS": "unset", "CONFIG_MEMCOMP_PROACTIVE_CONTROLLER": "unset",
        "CONFIG_MEMCOMP_KUNIT_TEST": None, "CONFIG_MODVERSIONS": "y", "CONFIG_MODULE_SIG": "y",
        "CONFIG_MODULE_SIG_ALL": "y", "CONFIG_MODULE_SIG_FORCE": "unset",
        "CONFIG_TRIM_UNUSED_KSYMS": "y", "CONFIG_UNUSED_KSYMS_WHITELIST": '"abi_symbollist.raw"',
        "CONFIG_LOCALVERSION": '"-4k"', "CONFIG_SWAP": "y", "CONFIG_XXHASH": "y",
        "CONFIG_CRYPTO_ZSTD": "y",
    }
    required["CONFIG_MODULE_SIG_PROTECT"] = "y" if a.profile == "A" else "unset"
    badcfg = {k: (cfg.get(k), v) for k, v in required.items() if cfg.get(k) != v}
    check("config_required_values", not badcfg, json.dumps(badcfg, sort_keys=True))

    # Build log and machine-readable ABI audit.
    log = (out / "build.log").read_text(errors="replace") if (out / "build.log").exists() else ""
    bad = [x for x in log.splitlines() if re.search(r"\berror:|\bfatal error:|undefined reference|Error [0-9]+|warning:", x, re.I)]
    check("build_log_no_diagnostics", bool(log) and not bad, f"lines={len(log.splitlines())} bad={len(bad)}")
    if a.audit:
        j = json.loads(Path(a.audit).read_text())
        expected_int = {
            "stock_modules_scanned": 431, "total_import_occurrences": 20189,
            "imports_kernel_crc_match": 17203, "imports_kernel_crc_mismatch": 0,
            "imports_new_gki_companion_crc_match": 9, "imports_stock_module_crc_match": 2977,
            "imports_unresolved": 0, "fully_satisfied_modules": 431,
            "modules_with_any_gap_or_conflict": 0, "unique_expected_kernel_symbols": 2766,
            "expected_present_in_new_kernel": 2757, "expected_crc_match": 2757,
            "expected_crc_mismatch": 0, "expected_absent_from_new_symvers": 9,
        }
        wrong = {k: (j.get(k), v) for k, v in expected_int.items() if j.get(k) != v}
        check("vendor431_audit_counts", not wrong, json.dumps(wrong, sort_keys=True))
        missing = set(j.get("expected_missing_names", []))
        check("only_expected_nine_helpers_absent_from_vmlinux",
              len(missing) == 9 and all(x.startswith("rfkill_") or x in ("arc4_setkey", "arc4_crypt") for x in missing),
              ",".join(sorted(missing)))
    else:
        check("vendor431_audit_json_supplied", False, "--audit required for release acceptance")

    failures = [c for c in checks if not c["ok"]]
    report = {"status": "PASS" if not failures else "FAIL", "profile": a.profile,
              "src": str(src), "out": str(out), "pinned_upstream": PIN["upstream"]["commit"],
              "passed": len(checks) - len(failures), "total": len(checks), "checks": checks}
    if a.json:
        Path(a.json).write_text(json.dumps(report, indent=2) + "\n")
    for c in checks:
        print(("PASS " if c["ok"] else "FAIL ") + c["name"] + ((" :: " + c["detail"]) if (not c["ok"] and c["detail"]) else ""))
    print(f"REGRESSION_GATE {report['status']} profile={a.profile} checks={len(checks)-len(failures)}/{len(checks)}")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
