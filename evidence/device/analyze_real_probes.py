#!/usr/bin/env python3
"""Parse captured real-device memprobe logs (not QEMU), bytes and integrity only.
Instantaneous snapshots can include concurrent system activity; do not treat the
small delta fluctuation as precision hardware measurement or as a benchmark suite.
"""
import json, pathlib, re, statistics
D = pathlib.Path(__file__).resolve().parent / "data"
LOGS = {
    "B_text256": "B_probe_text256_c10_1411.log",
    "stock_text256": "stock_probe_text256_c10_1414.log",
    "B_random256": "B_probe_random256_c10_1411.log",
    "stock_random256": "stock_probe_random256_c10_1414.log",
    "B_mixed64": "B_probe_mixed64_c2_1410.log",
    "stock_mixed64": "stock_probe_mixed64_c2_1415.log",
}
def parse(path):
    raw = path.read_bytes()
    t = raw.decode("utf-16") if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else raw.decode("utf-8", errors="replace")
    result = {"file": str(path), "size": path.stat().st_size,
              "pattern": int(re.search(r"pattern=(\d+)", t).group(1)),
              "mib": int(re.search(r"mib=(\d+)", t).group(1)),
              "memprobe_ok": "MEMPROBE_RESULT ok=1" in t,
              "phase": {}}
    for phase in ("before_fill", "after_pageout", "after_readback"):
        result["phase"][phase] = {}
        for cyc in (0, 1, 2, 10):
            key = f"SNAP {phase} c{cyc} "
            for line in t.splitlines():
                if not line.startswith(key):
                    continue
                if line.startswith(key + "/sys/kernel/mm/memcomp/stat="):
                    v = line.split("=", 1)[1].split()
                    if len(v) == 3 and all(x.isdigit() for x in v):
                        result["phase"][phase].setdefault(f"memcomp_c{cyc}", dict(zip(("raw_stored", "compressed", "pool"), map(int, v))))
                if line.startswith(key + "/sys/block/zram0/mm_stat="):
                    v = line.split("=", 1)[1].split()
                    if len(v) == 9 and all(x.isdigit() for x in v):
                        result["phase"][phase].setdefault(f"zram_c{cyc}", dict(zip(("raw_stored", "compressed", "mem_used"), map(int, v[:3]))))
                if line.startswith(key + "memavailable_kb="):
                    result["phase"][phase][f"memavailable_kb_c{cyc}"] = int(line.split("=",1)[1].split()[0])
    result["cycles"] = []
    for cyc, ok, ns, mn, mj in re.findall(r"^READBACK cycle=(\d+) ok=(\d).*?elapsed_ns=(\d+).*?minflt_delta=(\d+) majflt_delta=(\d+)", t, re.M):
        result["cycles"].append({"cycle": int(cyc), "ok": int(ok) == 1, "read_ms": int(ns) / 1e6, "minflt": int(mn), "majflt": int(mj)})
    return result
p = {k: parse(D / v) for k, v in LOGS.items()}
def delta(a, b, field):
    return b[field] - a[field]
comparison = {}
# Text and random: the first pageout of B text and stock text/random were effective.
for kind in ("text256", "random256"):
    b, s = p["B_" + kind], p["stock_" + kind]
    entry = {"input_mib": b["mib"], "integrity": {"B_cycles_ok": sum(c["ok"] for c in b["cycles"]), "B_cycles_total": len(b["cycles"]), "stock_cycles_ok": sum(c["ok"] for c in s["cycles"]), "stock_cycles_total": len(s["cycles"])}}
    if kind == "text256":
        for label, x in (("B", b), ("stock", s)):
            entry[label] = {"engine": "MEMCOMP zstd" if label == "B" else "stock zram lzo-rle", "delta": {f: delta(x["phase"]["before_fill"][("memcomp_c0" if label == "B" else "zram_c0")], x["phase"]["after_pageout"][("memcomp_c1" if label == "B" else "zram_c1")], f) for f in ("raw_stored", "compressed", "pool" if label == "B" else "mem_used")}}
        bd, sd = entry["B"]["delta"], entry["stock"]["delta"]
        entry["saving_pool_bytes"] = sd["mem_used"] - bd["pool"]; entry["saving_pool_percent"] = 100 * entry["saving_pool_bytes"] / sd["mem_used"]
        entry["saving_compressed_bytes"] = sd["compressed"] - bd["compressed"]; entry["saving_compressed_percent"] = 100 * entry["saving_compressed_bytes"] / sd["compressed"]
    else:
        entry["B"] = {"memcomp_delta": {f: delta(b["phase"]["before_fill"]["memcomp_c0"], b["phase"]["after_pageout"]["memcomp_c1"], f) for f in ("raw_stored", "compressed", "pool")}, "zram_final_delta_after_10_cycles": {k: delta(b["phase"]["before_fill"]["zram_c0"], b["phase"]["after_pageout"]["zram_c10"], f) for k, f in (("raw_stored", "raw_stored"), ("compressed", "compressed"), ("mem_used", "mem_used"))}}
        entry["stock"] = {"engine": "zram lzo-rle", "delta": {k: delta(s["phase"]["before_fill"]["zram_c0"], s["phase"]["after_pageout"]["zram_c1"], f) for k, f in (("raw_stored", "raw_stored"), ("compressed", "compressed"), ("mem_used", "mem_used"))}}
        entry["interpretation"] = "B retained random pages in zram, not MEMCOMP; both physical-footprint increments are 256 MiB within concurrent-sampling/accounting noise."
    comparison[kind] = entry
