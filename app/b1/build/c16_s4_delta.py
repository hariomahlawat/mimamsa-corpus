"""C16 Stage 4, S4-01: site-side DELTA application in the integrated journeys (FIXTURE) and on the real sample
(REAL-SAMPLE, local only). Development keys and test data only; no HF access, nothing published.

    python -I app/b1/build/c16_s4_delta.py real-sample --base <290 S8/bundle> --delta-build <350 delta build root>
        --key <release-dev.key> --work <dir outside the repo> [--evidence <json>]

FIXTURE (J1, `c16_s3c_restore.py run --acceptance`): the driver builds G2 and G3 also as DELTAs (G2 on G1, G3 on the
FULL G2) and site A imports G2 and G3 FROM THE DELTAS (`import --prefer-delta`); every later journey phase (staging,
journal activation, prune, rollback, exclusions, the 45-route surface sweeps, backup and restore) then runs on
delta-applied generations. Each delta import is compared byte for byte with a FULL import of the same release on a
copy of the site taken just before (`import_compared`). The delta refusal matrix (`refusals`) runs beside the B01
refusal matrix and is asserted row by row in the C# journey.

A delta-staged generation equals the FULL-imported one in every file and in generation.json except its import
provenance: `sums_sha256` (the SHA256SUMS digest of the signed bundle actually imported) and the `delta` section.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parent))
for p in (REPO / "app" / "contract", REPO / "app" / "importer", REPO / "app" / "kbuild"):
    sys.path.insert(0, str(p))

import c16_s3_acceptance as acc  # noqa: E402  (variant-tree helpers, site setup)

PROVENANCE = ("sums_sha256", "delta")


def _rm(p: Path) -> None:
    from mimamsa_kbuild.fsutil import rmtree
    rmtree(Path(p))


def _tree(root: Path) -> dict[str, str]:
    if not root.exists():
        return {}
    return {p.relative_to(root).as_posix(): acc._sha(p) for p in sorted(root.rglob("*")) if p.is_file()}


def compare_generations(site_delta: Path, site_full: Path, release_id: str) -> dict:
    gd, gf = site_delta / "generations" / release_id, site_full / "generations" / release_id
    td, tf = _tree(gd), _tree(gf)
    td.pop("generation.json", None)
    tf.pop("generation.json", None)
    files = sorted(k for k in set(td) | set(tf) if td.get(k) != tf.get(k))
    jd = json.loads((gd / "generation.json").read_text(encoding="utf-8")) if (gd / "generation.json").is_file() else {}
    jf = json.loads((gf / "generation.json").read_text(encoding="utf-8")) if (gf / "generation.json").is_file() else {}
    keys = sorted(k for k in set(jd) | set(jf) if k not in PROVENANCE and jd.get(k) != jf.get(k))
    vault = _tree(site_delta / "vault") == _tree(site_full / "vault")
    idx = [(s / "C16_DECISION_INDEX.json").read_bytes() if (s / "C16_DECISION_INDEX.json").is_file() else None for s in (site_delta, site_full)]
    out = {"generation_files_compared": len(td), "differing_files": files[:20], "generation_json_differing_keys": keys,
           "provenance_fields": {k: k in jd for k in PROVENANCE}, "vault_identical": vault, "decision_index_identical": idx[0] == idx[1],
           "delta": jd.get("delta")}
    out["byte_identical_except_provenance"] = bool(td) and not files and not keys and vault and idx[0] == idx[1] and "delta" in jd
    return out


def import_one(bundle: Path, site: Path, trust: dict, *, stage_only: bool, base_bundle=None, delta_base="active") -> dict:
    import c16_cp1_slice as cp1
    from mimamsa_contract.restricted import register_from_bytes
    from mimamsa_contract.trust import parse_trust_list
    from mimamsa_importer import ImporterError, import_release
    reg = register_from_bytes(acc.REGISTER_PATH.read_bytes(), "config/restricted_material.json")
    t0 = time.perf_counter()
    try:
        r = import_release(bundle, site, trust_list=parse_trust_list(trust), mode="development", register=reg,
                           exclusions=cp1.exclusion_state(site), stage_only=stage_only, base_bundle=base_bundle, delta_base=delta_base)
        out = {"activated": r.activated, "staged": r.staged, "noop": r.noop, "release_id": r.release_id,
               "contract_errors": list(r.contract_errors), "refused": [str(x)[:300] for x in r.refused_reasons]}
    except ImporterError as exc:
        out = {"activated": False, "staged": False, "noop": False, "importer_error": str(exc)[:300], "contract_errors": [], "refused": []}
    out["ms"] = int((time.perf_counter() - t0) * 1000)
    return out


def import_compared(site: Path, releases: dict, name: str, stage_only: bool, work: Path) -> dict:
    """Import release `name` at `site` FROM ITS DELTA, and the FULL release on a copy of the site as it was just
    before; compare the two staged generations. ok only when the delta was applied and the generations match."""
    rel = releases[name]
    d = rel["delta"]
    trust = json.loads(Path(rel["trust"]).read_text(encoding="utf-8"))
    scratch = Path(tempfile.mkdtemp(prefix=f"s4-full-{name}-", dir=work))
    try:
        shutil.copytree(site, scratch / "site")
        full = import_one(Path(rel["bundle"]), scratch / "site", trust, stage_only=stage_only)
        dres = import_one(Path(d["bundle"]), site, trust, stage_only=stage_only, base_bundle=Path(releases[d["base"]]["bundle"]),
                          delta_base=d["policy"])
        cmp = compare_generations(site, scratch / "site", rel["release_id"])
    finally:
        _rm(scratch)
    ok = bool(dres["staged"] if stage_only else dres["activated"]) and bool(full["staged"] if stage_only else full["activated"]) \
        and cmp["byte_identical_except_provenance"]
    return {"ok": ok, "release_id": rel["release_id"], "staged": dres["staged"], "activated": dres["activated"],
            "refused": dres["refused"], "contract_errors": dres["contract_errors"], "applied_from_delta": True,
            "delta_base": d["base"], "delta_policy": d["policy"], "full_import_on_copy": {k: full[k] for k in ("staged", "activated", "refused")},
            "comparison": cmp, "ms": dres["ms"]}


# ------------------------------------------------------------------------------------------------ refusal matrix

def _edit_km(fn):
    def edit(tree: Path) -> None:
        km = json.loads((tree / "KNOWLEDGE_RELEASE.json").read_text(encoding="utf-8"))
        fn(km)
        acc._rewrite(tree / "KNOWLEDGE_RELEASE.json", json.dumps(km, indent=1, sort_keys=True, ensure_ascii=False).encode("utf-8"))
    return edit


def _forge_records(tree: Path) -> None:
    """A changed RECORDS file whose new hash is written into the (re-signed) delta manifest: the declared FULL-state
    digest no longer describes the state the site rebuilds."""
    p = tree / "data" / "documents.jsonl"
    acc._rewrite(p, p.read_bytes() + b"\n")
    sha, n = acc._sha(p), p.stat().st_size

    def fix(km):
        for c in km["components"]:
            for f in c["files"]:
                if f["path"] == "data/documents.jsonl":
                    f.update(sha256=sha, bytes=n)
    _edit_km(fix)(tree)


def refusals(releases: dict, key: Path, work: Path, level: str) -> dict:
    """Every DELTA refusal, each on a fresh site holding the base (G1 ACTIVE), the site state compared before/after."""
    g1, g2, g2d = releases["G1"], releases["G2"], releases["G2"]["delta"]
    trust = json.loads(Path(g2["trust"]).read_text(encoding="utf-8"))
    base, delta = Path(g1["bundle"]), Path(g2d["bundle"])
    rows = []

    def site_with_base(tag: str) -> Path:
        s = work / f"site-{tag}"
        _rm(s)
        s.mkdir(parents=True)
        acc._setup(s)
        r = import_one(base, s, trust, stage_only=False)
        if not r["activated"]:
            raise SystemExit(f"base import failed for {tag}: {r}")
        return s

    def row(vid, klass, what, expect, bundle, *, base_bundle=base, policy="active", site=None, mutate=None, resign=False, accept=False):
        tree = bundle
        if mutate is not None:
            tree = work / f"variant-{vid}"
            _rm(tree)
            acc._link_tree(bundle, tree)
            mutate(tree)
            if resign:
                acc._resign(tree, key)
        s = site or site_with_base(vid)
        before = (_tree(s), acc._state(s))
        r = import_one(tree, s, trust, stage_only=True, base_bundle=base_bundle, delta_base=policy)
        text = json.dumps(r, sort_keys=True)
        if accept:
            rows.append({"id": vid, "class": "baseline", "what": what, "refused": False, "accepted": bool(r["staged"]), "result": r,
                         "acceptance_level": level})
        else:
            hit = [c for c in expect if c in text]
            ok = not r["activated"] and not r["staged"] and not r["noop"] and bool(hit) and (_tree(s), acc._state(s)) == before
            rows.append({"id": vid, "class": klass, "what": what, "expected_any": expect, "matched": hit, "refused": ok,
                         "resigned": resign, "result": r, "acceptance_level": level})
        if mutate is not None:
            _rm(tree)
        _rm(s)

    row("delta_baseline", "baseline", "the signed G2 DELTA applied on a site whose ACTIVE release is its base G1", [], delta, accept=True)
    row("base_media_absent", "base", "the base release media are not supplied", ["C16_DELTA_BASE_NOT_RETAINED"], delta, base_bundle=None)
    fresh = work / "site-fresh"
    _rm(fresh)
    fresh.mkdir(parents=True)
    acc._setup(fresh)
    row("base_generation_not_retained", "base", "the site does not hold the base release (never imported, or pruned)",
        ["C16_DELTA_BASE_NOT_RETAINED"], delta, site=fresh)
    row("wrong_base_media", "base", "the FULL G2 release offered as the base media of a delta based on G1",
        ["C16_DELTA_BASE_MISMATCH", "C16_DELTA_BASE_NOT_FULL"], delta, base_bundle=Path(g2["bundle"]))
    row("base_manifest_sha256_mismatch", "base", "base_manifest_sha256 that is not the manifest the site holds (delta RE-SIGNED)",
        ["C16_DELTA_BASE_MISMATCH"], delta, mutate=_edit_km(lambda km: km["base"].update(base_manifest_sha256="0" * 64)), resign=True)
    s2 = work / "site-not-active"
    _rm(s2)
    s2.mkdir(parents=True)
    acc._setup(s2)
    import_one(base, s2, trust, stage_only=False)
    import_one(Path(g2["bundle"]), s2, trust, stage_only=True)    # G2 retained (staged), G1 still ACTIVE
    row("base_not_active", "base", "the G3 delta's base (G2) is retained on the site but is not the ACTIVE release",
        ["C16_DELTA_BASE_NOT_ACTIVE"], Path(releases["G3"]["delta"]["bundle"]), base_bundle=Path(g2["bundle"]), site=s2)
    row("tampered_delta", "tampered", "one byte flipped in a shipped original (SHA256SUMS still signed over the old bytes)",
        ["CHECKSUM_MISMATCH"], delta, mutate=lambda t: acc._flip(acc._first(t, "originals")))
    row("tampered_delta_signature", "tampered", "one byte flipped in the delta's SHA256SUMS.sig", ["SIGNATURE_INVALID"], delta,
        mutate=lambda t: acc._flip(t / "SHA256SUMS.sig"))
    row("forged_full_state_digest", "tampered", "a shipped RECORDS file changed and its hash written into the RE-SIGNED delta manifest",
        ["KR_RESULT_DIGEST"], delta, mutate=_forge_records, resign=True)
    row("tampered_text_resigned", "tampered", "one byte flipped in the shipped derivative text, bundle RE-SIGNED: the signed component inventory refuses it",
        ["KR_INVENTORY"], delta, mutate=lambda t: acc._flip(acc._first(t, "text")), resign=True)
    # replay and downgrade
    s3 = work / "site-replay"
    _rm(s3)
    s3.mkdir(parents=True)
    acc._setup(s3)
    import_one(base, s3, trust, stage_only=False)
    first = import_one(delta, s3, trust, stage_only=False, base_bundle=base)
    again = import_one(delta, s3, trust, stage_only=False, base_bundle=base)
    rows.append({"id": "replay_same_delta", "class": "stale", "what": "the identical signed delta offered again after it was applied: a no-op",
                 "refused": bool(first["activated"]) and bool(again["noop"]) and not again["activated"], "result": again, "acceptance_level": level})
    _rm(s3)
    s4 = work / "site-downgrade"
    _rm(s4)
    s4.mkdir(parents=True)
    acc._setup(s4)
    import_one(base, s4, trust, stage_only=False)
    g3 = import_one(Path(releases["G3"]["bundle"]), s4, trust, stage_only=False)
    row("downgrade_older_delta", "stale", "the G2 delta (sequence 2) offered after G3 (sequence 3) is active",
        ["DOWNGRADE_OR_REPLAY"], delta, site=s4, policy="retained")
    rows[-1]["setup"] = {"g3_activated": g3["activated"]}
    # withdrawals stay enforced: a copy withdrawn before the delta is materialised and marked, never served
    s5 = work / "site-withdrawn"
    _rm(s5)
    s5.mkdir(parents=True)
    acc._setup(s5)
    import_one(base, s5, trust, stage_only=False)
    rows.append(_withdrawn_row(s5, base, delta, trust, level))
    _rm(s5)
    bad = [r["id"] for r in rows if r["class"] != "baseline" and not r["refused"]] + \
          [r["id"] for r in rows if r["class"] == "baseline" and not r.get("accepted")]
    return {"acceptance_level": level, "rows": rows, "all_refused": not bad, "failures": bad}


def _withdrawn_row(site: Path, base: Path, delta: Path, trust: dict, level: str) -> dict:
    import c16_cp1_slice as cp1
    from mimamsa_importer import active_generation, servable
    docs = lambda b: [json.loads(x)["doc_id"] for x in (b / "data" / "documents.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]  # noqa: E731
    g1 = active_generation(site)
    added = next(d for d in docs(delta) if d not in set(docs(base)))
    carried = sorted(set(g1["servable"]["documents"]) & set(docs(delta)))[0]
    cp1.append_exclusion(site, 2, [added, carried])
    r = import_one(delta, site, trust, stage_only=False, base_bundle=base)
    gen = active_generation(site) or {}
    st = cp1.exclusion_state(site)
    lx = set((gen.get("locally_excluded") or {}).get("documents", []))
    served = set(gen.get("servable", {}).get("documents", []))
    ok = bool(r["activated"]) and {added, carried} <= lx and not ({added, carried} & served) and \
        not servable(site, "documents", added, exclusions=st) and not servable(site, "documents", carried, exclusions=st)
    return {"id": "delta_resurrects_withdrawn_copy", "class": "withdrawal",
            "what": "copies withdrawn before the delta (one the delta adds, one carried from the base): materialised and MARKED locally_excluded, never servable",
            "refused": ok, "result": dict(r, locally_excluded=sorted(lx & {added, carried}), served=sorted(served & {added, carried})),
            "acceptance_level": level}


# ------------------------------------------------------------------------------------------------ real sample

def _peak_import(bundle: Path, site: Path, trust: Path, base=None, stage=False) -> dict:
    """Stage-only import in a child process (its own memory), the S3-A way: the child's peak working set."""
    import subprocess
    code = r"""
import json, sys, time
sys.path[:0] = [sys.argv[1] + '/app/importer', sys.argv[1] + '/app/contract']
import psutil
from mimamsa_contract.restricted import load_register
from mimamsa_contract.trust import parse_trust_list
from mimamsa_importer import configure_site, import_release
if not __import__('pathlib').Path(sys.argv[4]).exists():
    configure_site(sys.argv[4], exclusion_channel='none')
t = time.perf_counter()
base = sys.argv[5] if sys.argv[5] != '-' else None
r = import_release(sys.argv[2], sys.argv[4], trust_list=parse_trust_list(json.loads(open(sys.argv[3], encoding='utf-8').read())),
                   mode='development', register=load_register(sys.argv[1] + '/config/restricted_material.json'),
                   stage_only=sys.argv[6] == '1', base_bundle=base)
m = psutil.Process().memory_info()
print(json.dumps({'staged': r.staged, 'activated': r.activated, 'refused': r.refused_reasons[:3], 'contract_errors': r.contract_errors,
                  'verified': {k: len(v) for k, v in r.verified.items()}, 'import_seconds': round(time.perf_counter() - t, 1),
                  'peak_working_set_bytes': m.peak_wset}))
"""
    p = subprocess.run([sys.executable, "-I", "-c", code, str(REPO), str(bundle), str(trust), str(site), str(base or "-"), "1" if stage else "0"],
                       capture_output=True, text=True, creationflags=getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0))
    if p.returncode != 0:
        return {"error": p.stderr[-1500:]}
    return json.loads(p.stdout.strip().splitlines()[-1])


