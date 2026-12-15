"""R2 gate integration (owner instruction 2026-12-10): bind the MIML comparison index to the corpus being built, and
run the release gate early.

Why: the S8 MIML release gate failed on the mkr2c tree with 115 findings, none of them Manual residue: the public
comparison inventory was pinned to an older corpus revision than the release corpus, and nothing in the build checked
that before a two-hour build reached S8. This module adds three checks, none of which replaces or relaxes the S8 gate:

* Manifest binding (S0, before S1): the canonical corpus revision, the eligibility register revisions
  (``miml_public_eligibility.load_basis``), and the AUTHENTICATED comparison index (both private manifests verified
  against the pin by ``miml_index_pin.verify``, exactly as the gate verifies them: manifest, pin file and public
  inventory hashes) are written to S0/MIML_BINDING.json, an S0 output, so the stage-manifest chain carries it. A spec
  may pin the binding (tool ``mimamsa_kbuild.miml_binding``, config_sha256 = binding_sha256); a mismatch refuses at S0.
  S4 and S9 refuse if the gate ran on other pins (drift).
* Reconciliation (consumer, start of S2): C4's reconcile tool needs the content-addressed corpus cache that S1 fills,
  so it runs as the first step of S2, the first offline stage, before any conversion and long before the expensive
  stages. It compares the bound public inventory with the bound corpus revision; FAIL or UNVERIFIED (or anything this
  consumer cannot prove, including a report that disagrees with the S0 binding) refuses the build with
  BUILD_PUBLIC_INVENTORY_NOT_RECONCILED and the counts. The report and its hash are S2 outputs.
* Early pre-check: the same gate (same library call, same pins, same thresholds) over S4/tree, which holds every
  release unit except the accelerators and the release manifests; S7 proves the coverage (every unit S8 will scan is
  byte-identical, same path, to a pre-checked unit, or is on the declared S8-only list).

The reconcile tool is called through its CLI only (``python -I <tool> --corpus-revision <40hex> --repo <repo> --cache
<dir> --out <json>``, MIMAMSA_MIML_STORE in the environment). Records hold paths, counts, doc ids and hashes only: never words.
"""
from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from mimamsa_contract.c16 import canonical

from . import REPO
from .errors import BuildRefused
from .fixture_mirror import CP1_REPO
from .fsutil import sha256_bytes, sha256_file
from .real_corpus import plan_pin

BINDING_FILE = "MIML_BINDING.json"                 # S0 output
RECONCILE_FILE = "MIML_PUBLIC_RECONCILE.json"      # S2 output: the reconcile tool's report, as written
PRECHECK_FILE = "MIML_PRECHECK.json"               # S4 output (beside tree/, never shipped)
COVERAGE_FILE = "MIML_PRECHECK_COVERAGE.json"      # S7 output (beside release/, never shipped)
BINDING_FORMAT = "mimamsa-kbuild-miml-binding/3"
BINDING_TOOL = "mimamsa_kbuild.miml_binding"       # spec pin: inputs.tools[].config_sha256 = binding_sha256

RECONCILE_TOOL_REL = "tools/legal_audit/miml_public_reconcile.py"   # C4's tool (claude/v3-r2-b3-miml-index)
RECONCILE_TOOL_ENV = "MIMAMSA_MIML_RECONCILE_TOOL"  # DEVELOPMENT-only override (tests), recorded like the pin override
RECONCILE_KIND = "miml_public_reconcile"
# C4's report (c9ec86d0): PASS only when these are all empty; counts are integers or {reason: integer}
FAILING = ("missing", "stale", "obsolete", "restricted_in_inventory", "unresolved")
# reviewed informational counts (C4: allowed): totals, correctly excluded restricted documents, ineligible-by-rule
# admissions and out-of-scope inventory rows. ANY other non-zero count fails a PASS (fail closed).
INFORMATIONAL = ("corpus_texts", "eligible", "inventory_rows", "inventory_corpus_text_docs", "not_in_scope",
                 "restricted", "ineligible", "decided_without_text")
# C4 G4 (6da80fa6): documents decided ineligible / unresolved / restricted without reading their text. Informational
# only if every one of them is also listed in one of these buckets (checked below), so it can never hide an eligible doc.
DECIDED_WITHOUT_TEXT = "decided_without_text"
RECONCILE_RECORD = "MIML_RECONCILE.json"           # S2 output: the consumer's accepted-PASS record
ELIGIBILITY_REL = "tools/legal_audit/miml_public_eligibility.py"   # C4's shared module: load_basis(repo)
ELIGIBILITY_ENV = "MIMAMSA_MIML_ELIGIBILITY_MODULE"  # DEVELOPMENT-only override (tests' stub)
RECONCILE_EXIT = {"PASS": 0, "FAIL": 1, "UNVERIFIED": 2}
RECONCILE_TIMEOUT = 1800
NOT_RECONCILED = "BUILD_PUBLIC_INVENTORY_NOT_RECONCILED"
HEX40 = re.compile(r"\A[0-9a-f]{40}\Z")
HEX64 = re.compile(r"\A[0-9a-f]{64}\Z")

# Units the S8 gate scans that the S4 pre-check cannot see, because they are produced after S4. Each is still scanned
# by the mandatory S8 gate; S7 refuses any other unit that is not byte-identical to a pre-checked one.
S8_ONLY = (
    ("accelerators/*", "S6 accelerators (text store, lexical index, knowledge and graph rows) built from the reference "
                       "site after S5; their text derives from the pre-checked text/ units but not byte for byte"),
    ("KNOWLEDGE_RELEASE.json", "S7 release manifest (hashes, counts, component descriptors)"),
    ("SHA256SUMS", "S7 checksum list"),
    ("CHANGES.json", "S7 DELTA change list (doc ids and hashes)"),
    ("RELEASE.json", "S7 DELTA v1 release manifest (a FULL build ships the S4 copy, which is pre-checked)"),
)


def _refuse(code, msg, stage, details=None):
    raise BuildRefused(code, msg, stage, details)


def _gate_modules():
    tools = str(REPO / "tools" / "legal_audit")
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import miml_index_pin as P
    import miml_release_gate as gate
    return P, gate


# ===================================================================================== corpus revision

def canonical_corpus(spec: dict, plan: dict | None) -> tuple[str, str, str]:
    """(repo id, revision, source). The fetch plan's canonical repo@revision when the spec pins a plan (real corpus);
    otherwise the single pinned HF input (fixture builds). Anything else is ambiguous and refuses (fail closed)."""
    if plan is not None:
        c = plan.get("canonical") or {}
        repo, rev, src = c.get("repo"), c.get("revision"), "FETCH_PLAN_CANONICAL"
    else:
        hf = spec["inputs"]["hf"]
        if len(hf) != 1:
            _refuse("BUILD_MIML_BINDING_UNVERIFIED", "no fetch plan and not exactly one pinned HF input: the canonical corpus "
                                                     "revision is ambiguous", "S0")
        repo, rev, src = hf[0]["repo"], hf[0]["revision"], "SPEC_SINGLE_HF_INPUT"
    if not isinstance(rev, str) or not HEX40.fullmatch(rev) or not isinstance(repo, str) or not repo:
        _refuse("BUILD_MIML_BINDING_UNVERIFIED", "the canonical corpus repo@revision is not a repo id and a 40-hex commit", "S0")
    return repo, rev, src


