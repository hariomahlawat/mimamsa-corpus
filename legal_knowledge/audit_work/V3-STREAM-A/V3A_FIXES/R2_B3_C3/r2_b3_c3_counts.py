"""R2-B3/C3 step 4: 12-word classification counts on the replacement tree, before and after the rebuilt fingerprints.
PRIVATE computation, counts only: no Manual wording, no fingerprint value and no matched text is printed or written.

Population: the 159 rows of the C4 r3 register (V3-C4/C4_REFERRAL_REGISTER_eb33cf5b_CLASSIFIED_r3.csv), read at the replacement
revision (default 305d045b) with `git show` from this repository. Classification: each 12-word run keeps its C4 r3 rule
(R1/R1A -> VERIFIED, R2 -> MANUAL_DERIVED, R2s/R3/R4/N1 -> UNRESOLVED), recomputed exactly as c4_classify_r3.py does from
the private run sets (runs2, runs3_nonotes, runs4_acq in <store>/c4review). Nothing is reclassified here.

  * BEFORE = the preserved 2026-12-09 fingerprints (`fingerprints.2026-12-09-r2.json`, the set r3 used);
  * AFTER  = the rebuilt, pinned fingerprints, loaded through miml_index_pin.verify (fails closed if not pin-verified).

The BEFORE spans of a file are matched to its r3 runs by order. For a file changed between eb33cf5b and the replacement
revision, the C4 remediation removed only R2 runs, so its BEFORE spans are matched to the r3 runs with rule R2 removed; if the
count still differs the file is reported UNMAPPED (all its matches counted UNRESOLVED, the conservative class). An AFTER match
is attributed to the BEFORE span that contains its position (the AFTER fingerprints are the BEFORE ones minus shingles that also
occur in D02/D04/D06, so every AFTER match lies inside a BEFORE span; a match outside one is counted and reported).
Match counting follows the scanner: one per hit whose start line differs from the previous hit's, attributed to the first span
containing it (as c4_classify_r3.py does); run and row counts attribute each hit to the span it started or extended.

    python -I -B r2_b3_c3_counts.py --store <store> [--rev 305d045b] --out <json>
"""
import argparse, collections, csv, hashlib, json, re, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[4]
sys.path.insert(0, str(REPO / "tools/legal_audit"))
import miml_index_pin  # noqa: E402

REG = REPO / "legal_knowledge/audit_work/V3-C4/C4_REFERRAL_REGISTER_eb33cf5b_CLASSIFIED_r3.csv"
WORD = re.compile(r"[a-z0-9]+")
COMM = {"NOTES_COMMENTARY", "PART_I_COMMENTARY"}
CAT = {"R1A": "V", "R1": "V", "R2": "M", "R2s": "U", "R3": "U", "R4": "U", "N1": "U"}
NAME = {"V": "VERIFIED", "U": "UNRESOLVED", "M": "MANUAL_DERIVED"}


def rule_r1(r):
    cov, k = r["fuzzy_token_coverage"], r["manual_kind"]
    if cov >= 0.90:
        return "R1"
    if k in COMM:
        return ("R2" if r["run_words"] >= 12 else "R2s") if cov < 0.60 else "R3"
    return "R4"


def r3_runs(store):
    d = Path(store) / "c4review"
    A, B, C = (json.loads((d / f).read_text(encoding="utf-8")) for f in ("runs2.json", "runs3_nonotes.json", "runs4_acq.json"))
    runs = collections.defaultdict(list)
    for x, y, z in zip(A, B, C):
        assert (x["path"], x["file_line"]) == (y["path"], y["file_line"]) == (z["path"], z["file_line"])
        r1 = rule_r1(x)
        lost = r1 == "R1" and y["fuzzy_token_coverage"] < 0.90
        notes72 = r1 == "R1" and x["manual_kind"] == "NOTES_COMMENTARY" and x["fuzzy_best_doc"] == "text/rules-army-rules-1954.txt"
        r2 = "N1" if (lost or notes72) else r1
        r3 = "R1A" if (r2 == "R4" and z["fuzzy_token_coverage"] >= 0.90) else r2
        runs[x["path"]].append(r3)
    return runs


def matcher(d, digest):
    key, n = bytes.fromhex(d["key_hex"]), int(d["n"])
    fps = set(d["fingerprints"])
    return n, lambda ws: hashlib.blake2b(" ".join(ws).encode("utf-8"), digest_size=digest, key=key).hexdigest() in fps


def positions(toks, n, hit):
    return [i for i in range(len(toks) - n + 1) if hit(toks[i:i + n])]


