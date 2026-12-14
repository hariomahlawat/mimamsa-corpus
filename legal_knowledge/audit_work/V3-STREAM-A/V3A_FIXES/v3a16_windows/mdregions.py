"""Read-only: list committed memory regions from a Windows minidump (MemoryInfoListStream, type 16)."""
import struct, sys, json, collections
def regions(path):
    with open(path, "rb") as f:
        sig, ver, nstreams, rva = struct.unpack("<4sIII", f.read(16))
        assert sig == b"MDMP"
        f.seek(rva); dirs = [struct.unpack("<III", f.read(12)) for _ in range(nstreams)]
        out = {}
        for typ, size, srva in dirs:
            if typ == 16:  # MemoryInfoListStream
                f.seek(srva); hsz, esz, n = struct.unpack("<IIQ", f.read(16)); f.seek(srva + hsz)
                rs = []
                for _ in range(n):
                    b = f.read(esz)
                    base, abase, aprot, _a, rsize, state, prot, typ2, _b = struct.unpack("<QQIIQIIII", b[:48])
                    rs.append((base, abase, rsize, state, prot, typ2))
                out["regions"] = rs
            if typ == 4:  # ModuleListStream
                f.seek(srva); n, = struct.unpack("<I", f.read(4)); mods = []
                for _ in range(n):
                    b = f.read(108); base, size = struct.unpack("<QI", b[:12]); mods.append((base, size))
                out["modules"] = mods
            if typ == 3:  # ThreadListStream
                f.seek(srva); n, = struct.unpack("<I", f.read(4)); th = []
                for _ in range(n):
                    b = f.read(48); tid, = struct.unpack("<I", b[:4]); sstart, = struct.unpack("<Q", b[24:32]); th.append(sstart)
                out["stacks"] = th
        return out
if __name__ == "__main__":
    for p in sys.argv[1:]:
        d = regions(p); rs = d["regions"]
        MEM_COMMIT, MEM_RESERVE = 0x1000, 0x2000
        T = {0x20000: "PRIVATE", 0x40000: "MAPPED", 0x1000000: "IMAGE"}
        agg = collections.Counter(); cnt = collections.Counter()
        for base, ab, sz, st, pr, ty in rs:
            k = ("COMMIT" if st == MEM_COMMIT else "RESERVE" if st == MEM_RESERVE else "FREE", T.get(ty, hex(ty)))
            agg[k] += sz; cnt[k] += 1
        print(p, "regions", len(rs), "threads", len(d.get("stacks", [])))
        for k in sorted(agg): print("  ", k, round(agg[k] / 2**20, 1), "MiB", cnt[k])
