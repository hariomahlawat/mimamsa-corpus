"""Deterministic steps of the extraction and validation pipeline for one stage. Model steps (extract, review) are run by agents between these.

  python -I run_stage.py bundle <stage>      build the private bundle and the committable manifest
  python -I run_stage.py merge  <stage>      verify both extracts, pair and merge, verify the merge, write agreement record
  python -I run_stage.py finish <stage>      detect duplicates and contradictions, sanitise, write the public stage folder

Paths: corpus E:/Mimamsa-Data/v3-fable/corpus/data (read-only); private store E:/Mimamsa-Data/v3-fable/mml/derived; public folder M_manual/stage_<stage>/.
Timings of every step are appended to the private store file knowledge/<stage>/TIMINGS.jsonl so workload can be reported.
"""
import json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
CORPUS = os.environ.get("MIMAMSA_CORPUS", "E:/Mimamsa-Data/v3-fable/corpus/data")
PRIV = os.environ.get("MIMAMSA_PRIVATE", "E:/Mimamsa-Data/v3-fable/mml/derived")
UNITS = os.path.join(PRIV, "units")
ST = json.load(open(os.path.join(HERE, "stages.json"), encoding="utf-8"))["stages"]


def run(args, log, step, ok=(0,)):
    t = time.time()
    r = subprocess.run([sys.executable, "-I"] + args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    print(r.stdout.strip()[-300:] if 1 in ok else r.stdout.strip()[-1500:]); print(r.stderr.strip()[-1500:], file=sys.stderr)
    with open(log, "a", encoding="utf-8") as f:
        f.write(json.dumps({"step": step, "seconds": round(time.time() - t, 1), "rc": r.returncode, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}) + "\n")
    if r.returncode not in ok:
        sys.exit(r.returncode)


def main():
    cmd, stage = sys.argv[1], sys.argv[2]
    s = ST[stage]
    kd = os.path.join(PRIV, "knowledge", stage); os.makedirs(kd, exist_ok=True)
    pub = os.path.join(HERE, "..", "stage_" + stage); os.makedirs(pub, exist_ok=True)
    log = os.path.join(kd, "TIMINGS.jsonl")
    L = lambda n: os.path.join(HERE, n)
    K = lambda n: os.path.join(kd, n)
    P = lambda n: os.path.join(pub, n)
    if cmd == "bundle":
        run([L("build_stage_bundle.py"), "--corpus", CORPUS, "--units", UNITS, "--stage", s["title"], "--part1", *s["part1"], "--rules", *s["rules"],
             "--sections", *s["sections"], "--other", *s["other"], "--out", K("source_bundle.private.md"), "--manifest", P("BUNDLE_MANIFEST.json")], log, "bundle")
        m = json.load(open(P("BUNDLE_MANIFEST.json"), encoding="utf-8")); m["missing_sources_declared"] = s["missing_sources"]
        json.dump(m, open(P("BUNDLE_MANIFEST.json"), "w", encoding="utf-8", newline="\n"), indent=1)
    elif cmd == "merge":
        for x in "AB":
            run([L("verify_candidates.py"), "--corpus", CORPUS, "--units", UNITS, "--candidates", K(f"extract_{x}.private.json"), "--out", K(f"extract_{x}.verification.private.json")], log, f"verify_{x}", ok=(0, 1))
        run([L("merge_extracts.py"), "--a", K("extract_A.private.json"), "--b", K("extract_B.private.json"), "--va", K("extract_A.verification.private.json"),
             "--vb", K("extract_B.verification.private.json"), "--prefix", s["prefix"], "--stage", s["title"], "--out", K("candidates.private.json"), "--report", P("EXTRACTOR_AGREEMENT.json")], log, "merge")
        run([L("verify_candidates.py"), "--corpus", CORPUS, "--units", UNITS, "--candidates", K("candidates.private.json"), "--out", P("VERIFICATION.json")], log, "verify_merged", ok=(0, 1))
    elif cmd == "finish":
        run([L("verify_candidates.py"), "--corpus", CORPUS, "--units", UNITS, "--candidates", K("candidates.private.json"), "--out", P("VERIFICATION.json")], log, "verify_final", ok=(0, 1))
        run([L("detect_duplicates.py"), "--candidates", K("candidates.private.json"), "--private-out", K("DUPLICATES.private.json"), "--public-out", P("DUPLICATES_AND_CONFLICTS.json")], log, "duplicates")
        run([L("sanitise_candidates.py"), "--private", K("candidates.private.json"), "--public", P("candidates.json")], log, "sanitise")
    else:
        sys.exit("unknown command")


if __name__ == "__main__":
    main()