def spans_of(pos, n):
    sp = []
    for p in pos:
        if sp and p <= sp[-1][1] - n + 1:
            sp[-1][1] = p + n
        else:
            sp.append([p, p + n])
    return sp


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", required=True)
    ap.add_argument("--rev", default="305d045b")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    old = json.loads((Path(a.store) / "fingerprints.2026-12-09-r2.json").read_text(encoding="utf-8"))
    v = miml_index_pin.verify(a.store, "fingerprints")  # AFTER must be the pinned, verified artefact
    new = v["parsed"]
    assert int(old["n"]) == int(new["n"]) == 12
    n, hit_old = matcher(old, 12)
    _, hit_new = matcher(new, 12)
    runs = r3_runs(a.store)
    rows = list(csv.DictReader(REG.open(encoding="utf-8")))
    changed = set(subprocess.run(["git", "-C", str(REPO), "diff", "--name-only", "eb33cf5b", a.rev, "--"] + [r["path"] for r in rows],
                                 capture_output=True, text=True, check=True).stdout.split())
    res = {"rev": a.rev, "pin_verified_after": True, "rows": len(rows), "unmapped_files": 0, "after_outside_before_span": 0}
    tot = {"before": collections.Counter(), "after": collections.Counter()}
    runs_cnt = {"before": collections.Counter(), "after": collections.Counter()}
    rowcls = {"before": collections.Counter(), "after": collections.Counter()}
    moved, moved_paths, dropped, dropped_files = collections.Counter(), [], collections.Counter(), set()
    for r in rows:
        path = r["path"]
        g = subprocess.run(["git", "-C", str(REPO), "show", f"{a.rev}:{path}"], capture_output=True)
        if g.returncode:
            rowcls["before"]["FILE_ABSENT"] += 1
            rowcls["after"]["FILE_ABSENT"] += 1
            continue
        toks, lines = [], []
        for ln, line in enumerate(g.stdout.decode("utf-8", errors="replace").splitlines(), 1):
            for w in WORD.findall(line.lower()):
                toks.append(w)
                lines.append(ln)
        pb, pa = positions(toks, n, hit_old), positions(toks, n, hit_new)
        sb = spans_of(pb, n)
        rr = runs.get(path, [])
        if path in changed:
            rr = [x for x in rr if x != "R2"]
        cats = [CAT[x] for x in rr] if len(rr) == len(sb) else None
        if cats is None:
            res["unmapped_files"] += 1
            cats = ["U"] * len(sb)
        owner, k0 = {}, -1   # the BEFORE span each position started or extended (spans can overlap without merging)
        for p in pb:
            if k0 < 0 or p > sb[k0][1] - n + 1:
                k0 += 1
            owner[p] = k0
        left, alive_by = collections.Counter(), {}
        for tag, pos in (("before", pb), ("after", pa)):
            last, alive = -1, set()
            for p in pos:
                if p not in owner:
                    res["after_outside_before_span"] += 1
                    continue
                alive.add(owner[p])
                # match attribution as in c4_classify_r3: the first span containing the position
                si = next(i for i, (s, e) in enumerate(sb) if s <= p < e)
                if lines[p] != last:
                    last = lines[p]
                    tot[tag][cats[si]] += 1
            for si in alive:
                runs_cnt[tag][cats[si]] += 1
            c = collections.Counter(cats[i] for i in alive)
            k = "M" if c["M"] else "U" if c["U"] else "V" if c["V"] else "NONE"
            rowcls[tag][NAME.get(k, "NO_12WORD_MATCH")] += 1
            left[tag] = k
            alive_by[tag] = alive
        for si in alive_by["before"] - alive_by["after"]:
            dropped[rr[si] if len(rr) == len(sb) else "UNMAPPED"] += 1
            dropped_files.add(path)
        if left["before"] != left["after"]:
            moved[f"{NAME.get(left['before'], 'NO_12WORD_MATCH')} -> {NAME.get(left['after'], 'NO_12WORD_MATCH')}"] += 1
            moved_paths.append(path)
    nm = lambda c: {NAME.get(k, k): v for k, v in sorted(c.items())}
    res.update({"matches_12word": {t: {"total": sum(tot[t].values()), "by_class": nm(tot[t])} for t in tot},
                "runs_12word": {t: {"total": sum(runs_cnt[t].values()), "by_class": nm(runs_cnt[t])} for t in runs_cnt},
                "rows_by_file_class": {t: dict(sorted(rowcls[t].items())) for t in rowcls},
                "rows_moved": dict(moved), "rows_moved_paths": sorted(moved_paths),
                "runs_dropped_by_r3_rule": dict(sorted(dropped.items())), "files_with_dropped_runs": len(dropped_files)})
    Path(a.out).write_text(json.dumps(res, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(res, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