# Mixed needs summing the two backends on B: MEMCOMP peak after first pageout and
# zram's incremental 16 MiB observed after second pageout. Stock uses zram only.
b, s = p["B_mixed64"], p["stock_mixed64"]
bm, bz = b["phase"], s["phase"]
b_mc = {"raw_stored": delta(bm["before_fill"]["memcomp_c0"], bm["after_pageout"]["memcomp_c1"], "raw_stored"), "compressed": delta(bm["before_fill"]["memcomp_c0"], bm["after_pageout"]["memcomp_c1"], "compressed"), "pool": delta(bm["before_fill"]["memcomp_c0"], bm["after_pageout"]["memcomp_c1"], "pool")}
b_zr = {k: delta(bm["before_fill"]["zram_c0"], bm["after_pageout"]["zram_c2"], f) for k, f in (("raw_stored", "raw_stored"), ("compressed", "compressed"), ("mem_used", "mem_used"))}
s_zr = {k: delta(s["phase"]["before_fill"]["zram_c0"], s["phase"]["after_pageout"]["zram_c1"], f) for k, f in (("raw_stored", "raw_stored"), ("compressed", "compressed"), ("mem_used", "mem_used"))}
bpool = b_mc["pool"] + b_zr["mem_used"]; bcomp = b_mc["compressed"] + b_zr["compressed"]
comparison["mixed64"] = {"input_mib": 64, "B_memcomp_delta": b_mc, "B_zram_delta": b_zr, "B_combined_physical_delta_compressed": bcomp, "B_combined_physical_delta_pool": bpool, "stock_zram_delta": s_zr, "saving_pool_bytes": s_zr["mem_used"] - bpool, "saving_pool_percent": 100 * (s_zr["mem_used"] - bpool) / s_zr["mem_used"], "saving_compressed_bytes": s_zr["compressed"] - bcomp, "saving_compressed_percent": 100 * (s_zr["compressed"] - bcomp) / s_zr["compressed"], "integrity": {"B_cycles_ok": sum(c["ok"] for c in b["cycles"]), "stock_cycles_ok": sum(c["ok"] for c in s["cycles"])}}
latency = {}
for name, log in p.items():
    # Some single pages may be serviced by a minor fault (shared/zero pages);
    # count a cycle as an effective eviction/refault when within 64 pages of
    # the whole input incurred major faults. The non-evicting fast cycles are excluded.
    eff = [c["read_ms"] for c in log["cycles"] if c["ok"] and c["majflt"] >= log["mib"] * 256 - 64]
    allr = [c["read_ms"] for c in log["cycles"] if c["ok"]]
    latency[name] = {"all_ok_readback_ms": allr, "all_mean_ms": statistics.mean(allr), "effective_major_fault_cycles_ms": eff, "effective_mean_ms": statistics.mean(eff) if eff else None, "effective_cycles": len(eff)}
comparison["latency_observation_only"] = {"by_log": latency, "warning": "Not a matched thermal/CPU benchmark: B text/random were collected after prior game/stress and higher thermal/load; B random also had alternating non-evicting MADV_PAGEOUT calls. Do not claim speed-up."}
out = {"source": "real phone e73188d5, synthetic patterns, not QEMU", "parsed_logs": p, "comparison": comparison}
(D / "real_probe_comparison.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
print(json.dumps(comparison, indent=2))
