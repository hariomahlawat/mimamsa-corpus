"""Read-only NT heap walk of a full minidump: per heap, busy vs free bytes across segments (x64, Win10 layout)."""
import struct, sys, collections, bisect
sys.path.insert(0, r"."); from mdregions import regions; from heapid import mem64
MiB = 2**20
class Mem:
    def __init__(s, p):
        s.p = p; s.m = sorted(mem64(p)); s.starts = [a for a, _, _ in s.m]; s.f = open(p, "rb")
    def read(s, addr, n):
        i = bisect.bisect_right(s.starts, addr) - 1
        if i < 0: return None
        st, sz, off = s.m[i]
        if not (st <= addr and addr + n <= st + sz): return None
        s.f.seek(off + addr - st); return s.f.read(n)
def walk(p):
    M = Mem(p); d = regions(p)
    segs = sorted({a for b, a, sz, st, pr, ty in d["regions"] if ty == 0x20000 and st == 0x1000})
    commit = collections.Counter()
    for b, a, sz, st, pr, ty in d["regions"]:
        if ty == 0x20000 and st == 0x1000: commit[a] += sz
    heaps = collections.defaultdict(lambda: {"segments": 0, "committed": 0, "busy": 0, "free": 0, "busy_n": 0, "bad": 0})
    for ab in segs:
        h = M.read(ab, 0x60)
        if not h or struct.unpack("<I", h[0x10:0x14])[0] != 0xFFEEFFEE: continue
        heap, = struct.unpack("<Q", h[0x28:0x30]); first, last = struct.unpack("<QQ", h[0x40:0x50])
        hh = M.read(heap, 0x90)
        if not hh: continue
        enc = hh[0x88:0x90]  # _HEAP.Encoding bytes 8..15 (Encoding at +0x80)
        H = heaps[heap]; H["segments"] += 1; H["committed"] += commit[ab]
        addr = first; steps = 0
        crs = sorted((b, b + sz) for b, a, sz, st, pr, ty in d["regions"] if a == ab and st == 0x1000)
        while addr < last and steps < 5_000_000:
            steps += 1
            e = M.read(addr, 16)
            if e is None:
                nxt = [lo for lo, hi in crs if lo > addr]
                if not nxt: break
                addr = nxt[0]; continue
            dec = bytes(x ^ y for x, y in zip(e[8:16], enc))
            size16, flags = struct.unpack("<HB", dec[0:3])
            if size16 == 0: H["bad"] += 1; break
            n = size16 * 16
            if flags & 1: H["busy"] += n; H["busy_n"] += 1
            else: H["free"] += n
            if flags & 0x10:  # last entry before an uncommitted range
                nxt = [lo for lo, hi in crs if lo > addr]
                if not nxt: break
                addr = nxt[0]; continue
            addr += n
    return heaps
if __name__ == "__main__":
    res = {}
    for s in ("0005", "0020"):
        res[s] = walk(rf"<BUILD>/v3r2_succ_b7_life/out/web_Release_s{s}.dmp")
    keys = sorted(set(res["0005"]) | set(res["0020"]), key=lambda k: -(res["0020"].get(k, {}).get("committed", 0)))
    print("heap            seg  committed(5->20)   busy(5->20)       free(5->20)     busy_blocks(5->20) bad")
    for k in keys:
        a = res["0005"].get(k, {}); b = res["0020"].get(k, {})
        f = lambda x, y: f"{x.get(y,0)/MiB:7.2f}->{b.get(y,0)/MiB:7.2f}" if False else None
        print(f"{hex(k)} {b.get('segments',0):3} {a.get('committed',0)/MiB:7.2f}->{b.get('committed',0)/MiB:7.2f} "
              f"{a.get('busy',0)/MiB:7.2f}->{b.get('busy',0)/MiB:7.2f} {a.get('free',0)/MiB:7.2f}->{b.get('free',0)/MiB:7.2f} "
              f"{a.get('busy_n',0):8}->{b.get('busy_n',0):8} {a.get('bad',0)}/{b.get('bad',0)}")
