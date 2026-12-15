"""C16 Stage 3 integrated acceptance: the release REFUSAL MATRIX (step 11) for the B01 importer, and the REAL-SAMPLE driver.

Used by the S3-C restore driver (`c16_s3c_restore.py run --acceptance`, FIXTURE level, CI Linux and Windows) and run
locally against the real 290 build (REAL-SAMPLE level; never in CI, never in git):

    python -I app/b1/build/c16_s3_acceptance.py refusals --bundle <S8/bundle> --trust <trust_list.json> --key <dev key file>
        --work <dir outside the repo> [--older <older bundle>] [--level FIXTURE|REAL-SAMPLE] [--out <json>]
    python -I app/b1/build/c16_s3_acceptance.py real-sample --build <kbuild build dir> --key <dev key file> --work <dir>
        [--configuration Release] [--evidence <json>]
    python -I app/b1/build/c16_s3_acceptance.py mkr1-ops --base-build <FULL build dir> --delta-build <DELTA build dir>
        --key <dev key file> --work <dir> [--configuration Release] [--evidence <json>] [--level <label>]

Every variant is made in a fresh directory under --work. Files are HARD-LINKED from the bundle (no copy of the corpus)
and a file that a variant changes is first UNLINKED and then written anew, so the source bundle is never modified
(a write never goes through a link). A variant that must be validly signed for its refusal to be about the property
under test (wrong contract major, a missing component, a tampered file re-signed) is re-signed with the DEVELOPMENT key
that signed the build; that key is a development seed outside the repository and is never printed.

Each variant is imported by the real B01 importer (development mode, the bundle's development trust list, the repo's
restricted-material register) into its own fresh site, and must be refused with the expected code before anything is
written (no generation directory, no ACTIVE pointer, no vault object).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parent))
for p in (REPO / "app" / "contract", REPO / "app" / "importer", REPO / "app" / "kbuild"):
    sys.path.insert(0, str(p))

REGISTER_PATH = REPO / "config" / "restricted_material.json"


# ------------------------------------------------------------------------------------------------ variant trees

def _link_tree(src: Path, dst: Path) -> None:
    """dst mirrors src by hard links (falls back to a copy across volumes). Never writes through a link."""
    for root, _dirs, files in os.walk(src):
        rel = Path(root).relative_to(src)
        (dst / rel).mkdir(parents=True, exist_ok=True)
        for f in files:
            s, d = Path(root) / f, dst / rel / f
            try:
                os.link(s, d)
            except OSError:
                shutil.copy2(s, d)


def _rewrite(path: Path, data: bytes) -> None:
    """Replace a (possibly hard-linked) file with new bytes WITHOUT touching the link target."""
    path.unlink()
    path.write_bytes(data)


def _flip(path: Path, at: float = 0.5) -> None:
    b = bytearray(path.read_bytes())
    i = min(len(b) - 1, max(0, int(len(b) * at)))
    b[i] ^= 0x01
    _rewrite(path, bytes(b))


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _resign(tree: Path, key: Path) -> None:
    """Make the tree's manifests consistent again and sign them with the build's DEVELOPMENT key: RELEASE.json file
    entries follow the bytes on disk (entries of deleted files dropped), SHA256SUMS is regenerated, the signature is new."""
    from mimamsa_kbuild.devkeys import load_dev_key
    from mimamsa_kbuild.release import SIG, SUMS, sums_bytes
    rel = json.loads((tree / "RELEASE.json").read_text(encoding="utf-8"))
    files = []
    for f in rel.get("files", []):
        p = tree / f["path"]
        if not p.is_file():
            continue
        files.append(dict(f, sha256=_sha(p), bytes=p.stat().st_size))
    rel["files"] = files
    _rewrite(tree / "RELEASE.json", json.dumps(rel, indent=1, sort_keys=True).encode())
    sums = sums_bytes(tree)
    _rewrite(tree / SUMS, sums)
    sk, _pub = load_dev_key(key)
    _rewrite(tree / SIG, sk.sign(sums))


def _first(tree: Path, prefix: str) -> Path:
    c = sorted(p for p in (tree / prefix).rglob("*") if p.is_file())
    if not c:
        raise SystemExit(f"variant needs a file under {prefix}")
    return c[0]


def _drop_component(tree: Path, kind: str) -> None:
    km = json.loads((tree / "KNOWLEDGE_RELEASE.json").read_text(encoding="utf-8"))
    comp = next(c for c in km["components"] if c["kind"] == kind)
    km["components"] = [c for c in km["components"] if c["kind"] != kind]
    for f in comp.get("files", []):
        (tree / f["path"]).unlink(missing_ok=True)
    _rewrite(tree / "KNOWLEDGE_RELEASE.json", json.dumps(km, indent=1, sort_keys=True).encode())


def _json_edit(tree: Path, name: str, fn) -> None:
    o = json.loads((tree / name).read_text(encoding="utf-8"))
    fn(o)
    _rewrite(tree / name, json.dumps(o, indent=1, sort_keys=True).encode())


# (id, class, what, mutate(tree), resign, expected refusal codes: any one must appear)
VARIANTS = [
    ("tampered_original", "tampered", "one byte flipped in an original (SHA256SUMS still signed over the old bytes)",
     lambda t: _flip(_first(t, "originals")), False, ["CHECKSUM_MISMATCH"]),
    ("tampered_original_resigned", "tampered", "one byte flipped in an original and the bundle RE-SIGNED: the record's source-copy hash still refuses it",
     lambda t: _flip(_first(t, "originals")), True, ["claimed original not present", "MANIFEST", "CHECKSUM"]),
    ("tampered_text", "tampered", "one byte flipped in a derivative text",
     lambda t: _flip(_first(t, "text")), False, ["CHECKSUM_MISMATCH"]),
    ("tampered_text_resigned", "tampered", "one byte flipped in a derivative text and the bundle RE-SIGNED: the signed component inventory (TEXT_DERIVATIVES) refuses it",
     lambda t: _flip(_first(t, "text")), True, ["KR_INVENTORY"]),
    ("tampered_component", "tampered", "one byte flipped in a shipped component (lexical index search.sqlite)",
     lambda t: _flip(t / "accelerators" / "search-index" / "search.sqlite"), False, ["CHECKSUM_MISMATCH"]),
    ("tampered_component_resigned", "tampered", "one byte flipped in the lexical index and the bundle RE-SIGNED: the signed component inventory refuses it",
     lambda t: _flip(t / "accelerators" / "search-index" / "search.sqlite"), True, ["KR_INVENTORY"]),
    ("tampered_signature", "tampered", "one byte flipped in SHA256SUMS.sig",
     lambda t: _flip(t / "SHA256SUMS.sig"), False, ["SIGNATURE_INVALID"]),
    ("tampered_sums_not_resigned", "tampered", "SHA256SUMS rewritten to match a changed original, not re-signed",
     lambda t: _sums_only(t), False, ["SIGNATURE_INVALID"]),
    ("incomplete_missing_file", "incomplete", "one derivative text deleted",
     lambda t: _first(t, "text").unlink(), False, ["MISSING_FILE"]),
    ("incomplete_missing_component", "incomplete", "the TEXT_STORE component (manifest entry and files) removed, bundle RE-SIGNED",
     lambda t: _drop_component(t, "TEXT_STORE"), True, ["KR_"]),
    ("incompatible_contract_major", "incompatible", "RELEASE.json compatibility.contract_major = 2, bundle RE-SIGNED",
     lambda t: _json_edit(t, "RELEASE.json", lambda o: o["compatibility"].__setitem__("contract_major", 2)), True, ["INCOMPATIBLE_CONTRACT"]),
]


def _sums_only(t: Path) -> None:
    from mimamsa_kbuild.release import SUMS, sums_bytes
    _flip(_first(t, "originals"))
    _rewrite(t / SUMS, sums_bytes(t))


# ------------------------------------------------------------------------------------------------ importing

def _setup(site: Path) -> None:
    import c16_cp1_slice as cp1
    from mimamsa_importer import configure_site
    configure_site(site, exclusion_channel="signed")
    (site / "trust").mkdir(parents=True, exist_ok=True)
    (site / "trust" / "TRUST_LIST.json").write_text(json.dumps(cp1.register_trust_list(), sort_keys=True), encoding="utf-8")
    cp1.append_exclusion(site, 1, [])


def _import(bundle: Path, site: Path, trust: dict, stage_only: bool = False) -> dict:
    import c16_cp1_slice as cp1
    from mimamsa_contract.restricted import register_from_bytes
    from mimamsa_contract.trust import parse_trust_list
    from mimamsa_importer import ImporterError, import_release
    reg = register_from_bytes(REGISTER_PATH.read_bytes(), "config/restricted_material.json")
    t0 = time.perf_counter()
    try:
        r = import_release(bundle, site, trust_list=parse_trust_list(trust), mode="development", register=reg,
                           exclusions=cp1.exclusion_state(site), stage_only=stage_only)
        out = {"activated": r.activated, "staged": r.staged, "noop": r.noop, "release_id": r.release_id,
               "contract_errors": list(r.contract_errors), "refused": [str(x)[:300] for x in r.refused_reasons],
               "c16_codes": sorted({str(c) for c in (r.c16 or {}).get("codes", [])}) if isinstance(r.c16, dict) else []}
    except ImporterError as exc:
        out = {"activated": False, "staged": False, "noop": False, "importer_error": str(exc)[:300], "contract_errors": [], "refused": []}
    out["ms"] = int((time.perf_counter() - t0) * 1000)
    return out


def _state(site: Path) -> tuple[frozenset, frozenset]:
    gens = site / "generations"
    vault = site / "vault"
    return (frozenset(p.name for p in gens.iterdir()) if gens.is_dir() else frozenset(),
            frozenset(p.relative_to(vault).as_posix() for p in vault.rglob("*") if p.is_file()) if vault.is_dir() else frozenset())

def refusals(bundle: Path, trust_path: Path, key: Path, work: Path, older: Path | None, level: str) -> dict:
    trust = json.loads(trust_path.read_text(encoding="utf-8"))
    rows = []
    for vid, klass, what, mutate, resign, expect in VARIANTS:
        d = work / f"variant-{vid}"
        site = work / f"site-{vid}"
        for x in (d, site):
            if x.exists():
                shutil.rmtree(x, onerror=_writable)
        _link_tree(bundle, d)
        mutate(d)
        if resign:
            _resign(d, key)
        site.mkdir(parents=True)
        _setup(site)
        before = _state(site)
        r = _import(d, site, trust)
        text = json.dumps(r, sort_keys=True)
        hit = [c for c in expect if c in text]
        ok = not r["activated"] and not r["staged"] and not r["noop"] and bool(hit) and \
            not (site / "ACTIVE").exists() and _state(site) == before
        rows.append({"id": vid, "class": klass, "what": what, "resigned": resign, "expected_any": expect, "matched": hit,
                     "refused": ok, "result": r, "acceptance_level": level})
        shutil.rmtree(d, onerror=_writable)
        shutil.rmtree(site, onerror=_writable)
    # ---- stale: an older release after a newer one, the same release again, a new release id at an equal sequence
    site = work / "site-stale"
    if site.exists():
        shutil.rmtree(site, onerror=_writable)
    site.mkdir(parents=True)
    _setup(site)
    first = _import(bundle, site, trust)
    rows.append({"id": "stale_baseline_import", "class": "baseline", "what": "the release itself imports and activates on a fresh site",
                 "refused": False, "accepted": bool(first["activated"]), "result": first, "acceptance_level": level})
    again = _import(bundle, site, trust)
    gen_files = sorted(p.name for p in (site / "generations").iterdir())
    rows.append({"id": "stale_replay_same_release", "class": "stale",
                 "what": "the identical signed release offered again: a no-op, nothing rewritten (on a journal-managed site a stage-only re-import is refused: see the journey)",
                 "refused": bool(again["noop"]) and not again["activated"] and gen_files == sorted(p.name for p in (site / "generations").iterdir()),
                 "result": again, "acceptance_level": level})
    eq = work / "variant-stale-equal-seq"
    if eq.exists():
        shutil.rmtree(eq, onerror=_writable)
    _link_tree(bundle, eq)
    _json_edit(eq, "RELEASE.json", lambda o: o.__setitem__("release_id", o["release_id"] + "-replay"))
    _resign(eq, key)
    rep = _import(eq, site, trust)
    rows.append({"id": "stale_equal_sequence_new_release_id", "class": "stale",
                 "what": "a validly re-signed release with a new release id at the SAME release_sequence as the active one",
                 "expected_any": ["DOWNGRADE_OR_REPLAY"], "refused": "DOWNGRADE_OR_REPLAY" in json.dumps(rep) and not rep["activated"],
                 "result": rep, "acceptance_level": level})
    shutil.rmtree(eq, onerror=_writable)
    if older is not None:
        old = _import(older, site, trust)
        rows.append({"id": "stale_older_release", "class": "stale", "what": "an older signed release (lower release_sequence) after a newer one is active",
                     "expected_any": ["DOWNGRADE_OR_REPLAY"], "refused": "DOWNGRADE_OR_REPLAY" in json.dumps(old) and not old["activated"],
                     "result": old, "acceptance_level": level})
    shutil.rmtree(site, onerror=_writable)
    bad = [r["id"] for r in rows if r["class"] != "baseline" and not r["refused"]] + \
          [r["id"] for r in rows if r["class"] == "baseline" and not r.get("accepted")]
    return {"acceptance_level": level, "rows": rows, "all_refused": not bad, "failures": bad}


def _writable(fn, path, _exc):
    os.chmod(path, 0o700)
    fn(path)


def cmd_refusals(a) -> int:
    work = Path(a.work).resolve()
    if REPO in work.parents or work == REPO:
        raise SystemExit("--work must be outside the repository")
    work.mkdir(parents=True, exist_ok=True)
    res = refusals(Path(a.bundle), Path(a.trust), Path(a.key), work, Path(a.older) if a.older else None, a.level)
    text = json.dumps(res, indent=1, sort_keys=True)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(text.replace(str(work), "<work>").replace(str(work).replace("\\", "\\\\"), "<work>") + "\n", encoding="utf-8")
    print(json.dumps({"all_refused": res["all_refused"], "failures": res["failures"], "rows": len(res["rows"])}))
    return 0 if res["all_refused"] else 2


# ------------------------------------------------------------------------------------------------ REAL-SAMPLE

def cmd_real_sample(a) -> int:
    """Import, stage and serve the real 290 build on an isolated site through the C# acceptance journey's REAL-SAMPLE
    test (S3AcceptanceRealSample), after the importer refusal matrix on the same bundle. Local only."""
    work = Path(a.work).resolve()
    if REPO in work.parents or work == REPO:
        raise SystemExit("--work must be outside the repository")
    work.mkdir(parents=True, exist_ok=True)
    for k in ("MIMAMSA_TEST_DB", "MIMAMSA_PG_BIN"):
        if not os.environ.get(k):
            raise SystemExit(f"{k} is required")
    from fixture_miml import FixtureMimlRefused, refuse_fixture_overrides
    try:
        refuse_fixture_overrides("real-sample")
    except FixtureMimlRefused as exc:
        raise SystemExit(str(exc))
    build = Path(a.build).resolve()
    bundle, trust = build / "S8" / "bundle", build / "S8" / "dev-trust" / "trust_list.json"
    t0 = time.perf_counter()
    ref = refusals(bundle, trust, Path(a.key), work / "refusals", None, (a.level or "REAL-SAMPLE").split(":")[0]) if not a.skip_refusals else None
    ref_ms = int((time.perf_counter() - t0) * 1000)
    verify = json.loads((build / "S9" / "VERIFY.json").read_text(encoding="utf-8"))
    rel = json.loads((bundle / "RELEASE.json").read_text(encoding="utf-8"))
    ctx = {"work": str(work), "results": str(work / "real-sample-results.json"), "python": sys.executable,
           "driver": str(Path(__file__).resolve().parent / "c16_s3c_restore.py"), "register": str(REGISTER_PATH),
           "contracts": str(REPO / "app" / "contract" / "fixtures" / "c16" / "v2_1" / "component_contracts"),
           "releases": {"R": {"release_id": rel["release_id"], "release_sequence": rel["release_sequence"], "bundle": str(bundle), "trust": str(trust),
                             "expected_activation": verify.get("expected_activation")}}}
    level = a.level or "REAL-SAMPLE: the real 290-document kbuild build (development-signed, S3-A), local host only; not full-corpus"
    ctx["acceptance_level"] = level
    (work / "context.json").write_text(json.dumps(ctx, indent=1, sort_keys=True), encoding="utf-8")
    env = dict(os.environ, MIMAMSA_S3ACC_REAL_CONTEXT=str(work / "context.json"))
    cmd = ["dotnet", "test", str(REPO / "app" / "b1" / "tests" / "Mimamsa.Tests"), "-c", a.configuration, "--no-build", "-nologo",
           "--filter", "FullyQualifiedName~S3cRestoreJourneyTests.S3AcceptanceRealSample", "--logger", "console;verbosity=normal"]
    t1 = time.perf_counter()
    p = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=7200)
    (work / "real-sample-journey.log").write_text(p.stdout + p.stderr, encoding="utf-8")
    journey_ms = int((time.perf_counter() - t1) * 1000)
    res = json.loads(Path(ctx["results"]).read_text(encoding="utf-8")) if Path(ctx["results"]).is_file() else {}
    ev = {"acceptance_level": level,
          "release": {k: ctx["releases"]["R"][k] for k in ("release_id", "release_sequence")},
          "refusals": ref, "timings_ms": {"refusal_matrix": ref_ms, "journey_process": journey_ms}, "journey": res,
          "journey_exit_code": p.returncode}
    text = json.dumps(ev, indent=1, sort_keys=True)
    (work / "real-sample-evidence.json").write_text(text, encoding="utf-8")
    if a.evidence:
        Path(a.evidence).parent.mkdir(parents=True, exist_ok=True)
        clean = text
        for s in (str(work), str(build), str(REPO)):
            clean = clean.replace(s.replace("\\", "\\\\"), "<path>").replace(s, "<path>")
        Path(a.evidence).write_text(clean + "\n", encoding="utf-8")
    ok = p.returncode == 0 and (ref is None or ref["all_refused"])
    print(json.dumps({"ok": ok, "refusals_all_refused": None if ref is None else ref["all_refused"], "journey_exit": p.returncode,
                      "checks": len(res.get("checks", {}))}))
    if p.returncode != 0:
        print(p.stdout[-6000:])
    return 0 if ok else 2


# ------------------------------------------------------------------------------------------------ MKR-1 operations

def _release_entry(build: Path) -> dict:
    bundle, trust = build / "S8" / "bundle", build / "S8" / "dev-trust" / "trust_list.json"
    rel = json.loads((bundle / "RELEASE.json").read_text(encoding="utf-8"))
    verify = build / "S9" / "VERIFY.json"
    expected = json.loads(verify.read_text(encoding="utf-8")).get("expected_activation") if verify.is_file() else None
    return {"release_id": rel["release_id"], "release_sequence": rel["release_sequence"], "bundle": str(bundle), "trust": str(trust),
            "expected_activation": expected}


def cmd_mkr1_ops(a) -> int:
    """C16 MKR-1: release activation/switching, DELTA application, backup, restore, withdrawal and rollback measured at
    FULL-CORPUS scale on an ISOLATED development install, through the C# journey S3cRestoreJourneyTests.Mkr1ScaleOperations.
    B = the FULL base build, D = the DELTA build on B (its S8/bundle IS the delta bundle; no FULL D bundle is needed).
    Local only; disposable c16s3c_* databases and roles; development keys; nothing published."""
    work = Path(a.work).resolve()
    if REPO in work.parents or work == REPO:
        raise SystemExit("--work must be outside the repository")
    work.mkdir(parents=True, exist_ok=True)
    for k in ("MIMAMSA_TEST_DB", "MIMAMSA_PG_BIN"):
        if not os.environ.get(k):
            raise SystemExit(f"{k} is required")
    if not Path(a.key).is_file():
        raise SystemExit("--key must name the development release key file")
    base_build, delta_build = Path(a.base_build).resolve(), Path(a.delta_build).resolve()
    b, d = _release_entry(base_build), _release_entry(delta_build)
    dk = json.loads((Path(d["bundle"]) / "KNOWLEDGE_RELEASE.json").read_text(encoding="utf-8")) \
        if (Path(d["bundle"]) / "KNOWLEDGE_RELEASE.json").is_file() else {}
    base_id = (dk.get("base") or {}).get("base_release_id")
    if base_id != b["release_id"]:
        raise SystemExit(f"--delta-build is not a DELTA on --base-build (base_release_id {base_id!r})")
    d["delta"] = {"bundle": d["bundle"], "base": "B", "policy": "active"}
    level = a.level or "FULL-CORPUS: MKR-1 operations (activation/switch, DELTA, backup, restore, withdrawal, rollback) on an isolated development install; development-signed; not the owner's offline host"
    ctx = {"work": str(work), "results": str(work / "mkr1-ops-results.json"), "python": sys.executable,
           "driver": str(Path(__file__).resolve().parent / "c16_s3c_restore.py"), "register": str(REGISTER_PATH),
           "contracts": str(REPO / "app" / "contract" / "fixtures" / "c16" / "v2_1" / "component_contracts"),
           "releases": {"B": b, "D": d}, "acceptance_level": level}
    (work / "context.json").write_text(json.dumps(ctx, indent=1, sort_keys=True), encoding="utf-8")
    env = dict(os.environ, MIMAMSA_MKR1_OPS_CONTEXT=str(work / "context.json"))
    cmd = ["dotnet", "test", str(REPO / "app" / "b1" / "tests" / "Mimamsa.Tests"), "-c", a.configuration, "--no-build", "-nologo",
           "--filter", "FullyQualifiedName~S3cRestoreJourneyTests.Mkr1ScaleOperations", "--logger", "console;verbosity=normal"]
    t1 = time.perf_counter()
    try:
        p = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=4 * 3600)
        rc, out = p.returncode, p.stdout + p.stderr
    except subprocess.TimeoutExpired as exc:
        rc, out = -1, f"journey timed out after {exc.timeout} s\n" + ((exc.stdout or b"").decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else (exc.stdout or ""))
    (work / "mkr1-ops-journey.log").write_text(out, encoding="utf-8")
    journey_ms = int((time.perf_counter() - t1) * 1000)
    res = json.loads(Path(ctx["results"]).read_text(encoding="utf-8")) if Path(ctx["results"]).is_file() else {}
    ev = {"acceptance_level": level,
          "releases": {k: {x: v[x] for x in ("release_id", "release_sequence", "expected_activation")} for k, v in ctx["releases"].items()},
          "delta": {"base": "B", "policy": "active", "applied_without_comparison_copy": True},
          "timings_ms": {"journey_process": journey_ms}, "journey": res, "journey_exit_code": rc}
    text = json.dumps(ev, indent=1, sort_keys=True)
    (work / "mkr1-ops-evidence.json").write_text(text, encoding="utf-8")
    if a.evidence:
        Path(a.evidence).parent.mkdir(parents=True, exist_ok=True)
        clean = text
        for s in (str(work), str(base_build), str(delta_build), str(REPO)):
            clean = clean.replace(s.replace("\\", "\\\\"), "<path>").replace(s, "<path>")
        Path(a.evidence).write_text(clean + "\n", encoding="utf-8")
    ok = rc == 0
    print(json.dumps({"ok": ok, "journey_exit": rc, "checks": len(res.get("checks", {}))}))
    if not ok:
        print(out[-6000:])
    return 0 if ok else 2


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("refusals")
    r.add_argument("--bundle", required=True)
    r.add_argument("--trust", required=True)
    r.add_argument("--key", required=True)
    r.add_argument("--work", required=True)
    r.add_argument("--older")
    r.add_argument("--level", default="FIXTURE", choices=["FIXTURE", "SYNTHETIC", "REAL-SAMPLE", "FULL-CORPUS"])
    r.add_argument("--out")
    s = sub.add_parser("real-sample")
    s.add_argument("--build", required=True)
    s.add_argument("--key", required=True)
    s.add_argument("--work", required=True)
    s.add_argument("--configuration", default="Release")
    s.add_argument("--evidence")
    s.add_argument("--skip-refusals", action="store_true")
    s.add_argument("--level", help="evidence level label, e.g. FULL-CORPUS (default: the REAL-SAMPLE 290 label)")
    m = sub.add_parser("mkr1-ops", help="C16 MKR-1: full-corpus activation/DELTA/backup/restore/withdrawal/rollback journey")
    m.add_argument("--base-build", required=True, help="kbuild build dir of the FULL base release B")
    m.add_argument("--delta-build", required=True, help="kbuild build dir of the DELTA release D on B")
    m.add_argument("--key", required=True, help="development release key file (checked to exist; never printed)")
    m.add_argument("--work", required=True)
    m.add_argument("--configuration", default="Release")
    m.add_argument("--evidence")
    m.add_argument("--level", help="evidence level label (default: FULL-CORPUS)")
    a = ap.parse_args(argv)
    if a.cmd == "mkr1-ops":
        return cmd_mkr1_ops(a)
    return cmd_refusals(a) if a.cmd == "refusals" else cmd_real_sample(a)


if __name__ == "__main__":
    sys.exit(main())