# ===================================================================================== authenticated comparison index

PIN_OVERRIDE_REAL_SOURCE = "BUILD_MIML_PIN_OVERRIDE_REAL_SOURCE"
ENV_CHANGED = "BUILD_MIML_ENV_CHANGED"

# ------------------------------------------------------------------ one environment snapshot (corrective P2 4.1)
# A build invocation captures the process environment once (cli.build -> capture_environment). Every MIML override
# decision (pin, reconcile tool, eligibility module, store) is taken from that snapshot, a real-source child gets the
# snapshot with every synthetic MIML override scrubbed (child_environment), and an in-process consumer that reads the
# live environment (the gate's own pin resolution) first proves the live values still equal the snapshot
# (environment_unchanged). Without a snapshot (direct calls in tests) each consumer takes its own snapshot at entry.
ENV_SNAPSHOT: dict | None = None


def capture_environment() -> dict:
    global ENV_SNAPSHOT
    ENV_SNAPSHOT = dict(os.environ)
    return ENV_SNAPSHOT


def release_environment() -> None:
    global ENV_SNAPSHOT
    ENV_SNAPSHOT = None


def _environ():
    return ENV_SNAPSHOT if ENV_SNAPSHOT is not None else os.environ


def override_envs() -> tuple[str, ...]:
    P, _ = _gate_modules()
    return (P.PIN_ENV, RECONCILE_TOOL_ENV, ELIGIBILITY_ENV)


def environment_unchanged(sid: str) -> None:
    """Refuse (ENV_CHANGED, names only) when a MIML override or the store variable differs from the build snapshot."""
    if ENV_SNAPSHOT is None:
        return
    _, gate = _gate_modules()
    changed = [k for k in (*override_envs(), gate.miml_store.STORE_ENV) if os.environ.get(k) != ENV_SNAPSHOT.get(k)]
    if changed:
        _refuse(ENV_CHANGED, "a MIML override or store variable changed after the build captured its environment", sid,
                [{"code": ENV_CHANGED, "variable": k} for k in changed])


def child_environment(env, fixture: bool) -> dict:
    """The environment for a MIML tool child, from one snapshot. A CP-1 fixture-mirror build keeps it as is (its
    overrides were admitted and are recorded); a real-source child never sees a synthetic override: every MIML override
    is removed, except one the in-process TEST_SEAM names with the same path (synthetic real-layout tests only; no CLI
    flag, environment variable or spec reaches the seam)."""
    child = dict(env)
    if fixture:
        return child
    for k in override_envs():
        v, seam = child.pop(k, None), (TEST_SEAM or {}).get(k)
        if v and seam and _same_path(seam, v):
            child[k] = v
    return child


def _same_path(a: str, b: str) -> bool:
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def pin_override_refusal(spec: dict, sid: str, fixture: bool | None = None, environ=None) -> None:
    """The MIMAMSA_MIML_PIN override (a synthetic pin for tests) is refused for a non-DEVELOPMENT release
    (BUILD_MIML_PIN_OVERRIDE) and, whatever the signing mode, for any build whose corpus source is not the CP-1 fixture
    mirror (BUILD_MIML_PIN_OVERRIDE_REAL_SOURCE): a real Stage 1 build is itself DEVELOPMENT-signed, so the signing
    mode alone cannot keep it on the committed pin. The one exception is the in-process TEST_SEAM naming the same pin
    file (synthetic real-layout tests; no CLI flag, environment variable or spec reaches it). `fixture` is the
    caller's full classification (S0: fixture_source with the plan and HF cache; later stages: the S0 binding and the
    HF cache); None classifies from the spec alone (a real spec pins a fetch plan and is never a fixture)."""
    P, _ = _gate_modules()
    env = (_environ() if environ is None else environ).get(P.PIN_ENV)
    if not env:
        return
    if spec["release"]["signing_mode"] != "DEVELOPMENT":
        _refuse("BUILD_MIML_PIN_OVERRIDE", f"{P.PIN_ENV} is not accepted for a non-development release", sid)
    if fixture is None:
        fixture = fixture_source(spec, None, None)
    if fixture:
        return
    seam = (TEST_SEAM or {}).get(P.PIN_ENV)
    if seam and _same_path(seam, env):
        return
    _refuse(PIN_OVERRIDE_REAL_SOURCE, f"{P.PIN_ENV} is accepted only for a CP-1 fixture-mirror build; this build has a real "
                                      f"pinned corpus source (unset it to use the committed pin)", sid,
            [{"code": PIN_OVERRIDE_REAL_SOURCE, "override": P.PIN_ENV}])


def authenticated_index(spec: dict, sid: str = "S0", fixture: bool | None = None) -> dict:
    """Both private index manifests verified against the pin by miml_index_pin.verify (the gate's own verification).
    Returns hashes and counts only. Any failure refuses (BUILD_MIML_BINDING_UNVERIFIED)."""
    environment_unchanged(sid)   # P.verify resolves the pin from the live environment
    pin_override_refusal(spec, sid, fixture)
    P, gate = _gate_modules()
    store = _environ().get(gate.miml_store.STORE_ENV)
    out = {}
    for art in ("disclosure_index", "fingerprints"):
        try:
            rec = P.verify(store, art)["record"]
        except P.IndexUnverified as exc:
            _refuse("BUILD_MIML_BINDING_UNVERIFIED", f"{art}: {exc.code}: {exc.message}", sid)
        out[art] = {k: rec.get(k) for k in ("manifest_sha256", "artifact_sha256", "public_inventory_sha256",
                                            "public_inventory_items", "pin_file_sha256", "pin_source", "attestation")}
    a, b = out["disclosure_index"], out["fingerprints"]
    if a["pin_file_sha256"] != b["pin_file_sha256"]:
        _refuse("BUILD_MIML_BINDING_UNVERIFIED", "the two index artefacts were verified against different pin files", sid)
    if not a["public_inventory_sha256"] or not b["public_inventory_sha256"]:
        _refuse("BUILD_MIML_BINDING_UNVERIFIED", "an index artefact records no public comparison inventory", sid)
    # both artefacts' inventory hashes are bound; C4's reconcile FAILs unless they are equal (one public set)
    return {"disclosure_index": {k: a[k] for k in ("manifest_sha256", "artifact_sha256", "public_inventory_sha256", "public_inventory_items")},
            "fingerprints": {k: b[k] for k in ("manifest_sha256", "artifact_sha256", "public_inventory_sha256", "public_inventory_items")},
            "pin_file_sha256": a["pin_file_sha256"], "pin_source": a["pin_source"]}


# ===================================================================================== corpus source and test overrides

OVERRIDE_REAL_SOURCE = "BUILD_MIML_OVERRIDE_REAL_SOURCE"