def _real_refusals(base: Path, delta: Path, full: Path, trust: dict, key: Path, work: Path, level: str = "REAL-SAMPLE") -> dict:
    """The delta refusals on the real data: one site holding the real 290 as ACTIVE, the site state compared before and
    after each refused import."""
    s = work / "site-refusals"
    s.mkdir(parents=True)
    acc._setup(s)
    b = import_one(base, s, trust, stage_only=False)
    rows = []

    def row(vid, expect, bundle, base_bundle, mutate=None, resign=False):
        tree = bundle
        if mutate is not None:
            tree = work / f"variant-{vid}"
            acc._link_tree(bundle, tree)
            mutate(tree)
            if resign:
                acc._resign(tree, key)
        before = (_tree(s), acc._state(s))
        r = import_one(tree, s, trust, stage_only=True, base_bundle=base_bundle)
        hit = [c for c in expect if c in json.dumps(r, sort_keys=True)]
        rows.append({"id": vid, "expected_any": expect, "matched": hit, "contract_errors": r["contract_errors"],
                     "refused": not r["staged"] and not r["activated"] and bool(hit) and (_tree(s), acc._state(s)) == before,
                     "acceptance_level": level})
        if mutate is not None:
            _rm(tree)
    row("base_media_absent", ["C16_DELTA_BASE_NOT_RETAINED"], delta, None)
    row("wrong_base_media_full_350", ["C16_DELTA_BASE_MISMATCH", "C16_DELTA_BASE_NOT_FULL"], delta, full)
    row("base_manifest_sha256_mismatch", ["C16_DELTA_BASE_MISMATCH"], delta, base,
        mutate=_edit_km(lambda km: km["base"].update(base_manifest_sha256="0" * 64)), resign=True)
    row("tampered_original", ["CHECKSUM_MISMATCH"], delta, base, mutate=lambda t: acc._flip(acc._first(t, "originals")))
    row("forged_full_state_digest", ["KR_RESULT_DIGEST"], delta, base, mutate=_forge_records, resign=True)
    _rm(s)
    return {"base_import_activated": bool(b["activated"]), "rows": rows, "all_refused": all(r["refused"] for r in rows)}


