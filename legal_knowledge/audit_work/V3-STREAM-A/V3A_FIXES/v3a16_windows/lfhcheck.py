import struct, sys, collections
sys.path.insert(0, r".")
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    import heaphist as hh
for s in ("0005", "0020"):
    p = rf"<BUILD>/v3r2_succ_b7_life/out/web_Release_s{s}.dmp"
    cnt, addrs, M = hh.blocks(p)
    for size in (65552, 32784, 131104):
        sig = collections.Counter()
        for ad in addrs.get(size, []):
            u = M.read(ad + 16, 0x20)
            sig[hex(struct.unpack("<I", u[0x14:0x18])[0]) if u else None] += 1
        print(f"s{s} size {size}: {cnt[size]} blocks; user+0x14 signatures {sig.most_common(3)}")