def fixture_source(spec: dict, plan: dict | None, hf_cache) -> bool:
    """True only for a CP-1 fixture-mirror build: the spec pins no fetch plan, no plan was loaded, no content-addressed
    HF cache is in use, and every pinned HF input is the CP-1 fixture repository. The same split S1 uses (a pinned
    fetch plan -> real pinned HF fetch into --hf-cache; otherwise the offline fixture mirror). Anything else is a real
    source (fail closed)."""
    hf = spec["inputs"]["hf"]
    return (plan is None and plan_pin(spec) is None and hf_cache is None and bool(hf)
            and all(h.get("repo") == CP1_REPO for h in hf))


# In-process test seam: {ELIGIBILITY_ENV or RECONCILE_TOOL_ENV: path}. Only Python code that imports this module (the
# kbuild test suite's conftest) can set it; no CLI flag, environment variable or spec reaches it, so an operator-run
# build cannot use it. It lets in-process tests drive synthetic real-layout builds (fake HF transport) on the stubs.
TEST_SEAM: dict | None = None
# both test paths record one source label (in-process and CLI child fixture builds stay byte-identical); the
# recorded path and sha256 identify the stub file
TEST_OVERRIDE = "TEST_OVERRIDE"


def _override(spec: dict, env_name: str, dev_code: str, fixture: bool, sid: str, environ=None) -> tuple[str, str] | None:
    """(path, source) of a test override, or None. The in-process TEST_SEAM (DEVELOPMENT only) wins; otherwise the
    environment override, refused for a non-DEVELOPMENT release (dev_code) and, whatever the signing mode, for any
    build whose corpus source is not the CP-1 fixture mirror (OVERRIDE_REAL_SOURCE): a real Stage 1 build is itself
    DEVELOPMENT-signed, so the signing mode alone cannot keep it on C4's committed tool and module."""
    seam = (TEST_SEAM or {}).get(env_name)
    if seam:
        if spec["release"]["signing_mode"] != "DEVELOPMENT":
            _refuse(dev_code, "the in-process test seam is not accepted for a non-development release", sid)
        return seam, TEST_OVERRIDE
    env = (_environ() if environ is None else environ).get(env_name)
    if not env:
        return None
    if spec["release"]["signing_mode"] != "DEVELOPMENT":
        _refuse(dev_code, f"{env_name} is not accepted for a non-development release", sid)
    if not fixture:
        _refuse(OVERRIDE_REAL_SOURCE, f"{env_name} is accepted only for a CP-1 fixture-mirror build; this build has a "
                                      f"real pinned corpus source (unset it to use the committed file)", sid,
                [{"code": OVERRIDE_REAL_SOURCE, "override": env_name}])
    return env, TEST_OVERRIDE


# ===================================================================================== eligibility basis (C4's module)

def eligibility_module(spec: dict, sid: str, fixture: bool = False):
    """C4's shared eligibility module (tools/legal_audit/miml_public_eligibility.py), loaded from its file. The test
    override (tests' stub) is accepted only for a DEVELOPMENT fixture-mirror build, and recorded."""
    import importlib.util
    ov = _override(spec, ELIGIBILITY_ENV, "BUILD_MIML_ELIGIBILITY_OVERRIDE", fixture, sid)
    if ov:
        path, source = Path(ov[0]), ov[1]
    else:
        path, source = REPO / ELIGIBILITY_REL, "COMMITTED"
    if not path.is_file():
        _refuse("BUILD_MIML_BINDING_UNVERIFIED", f"the public-eligibility module is not available ({source})", sid)
    _gate_modules()   # tools/legal_audit on sys.path for the module's own imports
    ms = importlib.util.spec_from_file_location("_kbuild_miml_public_eligibility", path)
    mod = importlib.util.module_from_spec(ms)
    ms.loader.exec_module(mod)
    return mod, {"path": ELIGIBILITY_REL if source == "COMMITTED" else path.name, "source": source, "sha256": sha256_file(path)}


def eligibility_basis(spec: dict, sid: str = "S0", fixture: bool = False) -> tuple[dict, dict]:
    """({register name: sha256}, module record): load_basis(<register repo>)["revisions"]. Missing, failing, empty or
    malformed refuses."""
    mod, rec = eligibility_module(spec, sid, fixture)
    try:
        basis = mod.load_basis(register_repo())
        revs = basis["revisions"]
    except Exception as exc:   # noqa: BLE001  (any failure of the basis is UNVERIFIED)
        _refuse("BUILD_MIML_BINDING_UNVERIFIED", f"load_basis failed: {type(exc).__name__}", sid)
    if not isinstance(revs, dict) or not revs or any(not isinstance(k, str) or not isinstance(v, str) or not HEX64.fullmatch(v)
                                                      for k, v in revs.items()):
        _refuse("BUILD_MIML_BINDING_UNVERIFIED", "load_basis returned no {name: sha256} register revisions", sid)
    return {k: revs[k] for k in sorted(revs)}, rec


def register_repo() -> Path:
    """The repository whose registers the eligibility rule reads (--repo of the reconcile tool): this repository.
    A module attribute so that tests can point both the binding and the tool at a synthetic register tree."""
    return REGISTER_REPO if REGISTER_REPO is not None else REPO


REGISTER_REPO: Path | None = None


# ===================================================================================== S0 binding

def binding_core(b: dict) -> dict:
    """The fields a spec may pin (binding_sha256): corpus repo@revision, eligibility register revisions, authenticated
    index (both manifests, the pin file, both public inventories)."""
    ci = b["comparison_index"]
    return {"format": BINDING_FORMAT, "corpus_repo": b["corpus_repo"], "corpus_revision": b["corpus_revision"],
            "provenance_register_revisions": b["provenance_register_revisions"],
            "disclosure_index_manifest_sha256": ci["disclosure_index"]["manifest_sha256"],
            "fingerprints_manifest_sha256": ci["fingerprints"]["manifest_sha256"],
            "pin_file_sha256": ci["pin_file_sha256"],
            "public_inventory_sha256": {art: ci[art]["public_inventory_sha256"] for art in ("disclosure_index", "fingerprints")}}


def spec_binding_pin(spec: dict) -> str | None:
    for t in spec["inputs"]["tools"]:
        if t["name"] == BINDING_TOOL:
            return t.get("config_sha256") or "<null>"
    return None


