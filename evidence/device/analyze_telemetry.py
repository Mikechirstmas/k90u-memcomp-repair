#!/usr/bin/env python3
"""Summarise collector CSV without inventing observations for offline rows.
Python stdlib only. Instantaneous counters are reported as peaks, never summed.
"""
import argparse, csv, datetime, json, math, pathlib, statistics, sys

ZRAM_FIELDS = ["orig_data_bytes", "compr_data_bytes", "mem_used_bytes", "limit_bytes",
               "max_used_bytes", "same_pages", "pages_compacted", "huge_pages", "huge_pages_since"]
NUMERIC = ["uptime_s", "load1", "mem_total_kb", "mem_free_kb", "mem_available_kb",
           "swap_total_kb", "swap_free_kb", "swap_cached_kb", "sreclaimable_kb", "shmem_kb",
           "slab_kb", "active_anon_kb", "inactive_anon_kb", "memcomp_raw_bytes",
           "memcomp_compressed_bytes", "memcomp_pool_bytes", "zram_swap_size_kb",
           "zram_swap_used_kb", "battery_level", "battery_status", "battery_temp_decic",
           "battery_voltage_mv", "battery_current_ua", "pgscan_kswapd", "pgscan_direct",
           "pgsteal_kswapd", "pgsteal_direct", "pgmajfault", "oom_kill", "module_count"]

def num(row, key):
    try:
        v = float(row.get(key, ""))
        return v if math.isfinite(v) else None
    except (ValueError, TypeError):
        return None

def stats(vals):
    vals = [v for v in vals if v is not None]
    if not vals:
        return None
    return {"n": len(vals), "min": min(vals), "max": max(vals), "mean": sum(vals) / len(vals),
            "median": statistics.median(vals), "first": vals[0], "last": vals[-1]}

def parse_time(s):
    try:
        return datetime.datetime.fromisoformat(s)
    except (ValueError, TypeError):
        return None

def analyse(path):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    live = [r for r in rows if r.get("adb_ok") == "1"]
    summary = {"file": str(path), "rows": len(rows), "live_rows": len(live),
               "offline_rows": len(rows) - len(live)}
    if rows:
        summary["first_row_time"] = rows[0].get("time_local", "")
        summary["last_row_time"] = rows[-1].get("time_local", "")
    if not live:
        summary["note"] = "No observations while connected; offline rows contain no memory measurements."
        return summary
    summary["first_live_time"] = live[0].get("time_local", "")
    summary["last_live_time"] = live[-1].get("time_local", "")
    summary["kernels"] = sorted(set(r.get("kernel_release", "") for r in live if r.get("kernel_release")))
    summary["compressor"] = sorted(set(r.get("memcomp_compressor", "") for r in live if r.get("memcomp_compressor")))
    summary["exec_mode"] = sorted(set(r.get("memcomp_exec_mode", "") for r in live if r.get("memcomp_exec_mode")))
    metrics = {k: stats([num(r, k) for r in live]) for k in NUMERIC if any(num(r, k) is not None for r in live)}
    summary["metrics"] = metrics
    uptimes = [num(r, "uptime_s") for r in live if num(r, "uptime_s") is not None]
    summary["uptime_regressions"] = sum(1 for a, b in zip(uptimes, uptimes[1:]) if b < a)
    summary["shell_uid0_samples"] = sum(1 for r in live if r.get("shell_uid") == "0")
    # Report only positive stored bytes and only for rows having both byte counters.
    byte_rows = [(num(r, "memcomp_raw_bytes"), num(r, "memcomp_compressed_bytes"), num(r, "memcomp_pool_bytes"), r)
                 for r in live if num(r, "memcomp_raw_bytes") is not None and num(r, "memcomp_raw_bytes") > 0]
    if byte_rows:
        best = max(byte_rows, key=lambda x: x[0])
        raw, comp, pool, row = best
        summary["memcomp_peak_by_raw_stored"] = {
            "time_local": row.get("time_local", ""), "raw_stored_bytes": raw,
            "compressed_bytes": comp, "pool_bytes": pool,
            "compressed_to_raw": comp / raw if comp is not None else None,
            "pool_to_raw": pool / raw if pool is not None else None,
            "saved_vs_raw_bytes_pool": raw - pool if pool is not None else None,
            "nonzero_stored_samples": len(byte_rows),
        }
    zr = []
    for r in live:
        toks = r.get("zram0_mm_stat", "").split()
        if toks and all(t.isdigit() for t in toks):
            zr.append((r, [int(t) for t in toks]))
    if zr:
        lengths = sorted(set(len(v) for _, v in zr))
        summary["zram_mm_stat_lengths"] = lengths
        if len(lengths) == 1 and lengths[0] <= len(ZRAM_FIELDS):
            names = ZRAM_FIELDS[:lengths[0]]
            d = {name: {"min": min(v[i] for _, v in zr), "max": max(v[i] for _, v in zr),
                        "first": zr[0][1][i], "last": zr[-1][1][i]} for i, name in enumerate(names)}
            raw = d["orig_data_bytes"]["max"]
            summary["zram_extremes"] = d
            if raw > 0:
                summary["zram_max_raw_snapshot"] = {
                    "raw_stored_bytes": raw, "compr_data_bytes": d["compr_data_bytes"]["max"],
                    "mem_used_bytes": d["mem_used_bytes"]["max"],
                    "compressed_to_raw_if_coincident_maxima": d["compr_data_bytes"]["max"] / raw,
                }
    return summary

def print_human(s):
    print(f"FILE {s['file']}: rows={s['rows']} live={s['live_rows']} offline={s['offline_rows']}")
    if not s.get("live_rows"):
        print("  " + s.get("note", "No data")); return
    print(f"  live interval: {s['first_live_time']} .. {s['last_live_time']}")
    print(f"  kernel(s): {s.get('kernels')}  compressor={s.get('compressor')} mode={s.get('exec_mode')}")
    print(f"  uptime regressions={s['uptime_regressions']}  numeric samples={len(s['metrics'])}")
    m = s["metrics"]
    for k in ("mem_available_kb", "mem_free_kb", "swap_free_kb", "zram_swap_used_kb", "oom_kill", "pgmajfault"):
        if k in m:
            x = m[k]; print(f"  {k}: min={x['min']:g} median={x['median']:g} max={x['max']:g} last={x['last']:g}")
    p = s.get("memcomp_peak_by_raw_stored")
    if p:
        print(f"  MEMCOMP peak raw: {p['time_local']} raw={p['raw_stored_bytes']:.0f} B compressed={p['compressed_bytes']:.0f} B pool={p['pool_bytes']:.0f} B")
        print(f"    compressed/raw={p['compressed_to_raw']:.4%} pool/raw={p['pool_to_raw']:.4%} saved={p['saved_vs_raw_bytes_pool']:.0f} B nonzero_samples={p['nonzero_stored_samples']}")
    else:
        print("  MEMCOMP: no sampled instantaneous raw>0 observation")
    if "zram_extremes" in s:
        print(f"  zram mm_stat lengths={s['zram_mm_stat_lengths']} raw max={s['zram_extremes']['orig_data_bytes']['max']} B")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv", nargs="+", type=pathlib.Path)
    ap.add_argument("--json", type=pathlib.Path, help="write structured summaries to this path")
    args = ap.parse_args()
    summaries = [analyse(p) for p in args.csv]
    for s in summaries: print_human(s)
    if args.json:
        args.json.write_text(json.dumps({"schema": 1, "summaries": summaries}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"JSON {args.json}")

if __name__ == "__main__":
    main()
