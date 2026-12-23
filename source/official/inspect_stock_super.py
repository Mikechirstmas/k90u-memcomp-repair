import json, os, struct, sys, binascii

path = sys.argv[1] if len(sys.argv) > 1 else r"E:\ROM\k90u\字库备份_k90u\super.img"
out = sys.argv[2] if len(sys.argv) > 2 else r"E:\test\k90u_revalidation\stock_super_layout.json"
with open(path, "rb") as f:
    for off in (0, 4096, 8192, 12288):
        f.seek(off); b = f.read(128)
        print(hex(off), binascii.hexlify(b[:48]).decode())
    f.seek(4096)
    g = f.read(4096)
    magic, size = struct.unpack_from("<II", g)
    checksum = g[8:40]
    max_size, slots, block_size = struct.unpack_from("<III", g, 40)
    print("geometry", hex(magic), "size", size, "max", max_size, "slots", slots, "block", block_size)
    assert magic == 0x616c4467 and size == 52
    # This device carries a backup geometry copy at 8192; primary metadata starts at 12288.
    f.seek(12288)
    h = f.read(max_size)
    hm, major, minor, hsize = struct.unpack_from("<IHHI", h)
    hcsum = h[12:44]
    tables_size = struct.unpack_from("<I", h, 44)[0]
    tsum = h[48:80]
    print("header", hex(hm), major, minor, "hsize", hsize, "tables_size", tables_size)
    assert hm == 0x414c5030
    desc = []
    # The four table descriptors follow the two checksums/tables_size.
    for i in range(4):
        off, count, esize = struct.unpack_from("<III", h, 80 + i * 12)
        desc.append((off, count, esize))
    print("descriptors partition/extent/group/block", desc)
    names = ("partitions", "extents", "groups", "block_devices")
    table = {}
    base = hsize
    for name, (off, count, esize) in zip(names, desc):
        raw = h[base + off:base + off + count * esize]
        assert len(raw) == count * esize
        if name == "partitions":
            vals = []
            for i in range(count):
                b = raw[i*esize:(i+1)*esize]
                nm = b[:36].split(b"\0", 1)[0].decode("utf-8", "replace")
                attrs, first, nexts, group = struct.unpack_from("<IIII", b, 36)
                vals.append(dict(name=nm, attributes=attrs, first_extent=first, num_extents=nexts, group=group))
        elif name == "extents":
            vals = []
            for i in range(count):
                b = raw[i*esize:(i+1)*esize]
                ns, typ, data, src = struct.unpack_from("<QIQI", b)
                vals.append(dict(num_sectors=ns, target_type=typ, target_data=data, target_source=src))
        elif name == "groups":
            vals = []
            for i in range(count):
                b = raw[i*esize:(i+1)*esize]
                nm = b[:36].split(b"\0",1)[0].decode("utf-8","replace")
                flags, maximum = struct.unpack_from("<IQ", b, 36)
                vals.append(dict(name=nm, flags=flags, maximum_size=maximum))
        else:
            vals = []
            for i in range(count):
                b = raw[i*esize:(i+1)*esize]
                first, align, aoff, size = struct.unpack_from("<QIIQ", b)
                nm = b[24:60].split(b"\0",1)[0].decode("utf-8","replace")
                flags = struct.unpack_from("<I", b, 60)[0]
                vals.append(dict(name=nm, first_sector=first, alignment=align, alignment_offset=aoff, size=size, flags=flags))
        table[name] = vals
        print(name, count, esize, vals if name != "extents" else vals[:4])
    result = {"source": path, "geometry": {"metadata_max_size":max_size,"slots":slots,"logical_block_size":block_size}, "header": {"major":major,"minor":minor,"header_size":hsize,"tables_size":tables_size}, "tables":table}
    open(out,"w",encoding="utf-8").write(json.dumps(result,ensure_ascii=False,indent=2))
    print("wrote",out)
