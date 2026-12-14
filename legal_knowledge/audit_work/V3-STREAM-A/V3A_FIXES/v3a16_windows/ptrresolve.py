import struct, sys, collections, io, contextlib, bisect
sys.path.insert(0, r".")
with contextlib.redirect_stdout(io.StringIO()):
    import heaphist as hh
from mdregions import regions
def modules(p):
    with open(p, "rb") as f:
        sig, ver, n, rva = struct.unpack("<4sIII", f.read(16)); f.seek(rva)
        dirs = [struct.unpack("<III", f.read(12)) for _ in range(n)]
        for typ, size, srva in dirs:
            if typ == 4:
                f.seek(srva); cnt, = struct.unpack("<I", f.read(4)); mods = []
                for i in range(cnt):
                    f.seek(srva + 4 + i * 108); b = f.read(108)
                    base, size = struct.unpack("<QI", b[:12]); namerva, = struct.unpack("<I", b[20:24])
                    f.seek(namerva); ln, = struct.unpack("<I", f.read(4)); name = f.read(ln).decode("utf-16-le").split("\\")[-1]
                    mods.append((base, base + size, name))
                return sorted(mods)
p = r"<BUILD>/v3r2_succ_b7_life/out/web_Release_s0020.dmp"
mods = modules(p); starts = [m[0] for m in mods]
d = regions(p)
def where(v):
    i = bisect.bisect_right(starts, v) - 1
    if i >= 0 and mods[i][0] <= v < mods[i][1]: return mods[i][2]
    return None
cnt, addrs, M = hh.blocks(p)
blocks = [ad for ad in addrs[65552] if struct.unpack("<I", (M.read(ad + 16 + 0x14, 4) or b"\0\0\0\0"))[0] != 0xF0E0D0C0]
hits = collections.Counter(); offs = collections.Counter()
for ad in blocks:
    u = M.read(ad + 16, 0x400) or b""
    for o in range(0, len(u) - 7, 8):
        v, = struct.unpack("<Q", u[o:o + 8]); w = where(v)
        if w: hits[w] += 1; offs[(o, w)] += 1
print(len(blocks), "non-LFH 64 KiB blocks; module pointers in their first 1 KiB:", hits.most_common(8))
print("by offset:", offs.most_common(8))
q = [struct.unpack("<8Q", (M.read(ad + 16, 64) or b"\0" * 64)) for ad in blocks[:3]]
for row in q: print([hex(x) for x in row])

# --- chain analysis: Slab { Slab* pNext; size_t size; Thread* affinity; } with user pointer = block + 16
user = {ad + 16 for ad in blocks}
nxt = {}
for ad in blocks:
    u = M.read(ad + 16, 24); pn, sz, aff = struct.unpack("<QQQ", u)
    nxt[ad + 16] = (pn, sz, aff)
pointed = {v[0] for v in nxt.values() if v[0] in user}
heads = [a for a in user if a not in pointed]
chains = []
for h in heads:
    n, a, seen = 0, h, set()
    while a in user and a not in seen: seen.add(a); n += 1; a = nxt[a][0]
    chains.append((n, hex(h), hex(nxt[h][2])))
chains.sort(reverse=True)
print("size field == 0x10000:", sum(1 for v in nxt.values() if v[1] == 0x10000), "of", len(nxt))
print("chains (length, head, affinity of head):", chains[:6], "... total chains", len(chains), "slabs in chains >1:", sum(c[0] for c in chains if c[0] > 1))
print("distinct affinity values:", collections.Counter(hex(v[2]) for v in nxt.values()).most_common(5))
