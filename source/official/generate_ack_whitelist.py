#!/usr/bin/env python3
"""Generate KMI export whitelist solely from lists shipped by the exact ACK tree."""
import hashlib
import pathlib
import re

src = pathlib.Path("/home/hao/k90u_ack_0908354")
outdir = pathlib.Path("/root/k90u_baseline_out")
outdir.mkdir(exist_ok=True)
build = (src / "BUILD.bazel").read_text()
m = re.search(r'name\s*=\s*"aarch64_additional_kmi_symbol_lists"\s*,\s*srcs\s*=\s*\[(.*?)\]\s*,', build, re.S)
assert m, "cannot locate official aarch64_additional_kmi_symbol_lists"
files = re.findall(r'"([^"]+)"', m.group(1))
files = [f for f in files if not f.startswith("#")]
assert files and all(f.startswith("android/abi_gki_aarch64") for f in files)
# The primary list is named separately in define_common_kernels().
files_with_primary = ["android/abi_gki_aarch64"] + files
symbols = {}
for rel in files_with_primary:
    p = src / rel
    assert p.is_file(), p
    for line in p.read_text(errors="replace").splitlines():
        s = line.split("#", 1)[0].strip()
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]*", s):
            symbols.setdefault(s, rel)
out = outdir / "abi_symbollist.raw"
data = "".join(s + "\n" for s in sorted(symbols))
out.write_text(data)
print("official_lists", len(files_with_primary))
print("unique_symbols", len(symbols))
print("whitelist_sha256", hashlib.sha256(data.encode()).hexdigest())
print("whitelist_path", out)
required = {line.split("\t")[0] for line in pathlib.Path("/mnt/e/test/k90u_revalidation/vendor_kernel_expected_symbols.tsv").read_text().splitlines() if line}
print("stock_required_unique", len(required))
print("stock_required_missing_from_generated_whitelist", len(required - set(symbols)))