def s0_bind(spec: dict, plan: dict | None, hf_cache=None) -> dict:
    """S0 (before S1): canonical corpus repo@revision, eligibility basis revisions and the authenticated comparison
    index, bound and checked against the spec pin. The reconcile itself needs the S1 cache and runs at the start of S2."""
    repo_id, revision, rev_source = canonical_corpus(spec, plan)
    fixture = fixture_source(spec, plan, hf_cache)
    basis, module = eligibility_basis(spec, "S0", fixture)   # the module override refusal keeps its place (first)
    index = authenticated_index(spec, "S0", fixture)         # then the pin override refusal, before the store is read
    b = {"record_kind": "kbuild_miml_binding", "format": BINDING_FORMAT,
         "corpus_repo": repo_id, "corpus_revision": revision, "corpus_revision_source": rev_source,
         "corpus_source": "FIXTURE_MIRROR" if fixture else "REAL_PINNED",
         "provenance_register_revisions": basis, "eligibility_module": module, "comparison_index": index,
         "reconcile": {"stage": "S2", "file": f"S2/{RECONCILE_RECORD}"}}
    b["binding_sha256"] = hashlib.sha256(canonical.canonical_bytes(binding_core(b))).hexdigest()
    pinned = spec_binding_pin(spec)
    if pinned is not None and pinned != b["binding_sha256"]:
        _refuse("BUILD_MIML_BINDING_MISMATCH", f"the MIML binding differs from the spec pin (tool {BINDING_TOOL} config_sha256)", "S0",
                [{"code": "MIML_BINDING_COMPUTED", "binding_sha256": b["binding_sha256"], "spec_pin": pinned, "fields": binding_core(b)}])
    b["spec_pin"] = {"tool": BINDING_TOOL, "config_sha256": pinned, "status": "MATCH" if pinned else "NOT_PINNED"}
    return b


