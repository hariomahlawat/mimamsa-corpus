import struct, sys, collections
sys.path.insert(0, r"."); from mdregions import regions
MiB = 2**20
def mem64(path):
    with open(path, "rb") as f:
        sig, ver, n, rva = struct.unpack("<4sIII", f.read(16)); f.seek(rva)
        dirs = [struct.unpack("<III", f.read(12)) for _ in range(n)]
        for typ, size, srva in dirs:
            if typ == 9:
                f.seek(srva); cnt, baserva = struct.unpack("<QQ", f.read(16))
                descs = [struct.unpack("<QQ", f.read(16)) for _ in range(cnt)]
                out = []; off = baserva
                for start, sz in descs: out.append((start, sz, off)); off += sz
                return out
def read(path, m, addr, n):
    for start, sz, off in m:
        if start <= addr < start + sz:
            with open(path, "rb") as f: f.seek(off + addr - start); return f.read(min(n, start + sz - addr))
    return None
targets = [0x2edf4280000, 0x2ee09ae0000, 0x2ee09260000, 0x2ee08e60000, 0x2ee0b000000, 0x2ee06b80000, 0x2e6103f0000, 0x2e610130000]
for s in ("0005", "0020"):
    p = rf"<BUILD>/v3r2_succ_b7_life/out/web_Release_s{s}.dmp"; m = mem64(p); d = regions(p)
    print("s" + s)
    for ab in targets:
        com = sum(sz for b, a, sz, st, pr, ty in d["regions"] if a == ab and st == 0x1000)
        res = sum(sz for b, a, sz, st, pr, ty in d["regions"] if a == ab)
        hdr = read(p, m, ab, 0x20)
        sig = struct.unpack("<I", hdr[0x10:0x14])[0] if hdr and len(hdr) >= 0x14 else None
        kind = {0xEEFFEEFF: "NT heap segment", 0xDDEEDDEE: "Segment heap"}.get(sig, f"sig={hex(sig) if sig is not None else 'unreadable'}")
        print(f"  {hex(ab)}: committed {com/MiB:6.1f} / span {res/MiB:7.1f} MiB  {kind}")
