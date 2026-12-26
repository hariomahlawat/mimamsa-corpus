"""Product inputs: the quotation register, the research profile with its tables, and the provision-meaning vectors, bound
into a knowledge release (contract 2.2, docs/release/R11_SIGNED_PRODUCT_BINDING_PROPOSAL.md step 3).

They are not in this repository (tables hold phrases from held sources, vectors may be made from private notes), so they
come from one folder given on the command line (--product), and the folder's PRODUCT_INPUTS.json is pinned by the build
spec: tool `mimamsa_kbuild.product_inputs` with its `config_sha256`. PRODUCT_INPUTS.json pins every other file.

  {"record_kind": "kbuild_product_inputs", "format": "mimamsa-kbuild-product-inputs/1", "owner_decision": "...",
   "register": {"file": "...", "sha256": "...", "entries": 2755, "not_applied": {"QUOTE_PERMISSION_CONFLICT": 572}},
   "profile":  {"file": "...", "sha256": "..."},                         tables: the names and hashes the profile itself pins
   "meaning":  {"file": "...", "sha256": "...", "model_sha256": "...", "tokenizer_sha256": "...",
                "max_tokens": 256, "pooling": "cls", "passage_prefix": "", "query_prefix": ""}}

Any of the three may be left out, but a profile that needs a register or vectors is refused without them. Whether a
register entry applies to a served copy is decided by the application; the build carries the declared counts and activation
recounts them. Nothing here is a legal approval.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from mimamsa_contract.c16 import digests, verification

from . import REPO, library_fit, register_fit
from .errors import BuildRefused
from .fsutil import json_pretty

TOOL = "mimamsa_kbuild.product_inputs"
PLAN = "PRODUCT_INPUTS.json"
RECORD_KIND, FORMAT = "kbuild_product_inputs", "mimamsa-kbuild-product-inputs/1"
REGISTER_FORMATS = ("mimamsa-quotation-policy/1", "mimamsa-quotation-policy/2")
PROFILE_FORMAT = "mimamsa-research-profile/1"
REGISTER_PATH, PROFILE_DIR, MEANING_DIR = "quotation-register/register.json", "research-profile", "accelerators/provision-meaning"
PREFIX = "product:"   # names of these files in the S1 inventory
KINDS = ("QUOTATION_REGISTER", "RESEARCH_PROFILE", "PROVISION_MEANING_PACK")
MEANING_CONTRACT = ("component_contract:PROVISION_MEANING_PACK", "app/contract/fixtures/c16/v2_2/component_contracts/PROVISION_MEANING_PACK.json")
BATCHES_FORMAT, MAX_BATCH, OTHERS_ONE_IN = "mimamsa-embedding-batches/1", 64, 20   # EmbeddingBatches.cs refuses anything else
_SHA, _NAME = re.compile(r"[0-9a-f]{64}"), re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}")
_KEYS = {"register": {"file", "sha256", "entries", "not_applied"}, "profile": {"file", "sha256"},
         "meaning": {"file", "sha256", "model_sha256", "tokenizer_sha256", "max_tokens", "pooling", "passage_prefix", "query_prefix", "batches", "batches_sha256"}}


def _bad(msg, stage, code="BUILD_PRODUCT_INPUTS"):
    raise BuildRefused(code, msg, stage)


def pin(spec: dict) -> str | None:
    for t in spec["inputs"]["tools"]:
        if t["name"] == TOOL:
            p = t.get("config_sha256")
            if not (isinstance(p, str) and _SHA.fullmatch(p)):
                _bad(f"the spec names {TOOL} without a config_sha256 pin", "S0", "BUILD_INPUT_UNPINNED")
            return p
    return None


def minor(spec: dict) -> int:
    return int(spec["inputs"]["contracts"]["corpus"].rsplit(".", 1)[1])


def support_issues(spec: dict) -> list[dict]:
    if not any(t["name"] == TOOL for t in spec["inputs"]["tools"]):
        return []
    out = []
    if minor(spec) < 2:
        out.append({"code": "BUILD_UNSUPPORTED", "message": f"{TOOL} needs contracts.corpus mimamsa-corpus-contract/2.2"})
    if spec["release"]["base_mode"] != "FULL":
        out.append({"code": "BUILD_UNSUPPORTED", "message": f"{TOOL} is built only into a FULL release"})
    return out


def _read(folder: Path, name, sha, stage) -> bytes:
    if not (isinstance(name, str) and _NAME.fullmatch(name)):
        _bad("a product input is named by a plain file name", stage)
    if not (isinstance(sha, str) and _SHA.fullmatch(sha)):
        _bad(f"{name} has no SHA-256 pin", stage)
    f = Path(folder) / name
    if f.is_symlink() or not f.is_file():
        _bad(f"product input {name} missing", stage, "BUILD_INPUT_MISSING")
    data = f.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha:
        _bad(f"product input {name} does not hash to its pin", stage, "BUILD_INPUT_HASH")
    return data


def _json(data: bytes, what: str, stage: str) -> dict:
    try:
        o = json.loads(data)
    except ValueError:
        o = None
    if not isinstance(o, dict):
        _bad(f"{what} is not a JSON object", stage)
    return o


def register_entries(reg: dict) -> int:
    return sum(len(reg.get(k) or []) for k in ("document_authorisations", "page_restrictions", "passage_restrictions"))


def load_pinned(spec: dict, folder: Path | None, stage: str = "S0") -> dict | None:
    """{plan, files: {release path: (source file name, bytes)}}, or None when the spec does not pin product inputs."""
    want = pin(spec)
    if want is None:
        if folder is not None:
            _bad(f"--product was given but the spec does not name {TOOL}", stage, "BUILD_INPUT_UNPINNED")
        return None
    if folder is None:
        _bad(f"the spec pins {TOOL}; pass --product <folder>", stage, "BUILD_INPUT_MISSING")
    raw = _read(folder, PLAN, want, stage)
    plan = _json(raw, PLAN, stage)
    parts = {k: plan[k] for k in _KEYS if k in plan}
    if plan.get("record_kind") != RECORD_KIND or plan.get("format") != FORMAT or set(plan) - set(_KEYS) - {"record_kind", "format", "owner_decision"}:
        _bad(f"{PLAN} is not {FORMAT}", stage)
    if not (isinstance(plan.get("owner_decision"), str) and plan["owner_decision"].strip()):
        _bad(f"{PLAN} must name the owner decision it rests on", stage)
    if isinstance(parts.get("meaning"), dict) and "batches" not in parts["meaning"]:
        _bad("provision-meaning vectors come with the record of the groups they were embedded in (batches, batches_sha256): without it a site "
             "embeds each text alone and refuses vectors made in groups; texts embedded alone are recorded as groups of one", stage)
    if not parts or any(not isinstance(v, dict) or set(v) != _KEYS[k] for k, v in parts.items()):
        _bad(f"{PLAN} names no component, or one with missing or unknown fields", stage)
    files, tables = {}, []

    if r := parts.get("register"):
        data = _read(folder, r["file"], r["sha256"], stage)
        reg = _json(data, "the quotation register", stage)
        if reg.get("format") not in REGISTER_FORMATS or not reg.get("owner_decision"):
            _bad("the quotation register has an unknown format or names no owner decision", stage)
        counts = r["not_applied"]
        if type(r["entries"]) is not int or register_entries(reg) != r["entries"]:
            _bad("the quotation register does not hold the declared number of entries", stage)
        if not isinstance(counts, dict) or any(type(n) is not int or n < 0 for n in counts.values()) or sum(counts.values()) > r["entries"]:
            _bad("not_applied must count refused register entries by reason", stage)
        files[REGISTER_PATH] = (r["file"], data)

    if p := parts.get("profile"):
        data = _read(folder, p["file"], p["sha256"], stage)
        prof = _json(data, "the research profile", stage)
        if prof.get("format") != PROFILE_FORMAT or not isinstance(prof.get("settings"), dict) or not isinstance(prof.get("tables"), dict):
            _bad(f"the research profile is not {PROFILE_FORMAT}", stage)
        needs = " ".join(prof.get("requires_set") or [])
        for key, part in (("Quotation:PolicyFile", "register"), ("Meaning:VectorsFile", "meaning")):
            if key in needs and part not in parts:
                _bad(f"the research profile needs the {part}, which is not among the product inputs", stage)
        files[f"{PROFILE_DIR}/profile.json"] = (p["file"], data)
        for name, t in sorted(prof["tables"].items()):
            if not isinstance(t, dict) or set(t) != {"file", "sha256"} or t["file"] == "profile.json" or t["file"] in tables:
                _bad(f"profile table {name} must be one distinct file with its SHA-256", stage)
            files[f"{PROFILE_DIR}/{t['file']}"] = (t["file"], _read(folder, t["file"], t["sha256"], stage))
            tables.append(t["file"])

    if v := parts.get("meaning"):
        data = _read(folder, v["file"], v["sha256"], stage)
        dim, entries, issues = verification.read_mimvec(data)
        if issues or not entries:
            _bad("provision-meaning vectors: " + (issues[0] if issues else "the file is empty"), stage)
        if v["model_sha256"] not in {m["sha256"] for m in spec["inputs"]["models"] if m["role"] == "EMBEDDER"}:
            _bad("provision-meaning vectors were made with a model the spec does not pin as EMBEDDER", stage)
        if type(v["max_tokens"]) is not int or v["max_tokens"] < 1:
            _bad("max_tokens must be a positive integer", stage)
        if not (isinstance(v["tokenizer_sha256"], str) and _SHA.fullmatch(v["tokenizer_sha256"])):
            _bad("provision-meaning vectors need the tokenizer's SHA-256", stage)
        if v["pooling"] not in verification.POOLINGS or not all(isinstance(v[k], str) for k in ("passage_prefix", "query_prefix")):
            _bad("provision-meaning vectors need the pooling (mean or cls) and the prefixes they were made with", stage)
        files[f"{MEANING_DIR}/meaning.mvs"] = (v["file"], data)
        groups = _read(folder, v["batches"], v["batches_sha256"], stage)
        if why := batches_issue(_json(groups, "the record of embedding groups", stage), v["model_sha256"], v["max_tokens"], {k for k, _ in entries}):
            _bad("the record of embedding groups: " + why, stage)
        files[f"{MEANING_DIR}/batches.json"] = (v["batches"], groups)
    return {"plan": plan, "plan_bytes": raw, "files": files}


def batches_issue(rec: dict, model: str, max_tokens: int, own: set[bytes]) -> str | None:
    """What a site would refuse in the record of embedding groups (EmbeddingBatches.Parse), as far as the vectors alone show it. That each
    further text belongs to a document of the library is checked by the site; the disclosure gate reads the texts before signing."""
    batches, others = rec.get("batches"), rec.get("others")
    if rec.get("format") != BATCHES_FORMAT or not isinstance(batches, list) or not isinstance(others, dict):
        return f"it is not {BATCHES_FORMAT}"
    if rec.get("model_sha256") != model or rec.get("max_tokens") != max_tokens:
        return "made with another model or length"
    for k, o in others.items():
        if not isinstance(o, dict) or not all(isinstance(o.get(f), str) and o[f] for f in ("doc", "why", "text")):
            return "a further text does not name its document and why it left the library"
        if hashlib.sha256(f"{model}|{max_tokens}|{o['text']}".encode("utf-8")).hexdigest()[:32] != k or bytes.fromhex(k) in own:
            return "a further text does not have the key it is listed under, or has a vector"
    if len(others) > len(own) // OTHERS_ONE_IN:
        return "too many texts that are not of this library"
    known, seen = {k.hex() for k in own} | others.keys(), set()
    for g in batches:
        if not isinstance(g, list) or not 0 < len(g) <= MAX_BATCH:
            return "a group is empty or too large"
        for k in g:
            if not isinstance(k, str) or k not in known or k in seen:
                return "a group names an unknown text, or one that stands in another group"
            seen.add(k)
    return None if known <= seen else "a text stands in no group"


def inventory(product: dict) -> list[dict]:
    """The S1 rows of these files; `path` is where the release carries them, never a path on the build machine."""
    rows = [("plan", PLAN, product["plan_bytes"])] + [(rel, name, data) for rel, (name, data) in product["files"].items()]
    return [{"name": PREFIX + rel, "path": name, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)} for rel, name, data in rows]


def tree_files(inp) -> dict[str, bytes]:
    """What the S4 tree carries, and so what the disclosure pre-check reads: everything but the vectors and the record of their groups
    (an accelerator like them; the disclosure gate reads it with the whole release before signing)."""
    return {n[len(PREFIX):]: inp.local(n) for n in inp._loc
            if n.startswith(PREFIX) and n != PREFIX + "plan" and not n.startswith(PREFIX + MEANING_DIR)}


def require_true_labels(reg: dict, derived_text: list[dict]) -> None:
    """Every page that serves a correction must say so, and no other page may: a register made for an earlier library says otherwise."""
    try:
        held = register_fit.pages_of(derived_text)
    except ValueError as e:
        _bad(str(e), "S4")
    wrong = [f for f in register_fit.check(reg, held) if f[0] in register_fit.LABELS]
    if wrong:
        _bad(f"REGISTER_LABELS: {len(wrong)} pages carry the wrong label of their text's origin, first {wrong[0]}", "S4")


def require_library_fit(derived_text: list[dict], repo: Path = REPO, fixture: bool = False) -> None:
    """The library is built with the program of this commit: a repair and the corrected pages it needs come together or not at all.
    `fixture`: a made-up library of the offline mirror may lack the documents, never hold them wrongly."""
    try:
        repairs = library_fit.load((repo / library_fit.RULES).read_bytes())
    except (OSError, ValueError) as e:
        _bad(f"LIBRARY_FIT: {e}", "S4")
    wrong = library_fit.check(repairs, library_fit.in_source(repairs, repo), derived_text)
    wrong = [f for f in wrong if not (fixture and f[0] == "DOCUMENT_NOT_HELD")]
    if wrong:
        _bad(f"LIBRARY_FIT: {len(wrong)} findings, first {wrong[0]}", "S4")


def accelerator_files(inp) -> dict[str, bytes]:
    name = f"{PREFIX}{MEANING_DIR}/meaning.mvs"
    if name not in inp._loc:
        return {}
    data, v = inp.local(name), json.loads(inp.local(PREFIX + "plan"))["meaning"]
    dim, _, _ = verification.read_mimvec(data)
    groups = f"{MEANING_DIR}/batches.json"
    return {f"{MEANING_DIR}/meaning.mvs": data, groups: inp.local(PREFIX + groups),
            f"{MEANING_DIR}/params.json": json_pretty(verification.meaning_params(
                v["model_sha256"], v["tokenizer_sha256"], dim, v["max_tokens"], v["pooling"], v["passage_prefix"], v["query_prefix"]))}


def components(inp, rel: Path, file_entries, concat_digest, tool) -> list[dict]:
    """The manifest entries, computed from the files in the release `rel`."""
    if PREFIX + "plan" not in inp._loc:
        return []
    plan, out = json.loads(inp.local(PREFIX + "plan")), []

    def auth(cid, kind, fmt, files, count, verify, **kw):
        out.append({"component_id": cid, "kind": kind, "format": fmt, "authority": "AUTHORITATIVE", "transport": "FULL", "files": files,
                    "result_digest": concat_digest(rel, [f["path"] for f in files]), "result_count": count, "source_digest": None, "builder": None,
                    "model_sha256": None, "disk_budget_bytes": None, "fallback": "REFUSE_RELEASE", "verify": verify, **kw})
    if "register" in plan:
        fmt = json.loads((rel / REGISTER_PATH).read_bytes())["format"]
        auth("quotation-register", KINDS[0], fmt, file_entries(rel, REGISTER_PATH), plan["register"]["entries"],
             ["SHA256_EACH_FILE", "RESULT_DIGEST", "RESTRICTED_REGISTER", "REGISTER_BOUND_TO_COPIES"], not_applied=plan["register"]["not_applied"])
    if "profile" in plan:
        files = file_entries(rel, PROFILE_DIR)
        auth("research-profile", KINDS[1], PROFILE_FORMAT, files, len(files),
             ["SHA256_EACH_FILE", "RESULT_DIGEST", "PROFILE_SETTINGS_CLOSED", "PROFILE_TABLES_BOUND"])
    if "meaning" in plan:
        v, files = plan["meaning"], file_entries(rel, MEANING_DIR)
        _, entries, issues = verification.read_mimvec((rel / MEANING_DIR / "meaning.mvs").read_bytes())
        if issues:
            _bad("provision-meaning vectors: " + issues[0], "S7")
        out.append({"component_id": "provision-meaning", "kind": KINDS[2], "format": "MIMVEC01", "authority": "ACCELERATOR", "transport": "FULL",
                    "files": files, "result_digest": digests.vector_pack_digest(entries), "result_count": len(entries),
                    "source_digest": verification.vector_pack_source_digest(v["model_sha256"], v["max_tokens"], [k for k, _ in entries]),
                    "builder": tool("provision-meaning-vectors"), "model_sha256": v["model_sha256"], "disk_budget_bytes": sum(f["bytes"] for f in files),
                    "fallback": "SERVE_LEXICAL_ONLY", "verify": ["SHA256_EACH_FILE", "RESULT_DIGEST", "SOURCE_DIGEST_EQUALS_SITE",
                                                                  "VECTOR_TRAILER", "VECTOR_KEYS_RECOMPUTED", "VECTOR_SPOT_REEMBED"]})
    return out


def accounting(spec: dict, shipped: set[str]) -> list[dict]:
    if minor(spec) < 2:
        return []
    return [{"kind": k, "status": "SHIPPED" if k in shipped else "NOT_APPLICABLE",
             "reason": "shipped in this release" if k in shipped else "not part of this release"} for k in KINDS]