def binding_fresh(s0_dir: Path) -> bool:
    """S0 freshness: a reused S0 must carry a binding of this format (an S0 from before this check re-runs)."""
    try:
        b = json.loads((s0_dir / BINDING_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(b, dict) and b.get("format") == BINDING_FORMAT and isinstance(b.get("corpus_repo"), str) \
        and b.get("corpus_source") in ("FIXTURE_MIRROR", "REAL_PINNED") \
        and isinstance(b.get("binding_sha256"), str) and HEX64.fullmatch(b["binding_sha256"]) is not None


# ===================================================================================== S2 reconciliation (consumer)

def reconcile_tool(spec: dict, sid: str = "S2", fixture: bool = False, environ=None) -> tuple[Path, str]:
    ov = _override(spec, RECONCILE_TOOL_ENV, "BUILD_MIML_RECONCILE_OVERRIDE", fixture, sid, environ)
    if ov:
        return Path(ov[0]), ov[1]
    return REPO / RECONCILE_TOOL_REL, "COMMITTED"


def run_reconcile(spec: dict, binding: dict, cache: Path | None, out: Path, sid: str = "S2",
                  fixture: bool = False) -> tuple[dict, bytes, dict]:
    """Run C4's tool through its CLI in the PINNED mode (no --candidate-tsv, no --extra-blobs, no --pin: the pin
    resolves exactly as the gate's), offline over the S1-populated content-addressed cache. Returns (report, raw bytes,
    tool record). Refuses when the tool or cache is missing, or the tool crashes, times out or writes no report."""
    env = dict(_environ())   # one snapshot: every decision below and the child's environment come from it
    environment_unchanged(sid)
    tool, source = reconcile_tool(spec, sid, fixture, env)
    pin_override_refusal(spec, sid, fixture, env)   # the tool child reads MIMAMSA_MIML_PIN from its environment
    if not tool.is_file():
        _refuse(NOT_RECONCILED, f"UNVERIFIED: the public-inventory reconcile tool is not available ({source}: "
                                f"{RECONCILE_TOOL_REL if source == 'COMMITTED' else 'override path'} missing)", sid,
                [{"code": "RECONCILE_TOOL_MISSING", "source": source}])
    if cache is None or not Path(cache).is_dir():
        _refuse(NOT_RECONCILED, "UNVERIFIED: no content-addressed corpus cache to reconcile against", sid,
                [{"code": "RECONCILE_NO_CACHE"}])
    cmd = [sys.executable, "-I", str(tool), "--corpus-revision", binding["corpus_revision"], "--repo", str(register_repo()),
           "--repo-id", binding["corpus_repo"], "--cache", str(cache), "--out", str(out)]
    try:
        p = subprocess.run(cmd, env=child_environment(env, fixture), capture_output=True, text=True, timeout=RECONCILE_TIMEOUT, cwd=str(REPO))
    except subprocess.TimeoutExpired:
        _refuse(NOT_RECONCILED, f"UNVERIFIED: the reconcile tool did not finish within {RECONCILE_TIMEOUT} s", sid)
    tool_rec = {"path": RECONCILE_TOOL_REL if source == "COMMITTED" else tool.name, "source": source,
                "sha256": sha256_file(tool), "exit_code": p.returncode}
    if p.returncode not in RECONCILE_EXIT.values() or not out.is_file():
        _refuse(NOT_RECONCILED, f"UNVERIFIED: the reconcile tool exited {p.returncode} without a report", sid,
                [{"code": "RECONCILE_TOOL_ERROR", "exit_code": p.returncode, "stderr_tail": (p.stderr or "")[-300:]}])
    raw = out.read_bytes()
    try:
        rep = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        _refuse(NOT_RECONCILED, "UNVERIFIED: the reconcile report is not JSON", sid)
    if not isinstance(rep, dict):
        _refuse(NOT_RECONCILED, "UNVERIFIED: the reconcile report is not a JSON object", sid)
    return rep, raw, tool_rec


def _is_count(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def _total(v) -> int | None:
    """A count is an integer or {reason: integer}; None when malformed."""
    if _is_count(v):
        return v
    if isinstance(v, dict) and all(_is_count(x) for x in v.values()):
        return sum(v.values())
    return None


def _id_lists(rep: dict, key: str) -> dict[str, list] | None:
    """The doc-id lists behind count `key`: a list, or {reason: list}. None when absent or malformed."""
    v = rep.get(key)
    if isinstance(v, list):
        return {"": v}
    if isinstance(v, dict) and all(isinstance(x, list) for x in v.values()):
        return v
    return None


# Corrective P2 4.2 (replaces the rejected proposal d45d804f): the revision identities a real-source PASS must carry.
# corpus_tree_sha256 hashes the cached listing file (it also records cache history); corpus_inputs_sha256 hashes exactly
# the listing entries the reconciliation depends on (tool: corpus_inputs). Both are required, each must be 64-hex, an
# absent value and a malformed value refuse with different codes, and two absent or identically malformed values can
# never satisfy the S2/S8 equality because neither record can be accepted.
REVISION_DIGESTS = ("corpus_tree_sha256", "corpus_inputs_sha256")


def digest_issues(rec: dict, where: str) -> list[dict]:
    out = []
    for k in REVISION_DIGESTS:
        if k not in rec or rec[k] is None:
            out.append({"code": "RECONCILE_DIGEST_ABSENT", "message": f"{where}: {k} is absent"})
        elif not (isinstance(rec[k], str) and HEX64.fullmatch(rec[k])):
            out.append({"code": "RECONCILE_DIGEST_MALFORMED", "message": f"{where}: {k} is not a sha256"})
    n = rec.get("corpus_inputs_count")
    if n is None:
        out.append({"code": "RECONCILE_DIGEST_ABSENT", "message": f"{where}: corpus_inputs_count is absent"})
    elif not _is_count(n):
        out.append({"code": "RECONCILE_DIGEST_MALFORMED", "message": f"{where}: corpus_inputs_count is not a count"})
    return out


def reconcile_issues(rep: dict, exit_code: int, binding: dict) -> list[dict]:
    """Everything the consumer checks before it accepts a PASS. Empty list = reconciled."""
    out = []
    if rep.get("record_kind") != RECONCILE_KIND:
        out.append({"code": "RECONCILE_REPORT_KIND", "message": f"record_kind is not {RECONCILE_KIND}"})
        return out
    result = rep.get("result")
    if result not in RECONCILE_EXIT:
        out.append({"code": "RECONCILE_RESULT", "message": "result is not PASS, FAIL or UNVERIFIED"})
        return out
    if RECONCILE_EXIT[result] != exit_code:
        out.append({"code": "RECONCILE_EXIT_MISMATCH", "message": f"result {result} but exit code {exit_code}"})
    if rep.get("corpus_revision") != binding["corpus_revision"]:
        out.append({"code": "RECONCILE_REVISION", "message": "the report is for another corpus revision"})
    if rep.get("repo_id") != binding["corpus_repo"]:
        out.append({"code": "RECONCILE_REVISION", "message": "the report is for another corpus repository"})
    if result == "UNVERIFIED":
        return out
    if rep.get("inventory_source") != "PINNED_INDEX_MANIFESTS":
        out.append({"code": "RECONCILE_NOT_PINNED", "message": "only a reconcile of the PINNED index inventory clears a build"})
    counts = rep.get("counts") if isinstance(rep.get("counts"), dict) else {}
    for k in FAILING + ("ineligible",):
        if k not in counts:
            out.append({"code": "RECONCILE_COUNTS_MISSING", "message": f"counts.{k} is missing"})
    for k, v in sorted(counts.items()):
        if _total(v) is None:
            out.append({"code": "RECONCILE_COUNTS_INVALID", "message": f"count {k} is not a count or {{reason: count}}"})
    for k in FAILING + ("ineligible",):
        if k not in counts or _total(counts[k]) is None:
            continue
        ids = _id_lists(rep, k)
        want = counts[k] if isinstance(counts[k], dict) else {"": counts[k]}
        if ids is None or set(ids) != set(want) or any(len(ids[r]) != want[r] for r in want):
            out.append({"code": "RECONCILE_COUNTS_INVALID", "message": f"the {k} doc-id lists do not match counts.{k}"})
    if DECIDED_WITHOUT_TEXT in counts and _total(counts[DECIDED_WITHOUT_TEXT]) is not None:
        dwt = _id_lists(rep, DECIDED_WITHOUT_TEXT)
        listed = {str(x) for k in ("ineligible", "unresolved", "restricted") for ids in (_id_lists(rep, k) or {}).values()
                  for x in ids}
        if dwt is None or sum(len(v) for v in dwt.values()) != _total(counts[DECIDED_WITHOUT_TEXT]):
            out.append({"code": "RECONCILE_COUNTS_INVALID", "message": "the decided_without_text lists do not match its count"})
        elif any(str(x) not in listed for v in dwt.values() for x in v):
            out.append({"code": "RECONCILE_COUNTS_INVALID",
                        "message": "a document decided without its text is not listed as ineligible, unresolved or restricted"})
    if result == "PASS" and binding.get("corpus_source") != "FIXTURE_MIRROR":
        out += digest_issues(rep, "report")   # every real-source PASS (fail closed: anything not a fixture is real)
    if result == "PASS":
        # fail closed: every failing bucket must be empty, and so must any count this consumer does not know
        bad = sorted(k for k, v in counts.items() if k not in INFORMATIONAL and _total(v) not in (0, None))
        if bad:
            out.append({"code": "RECONCILE_PASS_WITH_COUNTS", "message": f"PASS reported with non-zero counts {bad}"})
        if rep.get("fail_codes"):
            out.append({"code": "RECONCILE_PASS_WITH_COUNTS", "message": "PASS reported with fail codes"})
        if rep.get("provenance_register_revisions") != binding["provenance_register_revisions"]:
            out.append({"code": "RECONCILE_PROVENANCE_REGISTERS",
                        "message": "the report's eligibility register revisions are not the ones S0 bound (load_basis)"})
        ci = binding["comparison_index"]
        pins = rep.get("index_pins") if isinstance(rep.get("index_pins"), dict) else {}
        want = {"disclosure_index": ci["disclosure_index"]["manifest_sha256"], "fingerprints": ci["fingerprints"]["manifest_sha256"],
                "pin_file_sha256": ci["pin_file_sha256"]}
        for k, v in want.items():
            if pins.get(k) != v:
                out.append({"code": "RECONCILE_INDEX_MISMATCH", "message": f"index_pins.{k} is not the authenticated value the gate uses"})
        want_pub = {art: ci[art]["public_inventory_sha256"] for art in ("disclosure_index", "fingerprints")}
        got_pub = rep.get("public_inventory_sha256")
        if isinstance(got_pub, str):
            got_pub = {art: got_pub for art in want_pub}   # C4: one inventory, recorded identically by both artefacts
        if got_pub != want_pub:
            out.append({"code": "RECONCILE_INDEX_MISMATCH", "message": "public_inventory_sha256 is not the authenticated indexes' public inventory"})
    return out


def _refusal_details(rep: dict, limit: int = 10) -> list[dict]:
    counts = rep.get("counts") if isinstance(rep.get("counts"), dict) else {}
    out = [{"code": "RECONCILE_COUNTS", "result": rep.get("result"), "counts": {k: counts[k] for k in sorted(counts)},
            "fail_codes": rep.get("fail_codes") or [], "tool_code": rep.get("code")}]
    for k in FAILING:
        for reason, ids in sorted((_id_lists(rep, k) or {}).items()):
            if ids:
                out.append({"code": f"RECONCILE_{k.upper()}" + (f"_{reason.upper()}" if reason else ""),
                            "doc_ids": [str(x) for x in ids[:limit]], "total": len(ids)})
    return out


def listing_issues(rep: dict, binding: dict, s1_listing_sha256) -> list[dict]:
    """Integrity boundary closure 2 (2026-12-14): a real-source PASS is accepted only when the reconciliation's
    dependency listing is the one this build's S1 listed LIVE at the pinned revision (exact equality of the canonical
    prefix-listing digest). A locally self-consistent tree file is never enough: an unbound listing (no S1 record, or a
    report without one) refuses, and so does any difference."""
    if binding.get("corpus_source") == "FIXTURE_MIRROR":
        return []
    got = rep.get("corpus_listing_sha256")
    if not (isinstance(s1_listing_sha256, str) and HEX64.fullmatch(s1_listing_sha256)):
        return [{"code": "RECONCILE_LISTING_UNBOUND", "message": "S1 recorded no authenticated reconcile listing"}]
    if not (isinstance(got, str) and HEX64.fullmatch(got)):
        return [{"code": "RECONCILE_LISTING_UNBOUND", "message": "the report carries no bound corpus listing"}]
    if got != s1_listing_sha256:
        return [{"code": "RECONCILE_LISTING_MISMATCH",
                 "message": "the reconciliation's dependency listing is not the listing S1 authenticated live"}]
    return []


def dependency_issues(rep: dict, binding: dict, s1_dependency_sha256) -> list[dict]:
    """Integrity boundary closure (review of 71f3480c): the listing digest binds which paths exist, not what they are.
    A real-source PASS is accepted only when the authenticated identities (Git blob id / LFS sha256 / size, and
    legitimate absence) of the reconciliation's complete dependency set equal those S1 listed live. A consistent
    local substitution of an already-listed identity (tree entry, index and object rewritten together) therefore
    refuses; the tool's byte verification against those identities is unchanged."""
    if binding.get("corpus_source") == "FIXTURE_MIRROR":
        return []
    got = rep.get("corpus_dependency_sha256")
    if not (isinstance(s1_dependency_sha256, str) and HEX64.fullmatch(s1_dependency_sha256)):
        return [{"code": "RECONCILE_DEPENDENCIES_UNBOUND", "message": "S1 recorded no authenticated reconcile dependency identities"}]
    if not (isinstance(got, str) and HEX64.fullmatch(got)):
        return [{"code": "RECONCILE_DEPENDENCIES_UNBOUND", "message": "the report carries no bound dependency identities"}]
    if got != s1_dependency_sha256:
        return [{"code": "RECONCILE_DEPENDENCIES_MISMATCH",
                 "message": "the reconciliation's dependency identities are not the ones S1 authenticated live"}]
    return []


def s2_reconcile(spec: dict, binding: dict, cache: Path | None, work: Path, sid: str = "S2", hf_cache=None,
                 s1_listing_sha256: str | None = None, s1_dependency_sha256: str | None = None) -> dict:
    """Start of S2 (the first offline stage, after S1 has filled the cache): reconcile the PINNED public comparison
    inventory to the bound corpus repo@revision. FAIL / UNVERIFIED / unprovable PASS refuse NOT_RECONCILED with the
    counts and doc ids."""
    revision = binding["corpus_revision"]
    # fixture only if S0 classified it so AND S2 still sees no HF cache and no plan pin (fail closed)
    fixture = binding.get("corpus_source") == "FIXTURE_MIRROR" and fixture_source(spec, None, hf_cache)
    rep, raw, tool = run_reconcile(spec, binding, cache, work / RECONCILE_FILE, sid, fixture)
    issues = reconcile_issues(rep, tool["exit_code"], binding)
    if rep.get("result") == "PASS":
        issues += listing_issues(rep, binding, s1_listing_sha256) or dependency_issues(rep, binding, s1_dependency_sha256)
    if rep.get("result") != "PASS" or issues:
        what = rep.get("result") if rep.get("result") in RECONCILE_EXIT else "UNVERIFIED"
        counts = rep.get("counts") if isinstance(rep.get("counts"), dict) else {}
        msg = (f"{what}: the public comparison inventory is not reconciled to corpus revision {revision[:12]} "
               f"(counts {json.dumps({k: _total(counts[k]) for k in FAILING if k in counts}, sort_keys=True)}"
               + (f"; {rep.get('code')}" if rep.get("code") else "") + ")")
        if issues and what == "PASS":
            msg = f"UNVERIFIED: the reconcile PASS could not be accepted: {issues[0]['message']}"
        _refuse(NOT_RECONCILED, msg, sid, issues + _refusal_details(rep))
    return {"record_kind": "kbuild_miml_reconcile", "binding_sha256": binding["binding_sha256"], "corpus_revision": revision,
            "corpus_repo": binding["corpus_repo"], "tool": tool, "tool_sha256": rep.get("tool_sha256"),
            "corpus_tree_sha256": rep.get("corpus_tree_sha256"), "corpus_inputs_sha256": rep.get("corpus_inputs_sha256"),
            "corpus_inputs_count": rep.get("corpus_inputs_count"), "corpus_listing_sha256": rep.get("corpus_listing_sha256"),
            "corpus_dependency_sha256": rep.get("corpus_dependency_sha256"), "inventory_source": rep["inventory_source"],
            # separate bindings: eligibility registers (S0 load_basis), public inventory (authenticated indexes), tool
            "provenance_register_revisions": rep.get("provenance_register_revisions"),
            "public_inventory_sha256": rep.get("public_inventory_sha256"),
            "report_file": RECONCILE_FILE, "report_sha256": sha256_bytes(raw), "result": "PASS", "counts": rep["counts"]}


# ===================================================================================== cache coverage (G4, read-only)

MANIFEST_PATH_RE = re.compile(r"^data/(manifest\.csv|manifest_additions/[^/]+_manifest\.csv)$")   # = C4's MANIFEST_RE


def cache_coverage(cache: Path, repo_id: str, revision: str) -> dict:
    """Counts only, read-only, no network: whether the content-addressed cache holds every blob C4's reconcile reads
    at <revision> (data/text/<doc>.txt, data/meta/<doc>.json, the data/ admission manifests). A blob counts as held
    when its index entry points at a cas file of the listed size; hashes are not re-computed here (the reconcile
    verifies every read)."""
    key = repo_id.replace("/", "--")
    tp, ip = Path(cache) / "trees" / key / f"{revision}.json", Path(cache) / "index" / key / f"{revision}.json"
    if not tp.is_file():
        return {"tree_listing": False}
    tree = json.loads(tp.read_text(encoding="utf-8"))
    index = json.loads(ip.read_text(encoding="utf-8")) if ip.is_file() else {}
    texts = sorted(x for x in tree if x.startswith("data/text/") and x.endswith(".txt") and "/" not in x[len("data/text/"):])
    metas = [f"data/meta/{x[len('data/text/'):-4]}.json" for x in texts]
    groups = {"text": texts, "meta_listed": [m for m in metas if m in tree],
              "admission_manifests": sorted(x for x in tree if MANIFEST_PATH_RE.fullmatch(x))}

    def held(path: str) -> bool:
        v, ent = index.get(path), tree.get(path) or {}
        if not v or not HEX64.fullmatch(str(v.get("sha256", ""))):
            return False
        f = Path(cache) / "cas" / v["sha256"][:2] / v["sha256"]
        return f.is_file() and (ent.get("size") is None or f.stat().st_size == ent["size"])

    out = {"tree_listing": True, "index_listing": ip.is_file(), "meta_not_listed_for_text": len(metas) - len(groups["meta_listed"])}
    for name, paths in groups.items():
        n = sum(1 for x in paths if held(x))
        out[name] = {"listed": len(paths), "held": n, "not_held": len(paths) - n}
    out["complete"] = all(out[g]["not_held"] == 0 for g in groups)
    return out


# ===================================================================================== drift (S4, S9)

def drift_issues(binding: dict, gate_report: dict) -> list[dict]:
    """The gate (pre-check or S8) must have run on exactly the index pins S0 bound."""
    ci = binding["comparison_index"]
    out = []
    for art in ("disclosure_index", "fingerprints"):
        rec = gate_report.get(art) or {}
        if rec.get("manifest_sha256") != ci[art]["manifest_sha256"]:
            out.append({"code": "MIML_BINDING_DRIFT", "message": f"{art} manifest differs from the S0 binding"})
        if rec.get("pin_file_sha256") != ci["pin_file_sha256"]:
            out.append({"code": "MIML_BINDING_DRIFT", "message": f"{art} pin file differs from the S0 binding"})
        if rec.get("public_inventory_sha256") != ci[art]["public_inventory_sha256"]:
            out.append({"code": "MIML_BINDING_DRIFT", "message": f"{art} public inventory differs from the S0 binding"})
    return out


# ===================================================================================== early pre-check (S4) and coverage (S7)

def tree_digest(entries: dict[str, str]) -> str:
    """Digest of a scanned tree: sorted [path, sha256] pairs."""
    return hashlib.sha256(canonical.canonical_bytes(sorted([p, s] for p, s in entries.items()))).hexdigest()


def tree_entries(tree: Path) -> dict[str, str]:
    return {p.relative_to(tree).as_posix(): sha256_file(p) for p in sorted(tree.rglob("*")) if p.is_file()}


def precheck(spec: dict, binding: dict, tree: Path, gate_fn, sid: str = "S4") -> dict:
    """Run the release gate (gate_fn = stages.miml_disclosure_gate: same library call, same pins, same threshold) over
    the tree. FAIL / UNVERIFIED refuse here (BUILD_MIML_PRECHECK_*), before S5; S8 still runs the gate unchanged."""
    try:
        rep = gate_fn(spec, tree, sid)
    except BuildRefused as exc:
        code = {"BUILD_MIML_GATE_FAILED": "BUILD_MIML_PRECHECK_FAILED",
                "BUILD_MIML_GATE_UNVERIFIED": "BUILD_MIML_PRECHECK_UNVERIFIED"}.get(exc.code, exc.code)
        raise BuildRefused(code, "early pre-check (S4, before S5): " + exc.message, sid, exc.details) from None
    drift = drift_issues(binding, rep)
    if drift:
        _refuse("BUILD_MIML_BINDING_DRIFT", "the pre-check gate ran on index pins other than the S0 binding", sid, drift)
    impl = rep.get("gate_implementation")
    if gate_impl_issues(impl, impl):   # R2 gate-5 (C4): the build side records which gate code ran (fail closed)
        _refuse(GATE_IMPL_MISMATCH, "the pre-check gate report carries no valid gate implementation identity", sid,
                gate_impl_issues(impl, impl))
    scanned = tree_entries(tree)   # S4 writes nothing after this; S7 compares it with the published S4 outputs
    return {"record_kind": "kbuild_miml_precheck", "stage": sid, "scanned": "S4/tree (every release unit produced by S4)",
            "gate": rep["gate"], "gate_version": rep.get("gate_version"), "fail_at_words": rep.get("fail_at_words"),
            "files": rep.get("files"), "units_scanned": rep.get("units_scanned"), "unscanned": rep.get("unscanned"),
            "findings": len(rep.get("findings", [])),
            "disclosure_index": rep.get("disclosure_index"), "fingerprints": rep.get("fingerprints"),
            "binding_sha256": binding["binding_sha256"], "tree_files": len(scanned), "tree_digest": tree_digest(scanned),
            "gate_implementation": impl}


# ===================================================================================== gate implementation identity (C4)

GATE_IMPL_FORMAT = "mimamsa-kbuild-gate-implementation/1"
GATE_IMPL_MISMATCH = "BUILD_GATE_IMPL_MISMATCH"
_GATE_IMPL_FIRST: dict[str, dict] = {}   # per process: the identity first computed for each gate module file


def _imported_names(source: bytes) -> list[str]:
    import ast
    out = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            out += [a.name.split(".")[0] for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            out.append(node.module.split(".")[0])
    return out


def _module_file(mod) -> Path | None:
    f = getattr(mod, "__file__", None)
    return Path(f).resolve() if f else None


def gate_implementation(gate, sid: str = "S8") -> dict:
    """R2 gate-5 (C4): identity of the gate implementation ACTUALLY IMPORTED in this process. The closure starts at the
    imported gate module and follows every import statement (module level and inside functions) to modules that live
    in the gate's own directory (tools/legal_audit); each module's sha256 is computed from the __file__ of the module
    object in sys.modules, i.e. the file that was imported, never from a path chosen independently. A module of that
    directory not yet imported (a lazy import) is imported here, so the recorded path is again the imported one.
    The identity is sha256 over the canonical [GATE_VERSION, [(module, repo-relative path, sha256), ...]].

    The first identity computed in a process is remembered per gate file; if the files change afterwards (the code in
    memory would no longer be the code on disk) this refuses BUILD_GATE_IMPL_MISMATCH."""
    import importlib
    gate_file = _module_file(gate)
    if gate_file is None:
        _refuse(GATE_IMPL_MISMATCH, "the imported gate module has no file", sid)
    tools_dir = gate_file.parent
    repo = Path(REPO).resolve()
    mods: dict[str, dict] = {}
    todo = [gate.__name__]
    while todo:
        name = todo.pop()
        if name in mods:
            continue
        mod = sys.modules.get(name)
        if mod is None:
            if not (tools_dir / f"{name}.py").is_file():
                continue
            mod = importlib.import_module(name)
        f = _module_file(mod)
        if f is None or (f.parent != tools_dir and not (tools_dir / f"{name}.py").is_file()):
            continue   # stdlib / third-party: not part of the reviewed gate implementation
        if f.parent != tools_dir:   # a gate-directory module name resolved to another file: shadowed, fail closed
            _refuse(GATE_IMPL_MISMATCH, f"gate module {name} was imported from outside the gate directory", sid,
                    [{"code": "GATE_MODULE_SHADOWED", "module": name}])
        data = f.read_bytes()
        try:
            rel = f.relative_to(repo).as_posix()
        except ValueError:
            _refuse(GATE_IMPL_MISMATCH, f"gate module {name} is not inside the repository", sid)
        mods[name] = {"module": name, "path": rel, "sha256": hashlib.sha256(data).hexdigest()}
        todo += _imported_names(data)
    version = getattr(gate, "GATE_VERSION", None)
    modules = [mods[k] for k in sorted(mods)]
    ident = {"format": GATE_IMPL_FORMAT, "gate_version": version, "modules": modules,
             "implementation_sha256": hashlib.sha256(canonical.canonical_bytes(
                 [version, [[m["module"], m["path"], m["sha256"]] for m in modules]])).hexdigest()}
    first = _GATE_IMPL_FIRST.setdefault(str(gate_file), ident)
    if first["implementation_sha256"] != ident["implementation_sha256"]:
        _refuse(GATE_IMPL_MISMATCH, "the gate implementation files changed after they were imported in this process", sid,
                gate_impl_issues(first, ident))
    return ident


def gate_impl_issues(expected, got) -> list[dict]:
    """Empty when both identities are well formed and name the same implementation (same digest, version, modules)."""
    out = []
    for label, v in (("expected", expected), ("actual", got)):
        if not isinstance(v, dict) or v.get("format") != GATE_IMPL_FORMAT \
                or not HEX64.fullmatch(str(v.get("implementation_sha256", ""))) or not v.get("modules"):
            out.append({"code": "GATE_IMPL_MISSING", "message": f"the {label} gate implementation identity is missing or malformed"})
    if out:
        return out
    if expected["implementation_sha256"] != got["implementation_sha256"]:
        out.append({"code": "GATE_IMPL_DIGEST", "expected": expected["implementation_sha256"], "actual": got["implementation_sha256"]})
        if expected.get("gate_version") != got.get("gate_version"):
            out.append({"code": "GATE_IMPL_VERSION", "expected": expected.get("gate_version"), "actual": got.get("gate_version")})
        a = {m["path"]: m["sha256"] for m in expected["modules"]}
        b = {m["path"]: m["sha256"] for m in got["modules"]}
        out += [{"code": "GATE_IMPL_MODULE", "path": p} for p in sorted(set(a) | set(b)) if a.get(p) != b.get(p)]
    return out


# ===================================================================================== fresh reconcile at signing (C4)

RECONCILE_NOT_FRESH = "BUILD_RECONCILE_NOT_FRESH"
SIGNING_RECONCILE_FILE = "MIML_SIGNING_PUBLIC_RECONCILE.json"   # S8 output: the reconcile tool's report, as written
SIGNING_RECONCILE_RECORD = "MIML_SIGNING_RECONCILE.json"       # S8 output: the consumer's accepted-PASS record
_RECONCILE_SAME = ("record_kind", "binding_sha256", "corpus_repo", "corpus_revision", "tool", "tool_sha256",
                   "corpus_tree_sha256", "corpus_inputs_sha256", "corpus_inputs_count", "corpus_listing_sha256", "corpus_dependency_sha256",
                   "inventory_source",
                   "provenance_register_revisions", "public_inventory_sha256", "report_sha256", "result", "counts")


def s2_record_issues(binding: dict, s2_record: dict, s2_report_sha256: str | None) -> list[dict]:
    """The S2 accepted-PASS record must be for exactly the S0 binding, and its raw report must still hash as recorded."""
    out = []
    if not isinstance(s2_record, dict) or s2_record.get("record_kind") != "kbuild_miml_reconcile" or s2_record.get("result") != "PASS":
        return [{"code": "RECONCILE_S2_RECORD", "message": "S2 holds no accepted reconcile PASS"}]
    for k in ("binding_sha256", "corpus_revision", "corpus_repo"):
        if s2_record.get(k) != binding.get(k):
            out.append({"code": "RECONCILE_S2_BINDING", "message": f"S2 reconcile {k} differs from the S0 binding"})
    if s2_report_sha256 is None or s2_record.get("report_sha256") != s2_report_sha256:
        out.append({"code": "RECONCILE_S2_REPORT", "message": "the S2 reconcile report no longer hashes to its record"})
    if binding.get("corpus_source") != "FIXTURE_MIRROR":
        out += digest_issues(s2_record, "S2 record")   # an S2 record without identities is never compared (4.2)
    return out


def signing_reconcile(spec: dict, binding: dict, s2_record: dict, s2_report_sha256: str | None, cache, work: Path,
                      sid: str = "S8", hf_cache=None, s1_listing_sha256: str | None = None,
                      s1_dependency_sha256: str | None = None) -> dict:
    """R2 gate-5 (C4): a FRESH pinned reconciliation in the signing run itself. The same consumer as S2
    (s2_reconcile: C4's tool in pinned mode, the S0 binding, the same cache), run inside S8 before anything is signed,
    whatever stages this invocation reused. A FAIL / UNVERIFIED refuses BUILD_PUBLIC_INVENTORY_NOT_RECONCILED (stage
    S8); a PASS that is not the PASS S2 accepted for the same binding (or an S2 record not bound to S0) refuses
    BUILD_RECONCILE_NOT_FRESH. Writes S8/MIML_SIGNING_PUBLIC_RECONCILE.json and returns the record."""
    issues = s2_record_issues(binding, s2_record, s2_report_sha256)
    if issues:
        _refuse(RECONCILE_NOT_FRESH, "the S2 reconciliation is not bound to the pinned S0 inputs", sid, issues)
    tmp = Path(work) / ".signing-reconcile"
    tmp.mkdir(parents=True, exist_ok=True)
    rec = s2_reconcile(spec, binding, cache, tmp, sid, hf_cache=hf_cache, s1_listing_sha256=s1_listing_sha256,
                       s1_dependency_sha256=s1_dependency_sha256)
    raw = (tmp / RECONCILE_FILE).read_bytes()
    (tmp / RECONCILE_FILE).unlink()
    tmp.rmdir()
    (Path(work) / SIGNING_RECONCILE_FILE).write_bytes(raw)
    rec = dict(rec, report_file=SIGNING_RECONCILE_FILE)
    diff = [k for k in _RECONCILE_SAME if rec.get(k) != s2_record.get(k)]
    if diff:
        _refuse(RECONCILE_NOT_FRESH, "the fresh reconciliation at signing differs from the one S2 accepted "
                                     f"({', '.join(diff)}): the S2 result is stale", sid,
                [{"code": "RECONCILE_STALE", "field": k} for k in diff])
    return dict(rec, record_kind="kbuild_miml_signing_reconcile", stage=sid, s2_report_sha256=s2_record.get("report_sha256"),
                rule="re-run at signing against the S0 binding; must equal the S2 accepted PASS")


def s8_only_reason(rel: str) -> str | None:
    for pat, why in S8_ONLY:
        if fnmatch.fnmatchcase(rel, pat):
            return pat
    return None


def coverage(release: Path, s4_tree_outputs: dict[str, str], precheck_rep: dict, sid: str = "S7") -> dict:
    """Every unit of the tree S8 will scan is either byte-identical (same relative path, same sha256) to a unit the S4
    pre-check scanned, or is on the declared S8-only list. Refuses otherwise. `s4_tree_outputs` comes from the S4
    stage manifest; it must be exactly the set the pre-check scanned (tree digest)."""
    if tree_digest(s4_tree_outputs) != precheck_rep.get("tree_digest") or precheck_rep.get("gate") != "PASS":
        _refuse("BUILD_MIML_PRECHECK_COVERAGE", "the published S4 tree is not the tree the pre-check passed", sid)
    covered, only, uncovered = 0, {}, []
    for rel, sha in tree_entries(release).items():
        if s4_tree_outputs.get(rel) == sha:
            covered += 1
            continue
        pat = s8_only_reason(rel)
        if pat is not None:
            only.setdefault(pat, []).append(rel)
            continue
        uncovered.append(rel)
    if uncovered:
        _refuse("BUILD_MIML_PRECHECK_COVERAGE", f"{len(uncovered)} release unit(s) neither pre-checked at S4 nor declared S8-only", sid,
                [{"path": r} for r in uncovered[:50]])
    return {"record_kind": "kbuild_miml_precheck_coverage", "rule": "release unit == S4 pre-checked unit (same path, same sha256), "
            "or declared S8-only (scanned by the S8 gate only)",
            "release_files": covered + sum(len(v) for v in only.values()), "covered_by_precheck_byte_identical": covered,
            "s8_only": {pat: {"files": len(v), "reason": dict(S8_ONLY)[pat], "paths": sorted(v)[:200]} for pat, v in sorted(only.items())},
            "uncovered": 0, "precheck_tree_digest": precheck_rep["tree_digest"]}
