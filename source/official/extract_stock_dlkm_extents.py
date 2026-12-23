"""Read-only logical extent export from the backed-up super image (no writes to source)."""
import json, os, sys

layout_path, source, outdir = sys.argv[1:4]
layout = json.load(open(layout_path, encoding="utf-8"))
os.makedirs(outdir, exist_ok=True)
wanted = {"system_dlkm_a", "vendor_dlkm_a"}
for part in layout["tables"]["partitions"]:
    if part["name"] not in wanted:
        continue
    dest = os.path.join(outdir, part["name"] + ".img")
    total = 0
    with open(source, "rb") as src, open(dest, "wb") as dst:
        for i in range(part["num_extents"]):
            ext = layout["tables"]["extents"][part["first_extent"] + i]
            assert ext["target_type"] == 0 and ext["target_source"] == 0
            off, length = ext["target_data"] * 512, ext["num_sectors"] * 512
            src.seek(off)
            left = length
            while left:
                data = src.read(min(left, 4 << 20))
                if not data:
                    raise EOFError((part["name"], i, left))
                dst.write(data)
                left -= len(data)
            total += length
            print(part["name"], i, "source_offset", off, "bytes", length, flush=True)
    print("WROTE", dest, total, flush=True)