def cmd_real_sample(a) -> int:
    """REAL-SAMPLE: the real 290 FULL release active at a scratch site, the real 350 DELTA applied there; a second
    scratch site imports the FULL 350 state (the build's S7 full state, development-signed on a scratch copy exactly as
    S9 does) on the same 290 base; the two staged 350 generations are compared byte for byte."""
    from mimamsa_kbuild.devkeys import load_dev_key
    from mimamsa_kbuild.release import SIG, SUMS
    work = Path(a.work).resolve()
    if REPO in work.parents:
        raise SystemExit("--work must be outside the repository")
    _rm(work)
    work.mkdir(parents=True)
    build = Path(a.delta_build)
    delta = build / "S8" / "bundle"
    trust = build / "S8" / "dev-trust" / "trust_list.json"
    full = work / "full-350"
    acc._link_tree(build / "S7" / "full", full)
    sk, _ = load_dev_key(Path(a.key))
    (full / SIG).write_bytes(sk.sign((full / SUMS).read_bytes()))
    rid = json.loads((delta / "RELEASE.json").read_text(encoding="utf-8"))["release_id"]
    out = {"acceptance_level": a.level or "REAL-SAMPLE: the real 290 -> 350 DELTA (S3-A specs, development-signed), local host only; not full-corpus",
           "release_id": rid}
    sd, sf = work / "site-delta", work / "site-full"
    out["base_import_delta_site"] = _peak_import(Path(a.base), sd, trust)
    out["delta_import"] = _peak_import(delta, sd, trust, base=Path(a.base), stage=True)
    out["base_import_full_site"] = _peak_import(Path(a.base), sf, trust)
    out["full_import"] = _peak_import(full, sf, trust, stage=True)
    cmp = compare_generations(sd, sf, rid)
    out["comparison"] = cmp
    _rm(sd)
    _rm(sf)
    out["refusals"] = _real_refusals(Path(a.base), delta, full, json.loads(trust.read_text(encoding="utf-8")), Path(a.key), work,
                                    (a.level or "REAL-SAMPLE").split(":")[0])
    if not a.keep:
        _rm(work)
    out["ok"] = cmp["byte_identical_except_provenance"] and bool(out["delta_import"].get("staged")) and out["refusals"]["all_refused"]
    text = json.dumps(out, indent=1, sort_keys=True)
    if a.evidence:
        Path(a.evidence).write_text(text.replace(str(work), "<work>").replace(str(work).replace("\\", "\\\\"), "<work>") + "\n", encoding="utf-8")
    print(text)
    return 0 if out["ok"] else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("real-sample")
    r.add_argument("--base", required=True)
    r.add_argument("--delta-build", required=True)
    r.add_argument("--key", required=True)
    r.add_argument("--work", required=True)
    r.add_argument("--evidence")
    r.add_argument("--keep", action="store_true")
    r.add_argument("--level", help="evidence level label (default: the REAL-SAMPLE 290 -> 350 label)")
    a = ap.parse_args(argv)
    return cmd_real_sample(a)


if __name__ == "__main__":
    sys.exit(main())
