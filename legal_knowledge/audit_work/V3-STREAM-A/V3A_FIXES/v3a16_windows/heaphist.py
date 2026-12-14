import struct, sys, collections
sys.path.insert(0, r".")
import heapwalk as hw
from mdregions import regions
HEAP = 0x2e610130000
def blocks(p):
    M = hw.Mem(p); d = regions(p); out = collections.Counter(); addrs = {}
    commit_allocs = sorted({a for b, a, sz, st, pr, ty in d["regions"] if ty == 0x20000 and st == 0x1000})
    hh = M.read(HEAP, 0x90); enc = hh[0x88:0x90]
    for ab in commit_allocs:
        h = M.read(ab, 0x60)
        if not h or struct.unpack("<I", h[0x10:0x14])[0] != 0xFFEEFFEE or struct.unpack("<Q", h[0x28:0x30])[0] != HEAP: continue
        first, last = struct.unpack("<QQ", h[0x40:0x50])
        crs = sorted(b for b, a, sz, st, pr, ty in d["regions"] if a == ab and st == 0x1000)
        addr = first
        while addr < last:
            e = M.read(addr, 16)
            if e is None:
                n = [lo for lo in crs if lo > addr]
                if not n: break
                addr = n[0]; continue
            dec = bytes(x ^ y for x, y in zip(e[8:16], enc)); s16, fl = struct.unpack("<HB", dec[:3])
            if s16 == 0: break
            if fl & 1: out[s16 * 16] += 1; addrs.setdefault(s16 * 16, []).append(addr)
            if fl & 0x10:
                n = [lo for lo in crs if lo > addr]
                if not n: break
                addr = n[0]; continue
            addr += s16 * 16
    return out, addrs, M
a, _, _ = blocks(r"<BUILD>/v3r2_succ_b7_life/out/web_Release_s0005.dmp")
b, addrs, M = blocks(r"<BUILD>/v3r2_succ_b7_life/out/web_Release_s0020.dmp")
diff = {k: (b[k] - a[k]) for k in set(a) | set(b) if b[k] != a[k]}
top = sorted(diff.items(), key=lambda kv: -kv[0] * kv[1])[:15]
print("block size (bytes) : count delta : bytes delta (MiB)")
for k, v in top: print(f"{k:>10} : {v:+5} : {k*v/2**20:+7.2f}")
print("total busy delta MiB", round(sum(k * v for k, v in diff.items()) / 2**20, 2))
# peek at the content start of a few new-size blocks (printable ASCII only, for classification)
for k, v in top[:3]:
    for ad in addrs[k][-2:]:
        raw = M.read(ad + 16, 96) or b""
        print(hex(k), hex(ad), "".join(chr(c) if 32 <= c < 127 else "." for c in raw))
