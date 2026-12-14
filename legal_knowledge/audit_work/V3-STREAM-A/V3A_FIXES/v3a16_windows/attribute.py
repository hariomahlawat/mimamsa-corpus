import sys, re, collections
sys.path.insert(0, r"."); from mdregions import regions
MiB = 2**20
def gc_segments(txt):
    segs = []
    for m in re.finditer(r"^\s*[0-9a-f]{8,}\s+([0-9a-f]{8,})\s+[0-9a-f]{8,}\s+([0-9a-f]{8,})\s", open(txt).read(), re.M):
        segs.append((int(m.group(1), 16), int(m.group(2), 16)))
    return segs
for s in ("0005", "0020"):
    d = regions(rf"<BUILD>/v3r2_succ_b7_life/out/web_Release_s{s}.dmp")
    rs = d["regions"]; segs = gc_segments(rf"./eeheap_s{s}.txt")
    lo = min(a for a, _ in segs); hi = max(b for _, b in segs)
    # allocation (by AllocationBase) containing the GC segments = the GC reservation
    allocs = collections.defaultdict(lambda: [0, 0, None, None])  # committed, reserved, min, max
    for base, ab, sz, st, pr, ty in rs:
        if ty != 0x20000: continue
        a = allocs[ab]; a[2] = base if a[2] is None else min(a[2], base); a[3] = max(a[3] or 0, base + sz)
        if st == 0x1000: a[0] += sz
        elif st == 0x2000: a[1] += sz
    gc_alloc = [ab for ab, a in allocs.items() if a[2] <= lo < a[3]]
    in_segs = sum(e - b for b, e in segs)
    gcab = gc_alloc[0] if gc_alloc else None
    gc_commit = allocs[gcab][0] if gcab else 0
    other = sum(a[0] for ab, a in allocs.items() if ab != gcab)
    big = sorted(((a[0], ab) for ab, a in allocs.items() if ab != gcab), reverse=True)[:8]
    print(f"s{s}: GC reservation base {hex(gcab) if gcab else None}: committed {gc_commit/MiB:.1f} MiB; "
          f"eeheap segment committed {in_segs/MiB:.1f}; GC-reservation committed outside listed segments {(gc_commit-in_segs)/MiB:.1f}; "
          f"non-GC private committed {other/MiB:.1f} MiB in {len(allocs)-1} allocations")
    print("   largest non-GC private allocations (MiB):", [(hex(ab), round(c/MiB,1)) for c, ab in big])
