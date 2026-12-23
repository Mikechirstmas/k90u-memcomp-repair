#!/usr/bin/env python3
"""Compare stock module kernel-symbol requirements to official ABI lists."""
import json
import pathlib
import re

E = pathlib.Path("/mnt/e/test/k90u_revalidation")
ACK = pathlib.Path("/home/hao/k90u_ack_0908354/android")
XIA = pathlib.Path("/root/k90u_official_work/android")
expected_lines = (E / "vendor_kernel_expected_symbols.tsv").read_text().splitlines()
expected = {x.split("\t")[0]: x.split("\t")[1] for x in expected_lines if x}

def load_file(p):
    s = set()
    for line in p.read_text(errors="replace").splitlines():
        line = line.split("#", 1)[0].strip()
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]*", line):
            s.add(line)
    return s

ack_sets = {p.name: load_file(p) for p in sorted(ACK.glob("abi_gki_aarch64*"))
            if p.is_file() and not p.name.endswith((".stg", ".allowed_breaks", ".xml", ".json"))}
xia_sets = {p.name: load_file(p) for p in sorted(XIA.glob("abi_gki_aarch64*"))
            if p.is_file() and not p.name.endswith((".stg", ".allowed_breaks", ".xml", ".json"))}
ack_all = set().union(*ack_sets.values())
xia_all = set().union(*xia_sets.values())
schemes = {
    "ACK all additional vendor lists": ack_all,
    "ACK abi_gki_aarch64_qcom": ack_sets["abi_gki_aarch64_qcom"],
    "Xiaomi abi_gki_aarch64_qcom": xia_sets["abi_gki_aarch64_qcom"],
    "Xiaomi abi_gki_aarch64_xiaomi": xia_sets["abi_gki_aarch64_xiaomi"],
    "Xiaomi qcom + xiaomi": xia_sets["abi_gki_aarch64_qcom"] | xia_sets["abi_gki_aarch64_xiaomi"],
    "Xiaomi union all shipped android lists": xia_all,
    "ACK union + Xiaomi official lists": ack_all | xia_all,
}
kmi_report = {}
for name, s in schemes.items():
    covered = set(expected) & s
    missing = sorted(set(expected) - s)
    kmi_report[name] = {
        "list_symbols": len(s), "expected_kernel_symbols": len(expected),
        "expected_covered_by_name": len(covered), "expected_missing_by_name": len(missing),
        "sample_missing": missing[:80],
    }
(E / "kmi_coverage_before_build.json").write_text(json.dumps(kmi_report, indent=2), encoding="utf-8")
(E / "vendor_kernel_expected_missing_ack_all.txt").write_text("\n".join(sorted(set(expected) - ack_all)) + "\n", encoding="utf-8")
(E / "vendor_kernel_expected_missing_xiaomi_union.txt").write_text("\n".join(sorted(set(expected) - xia_all)) + "\n", encoding="utf-8")
print(json.dumps(kmi_report, indent=2))
