"""Contract 2.2 step 6: prepare a work site for ProductServingQualificationTests, and compare its replies with the evaluated candidate's.

  prepare  --site SITE --generation GID --product DIR --settings SETTINGS.json --questions Q.json [Q2.json] --work DIR [--swap-questions 12]
           DIR (product) holds register.json, profile.json with its tables, and meaning.mvs, already cut to the library.
           The work site is hard-linked to SITE (same volume): nothing is copied and SITE is not changed.
           Leave --product out for a library that already carries these parts: they are then checked and served exactly as the
           package brought them, and nothing is added. There is no swap, because no library without the parts is there to swap to.
  compare  --work DIR --reference DIR        reply for reply: <reference>/<question id>.json from the development instance

What differs on every call or names the generation (ids, times, the evidence pack reference) is ignored; everything else must be equal."""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path

OWN = ("Mimamsa:Quotation:", "Mimamsa:Research:Agent:Profile", "Mimamsa:Research:Agent:Meaning:Vectors", "Mimamsa:Site", "Mimamsa:Text:", "Mimamsa:Search:IndexDir")
PARTS = {"QUOTATION_REGISTER", "RESEARCH_PROFILE", "PROVISION_MEANING_PACK"}
VOLATILE = {"response_id", "timings_ms", "pack"}   # pack: names the generation it was issued on


def link_tree(src: Path, dst: Path):
    for d, _, files in os.walk(src):
        to = dst / Path(d).relative_to(src)
        to.mkdir(parents=True, exist_ok=True)
        for f in files:
            os.link(Path(d) / f, to / f)


def prepare(a):
    work = a.work.resolve()
    if work.exists():
        raise SystemExit("--work exists")
    listed = json.loads((a.site / "generations" / a.generation / "KNOWLEDGE_RELEASE.json").read_text(encoding="utf-8"))["components"]
    carried = {c["kind"] for c in listed} & PARTS
    if carried != (set() if a.product else PARTS):
        raise SystemExit("--product is for a library without the parts, and only for one; this library carries: " + (", ".join(sorted(carried)) or "none"))
    site, full = work / "site", a.generation + ("-product" if a.product else "")
    (site / "generations").mkdir(parents=True)
    for name in ("vault",):
        link_tree(a.site / name, site / name)
    for f in a.site.iterdir():
        if f.is_file() and f.suffix != ".lock":
            (site / f.name).write_bytes(f.read_bytes())
    for gid in {a.generation, full}:
        link_tree(a.site / "generations" / a.generation, site / "generations" / gid)
    (site / "ACTIVE").write_text(full, encoding="utf-8")
    settings = json.loads(a.settings.read_text(encoding="utf-8"))
    questions = {k: v for q in a.questions for k, v in json.loads(q.read_text(encoding="utf-8")).items()}
    ctx = {"site": str(site), "work": str(work), "plain": a.generation if a.product else None, "full": full, "product": str(a.product.resolve()) if a.product else None, "out": str(work / "replies"),
           "results": str(work / "results.json"), "model": settings["Mimamsa:Research:Agent:Meaning:ModelDir"], "model_sha256": settings["Mimamsa:Research:Agent:Meaning:ModelSha256"],
           "settings": {k: v for k, v in settings.items() if not k.startswith(OWN)}, "questions": questions, "swap_questions": a.swap_questions if a.product else 0,
           "diagnostic_serve_unverified_vectors": a.diagnostic_serve_unverified_vectors}
    if a.reference_questions:
        ctx["reference_settings"] = {**settings, "Mimamsa:Research:Agent:Profile": str(a.profile.resolve()), "Mimamsa:Research:Agent:ProfileSha256": hashlib.sha256(a.profile.read_bytes()).hexdigest()}
        ctx["reference_questions"] = json.loads(a.reference_questions.read_text(encoding="utf-8"))
    (work / "context.json").write_text(json.dumps(ctx, ensure_ascii=False, indent=1), encoding="utf-8")
    print(work / "context.json")


def strip(x):
    if isinstance(x, dict):
        return {k: strip(v) for k, v in x.items() if k not in VOLATILE}
    return [strip(v) for v in x] if isinstance(x, list) else x


def differences(one: Path, other: Path) -> dict:
    c, ids = collections.Counter(), collections.defaultdict(list)
    for f in sorted(one.glob("*.json")):
        c["questions"] += 1
        if not (other / f.name).exists():
            c["not in the other set"] += 1
            continue
        a, b = (strip(json.loads(p.read_text(encoding="utf-8"))) for p in (f, other / f.name))
        keys = [k for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]
        c["equal"] += not keys
        for k in keys:
            c["differs: " + k] += 1
            ids[k].append(f.stem)
    return {**c, "which": {k: v[:12] for k, v in ids.items()}}


def compare(a):
    r = a.work / "replies"
    out = {"release files against the evaluated candidate": differences(r / "full", a.reference)}
    if (r / "reference").exists():
        out["the development instance asked now, against the release files"] = differences(r / "reference", r / "full")
    if (r / "plain").exists():
        out["after the swap away"] = differences(r / "plain", r / "full")
        out["after the swap back"] = differences(r / "full_again", r / "full")
    print(json.dumps(out, indent=1))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(required=True)
    p = sub.add_parser("prepare")
    for n in ("site", "settings", "work"):
        p.add_argument("--" + n, type=Path, required=True)
    p.add_argument("--product", type=Path, help="leave out for a library that carries its own parts")
    p.add_argument("--generation", required=True)
    p.add_argument("--questions", type=Path, nargs="+", required=True)
    p.add_argument("--swap-questions", type=int, default=12)
    p.add_argument("--reference-questions", type=Path, help="also ask these of the development instance --settings describes, started with --profile")
    p.add_argument("--profile", type=Path)
    p.add_argument("--diagnostic-serve-unverified-vectors", action="store_true", help="test the loading path with vectors that fail their check; recorded in the results")
    p.set_defaults(run=prepare)
    c = sub.add_parser("compare")
    c.add_argument("--work", type=Path, required=True)
    c.add_argument("--reference", type=Path, required=True)
    c.set_defaults(run=compare)
    a = ap.parse_args()
    a.run(a)


if __name__ == "__main__":
    main()
