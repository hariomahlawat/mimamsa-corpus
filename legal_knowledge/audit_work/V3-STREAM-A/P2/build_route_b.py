"""V3 Stream A P2-2: route B producer generation for the Cycle 14 copies that are Cycle 15 v7 candidates.

Builds a strict contract 2.1 exchange (identities, anchors, relationships, taxonomy, admissions, reviewed_records,
GENERATION.json) plus typed gate-receipt artefacts (registers/receipts/<sha256>.json) for every eligible admission,
validated with the in-repo reference (mimamsa_contract.c16: rules.exchange_issues strict, receipts.resolve_receipts
with the reference site recomputation). Nothing is uploaded, admitted to a release or promoted: the output is staged
on scratch for review (H-G2) and for the P2-6 HF branch write.

Evidence reuse (nothing re-done): bytes from the P1 pinned read at f8a46dfa (C: cache, content-addressed); page text
from the v7 package pages.jsonl.gz, re-serialised by the build's own page_format.rederive and checked page by page
against the v7 page_text_sha256; restricted register config/restricted_material.json.

Gate rules (contract section 10), fail closed: an item is ADMITTED only when every mandatory gate PASSes with a typed
receipt. G07: any embedded image keeps the copy held (images are inventoried, none is read or called decorative).
G08: AFT judgments are relevant by definition (owner brief, pipeline step 3); HC/SC relevance is NOT_RUN (a keyword
signal alone is never PASS) until a recorded decision exists (P2-3). Non-official carriers are held.

Run (paths are local and passed as arguments; none is committed):
  python -I build_route_b.py --repo <REPO> --index <pinned index json> --cas <cas dir> --v7-records <file>
         --v7-pages <file> --out <stage dir> --register-out <REPO>/.../P2/ROUTE_B_REGISTER.jsonl [--check]

Successor mode (WP-2, finding F-1C; tool version 1.1.0): `--successor-of <predecessor GENERATION.json>
--predecessor-hf-revision <rev>` builds a NEW generation (new corpus_generation_id, the predecessor untouched) from
the same inputs and the same gate rules, with two differences only: (1) the page-rederive derivative is staged as
derivatives/<derivative sha256[:2]>/<derivative sha256>.txt, the B01 section 1 layout the central build and the site
read by hash (version 1.0.0 named it by the SOURCE COPY sha256, so no consumer found it by its hash); (2) every
identity's provenance.processing_history records how each declared derivative was produced (tool, configuration,
input and output sha256). The manifest pins the predecessor. Without these options the tool behaves exactly as 1.0.0.

D-3 successor mode (owner decisions D-3, D-4, D-5 and R2 of 2026-12-08; tool version 1.2.0): `--d3-successor
--successor-of <95dfc4c6 GENERATION.json> --predecessor-hf-revision <rev> --original-generation <e4732b81
GENERATION.json> --original-hf-revision <rev> --input-repo <REPO> --input-commit <sha>` builds a NEW generation from the
same population and decisions, with:
  (1) G06 rule 2.0 (gate definition in the admission revision record, producer-scoped rule set
      streama-route-b-admission 1.2, owner decision Q2 of 2026-12-09): for every eligible
      copy, G06 binds the derivative the document actually serves (G06_SELECTION_RULE). Where that differs from the
      derivative G06 rule 1.0 bound (the page-OCR derivative chosen because the native text layer is unreadable), the
      copy gets a new admission revision whose G06 receipt (revision 2, rule 2.0) supersedes the rule 1.0 receipt;
  (2) native derivative provenance preserved: the native page-rederive derivative stays declared, staged and verified
      by its rule 1.0 receipt, and its processing step records that it is retained and why it is not served;
  (3) the extraction runtime (PyMuPDF and MuPDF versions of the run) in GENERATION.json pinned_inputs.tools, and the
      run refused unless PyMuPDF is the pinned 1.26.6 (D-5, R2);
  (4) a machine-readable succession record (predecessor 95dfc4c6, original e4732b81; D-4) in the producer
      configuration that GENERATION.json and every receipt bind by config_sha256, published content-addressed at
      producer_config/<sha256>.json, and both predecessors pinned in pinned_inputs.hf;
  (5) every repository input read from git blobs at --input-commit (`git show <commit>:<path>`), never the working
      tree; a working-tree file passed for a pinned input is refused unless its bytes equal the blob (D-5).
Tool version 1.2.1 (owner decisions Q1-Q4 of 2026-12-09): identical to 1.2.0 except that the admission revision's rule
set is the producer-scoped `streama-route-b-admission` 1.2 (Q2 option B) instead of `c16-admission` 1.2, the reason
text names it, and the generation id date is 20261209. The version enters the generation id, so the relabelled
generation never reuses the id of the unpublished 1.2.0 preparation (CG-20261208-streama-c14-ef6a2cc9).
"""
from __future__ import annotations

import argparse
import collections
import gzip
import hashlib
import io
import json
import re
import subprocess
import sys
import urllib.parse
from pathlib import Path

HF_REPO = "hariomahlawat/mimamsa-corpus"
HF_REVISION = "f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9"
C21 = "mimamsa-corpus-contract/2.1"
TOOL = {"name": "v3-streamA-route-b", "version": "1.0.0"}
SUCCESSOR_TOOL_VERSION = "1.1.0"           # successor mode (WP-2): derivatives by their own sha256, processing history
SUCCESSOR_DATE = "20261207"
PAGE_REDERIVE_TOOL = ("mimamsa_kbuild.page_rederive", "mimamsa-kbuild-page-rederive/1")
PAGE_OCR_TOOL = ("v3a-image-ocr-pages", "image_ocr.py pages")
DERIV_PIPE = ("c15-candidate-v7-pagelist", "page-rederive-1")   # v7 page text, re-serialised to [[page N]]
PAGE_OCR_PIPE = ("v3a-page-ocr", "tesseract-eng-psm1-300dpi-1")  # image_ocr.py pages, [[page N]]
OFFICIAL_HOSTS = {"aftrbghy.nic.in": "ISSUING_AUTHORITY"}
RECEIPT_KINDS = {"G01_HASH_VERIFIED": "HASH_REDOWNLOAD", "G02_FORMAT_DETECTED": "FORMAT_DETECTION",
                 "G03_RESTRICTED_REGISTER": "REGISTER_CHECK", "G04_ACCESS_MARKING_REVIEWED": "MARKING_SCREEN",
                 "G05_IDENTITY_RECORD_VALID": "IDENTITY_VALIDATION", "G06_TEXT_DERIVATIVE_VERIFIED": "DERIVATIVE_VERIFICATION",
                 "G07_EMBEDDED_IMAGES_ACCOUNTED": "IMAGE_ACCOUNTING", "G08_RELEVANCE_ASSESSED": "RELEVANCE_DECISION",
                 "G09_DUPLICATE_RESOLVED": "DUPLICATE_RESOLUTION", "G10_SCHEMA_VALID": "SCHEMA_VALIDATION"}
ASSERTED = {"MARKING_SCREEN", "RELEVANCE_DECISION", "DUPLICATE_RESOLUTION"}
GATES = list(RECEIPT_KINDS)
MARKING_ANY_PAGE = re.compile(r"^[ \t]*(for official use only|restricted|confidential|secret)[ \t]*$", re.I | re.M)
REVIEWER = "claude-streamA-relevance-review"
REVIEW_CODES = {"RELEVANT": {"R1", "R2", "R3"}, "NOT_RELEVANT": {"N1", "N2", "N3", "N4"}, "BORDERLINE": {"B1", "B2", "B3", "B4"}}
AFT_BASIS = ("Owner brief (CLAUDE.md, Processing pipeline step 3): AFT judgments are relevant by definition; "
             "copy acquired from the AFT Regional Bench Guwahati judgment listing (aftrbghy.nic.in/judgements.asp)")


# ---- D-3 successor mode (tool 1.2.1; 1.2.0 was the unpublished c16-admission-labelled preparation)
D3_TOOL_VERSION = "1.2.1"
D3_DATE = "20261209"
PYMUPDF_PIN = "1.26.6"                       # D-5: the version every Stream A producer run used; the site emulates it
G06_RULE_V1 = ("streama-route-b-g06", "1.0")
G06_RULE_V2 = ("streama-route-b-g06", "2.0")
RULE_SET_V11 = {"id": "c16-admission", "version": "1.1"}
# owner decision Q2 (2026-12-09, option B): the D-3 admission revision is issued under a producer-scoped rule set, not
# a contract-wide C16 name; the predecessor's revisions keep c16-admission 1.1 unchanged
RULE_SET_V12 = {"id": "streama-route-b-admission", "version": "1.2"}
G06_SELECTION_RULE = (
    "G06 rule 2.0 (owner decision D-3, 2026-12-08): G06 binds the text derivative the document actually serves. Served "
    "derivative: the page-OCR derivative (v3a-page-ocr/tesseract-eng-psm1-300dpi-1) where route B declares it because "
    "the native text layer is unreadable (vocabulary overlap with the complete 300-dpi page OCR below 0.5); otherwise "
    "the page-rederive derivative (c15-candidate-v7-pagelist/page-rederive-1). G06 PASS: the served derivative's bytes "
    "hash to the receipt's derivative_sha256, split into exactly one [[page N]] unit per physical page with text on at "
    "least one, and the receipt lists each unit's sha256; for page-rederive every unit also equals the v7 "
    "page_text_sha256; for page OCR the bytes are the pinned page-OCR register's text with no failed page. Non-served "
    "derivatives stay declared with their processing history (native provenance).")
SERVED_TAG = "G06 rule 2.0: served derivative. "
RETAINED_TAG = "G06 rule 2.0: retained, not served. "
P2_REL = "legal_knowledge/audit_work/V3-STREAM-A/P2/"
PINNED_REPO_INPUTS = {
    "restricted_register": "config/restricted_material.json",
    "page_rederive_config": "app/kbuild/config/page_rederive.json",
    "binary_register": "legal_knowledge/audit_work/V3-STREAM-A/P1/BINARY_REGISTER.jsonl",
    "relevance_decisions": P2_REL + "RELEVANCE_DECISIONS.jsonl",
    "decorative_images": P2_REL + "DECORATIVE_IMAGES.json",
    "image_ocr": P2_REL + "IMAGE_OCR_REGISTER.jsonl",
    "image_ocr_summary": P2_REL + "IMAGE_OCR_SUMMARY.json",
    "page_ocr": P2_REL + "PAGE_OCR_REGISTER.jsonl",
    "page_ocr_summary": P2_REL + "PAGE_OCR_SUMMARY.json",
}


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def git_blob(repo: Path, commit: str, path: str) -> bytes:
    """The committed bytes of a repository input (`git show <commit>:<path>`), independent of the checkout."""
    r = subprocess.run(["git", "-C", str(repo), "show", f"{commit}:{path}"], capture_output=True)
    if r.returncode != 0:
        raise SystemExit(f"pinned input {path} not found at {commit[:12]}")
    return r.stdout


def pinned_input(repo: Path, commit: str, path: str, given: str | None = None) -> bytes:
    """D-5: a pinned repository input is its git blob at the input commit. A file passed explicitly (e.g. a working-tree
    copy) is accepted only when its bytes equal that blob; a CRLF working-tree rendering is refused."""
    b = git_blob(repo, commit, path)
    if given is not None and Path(given).read_bytes() != b:
        raise SystemExit(f"pinned input {path}: the file given differs from its git blob at {commit[:12]} "
                         "(working-tree rendering, e.g. CRLF?); producer inputs are read from git blobs")
    return b


def extraction_runtime(pymupdf_mod) -> list[dict]:
    """GENERATION.json pinned_inputs.tools entries of the run's extraction runtime (owner R2; importer
    pdf_images.extraction_runtime_state reads exactly these two names)."""
    return [{"name": "PyMuPDF", "version": pymupdf_mod.VersionBind, "commit": None, "config_sha256": None},
            {"name": "MuPDF", "version": pymupdf_mod.VersionFitz, "commit": None, "config_sha256": None}]


def served_derivative(ident: dict) -> dict | None:
    """G06 rule 2.0 selection from the identity: the page-OCR derivative where declared, else the page-rederive one."""
    ders = ident.get("text_derivatives") or []
    return (next((d for d in ders if d["pipeline_name"] == PAGE_OCR_PIPE[0]), None)
            or next((d for d in ders if d["pipeline_name"] == DERIV_PIPE[0]), None))


def crlf(b: bytes) -> bytes:
    return b.replace(b"\n", b"\r\n")


def load_decorative(path: str | None, data: bytes | None = None) -> tuple[dict[str, str], bytes]:
    """The reviewed decorative-image register: image sha256 -> decorative_basis (P2/DECORATIVE_IMAGES.json)."""
    if not path:
        return {}, b""
    b = Path(path).read_bytes() if data is None else data
    d = json.loads(b)
    out = {e["image_sha256"]: e["decorative_basis"] for e in d["images"]}
    if len(out) != len(d["images"]) or any(len(v) < 3 or len(v) > 300 for v in out.values()):
        raise SystemExit("decorative register: duplicate image or basis length outside 3..300")
    return out, b


def load_image_ocr(register: str | None, summary: str | None, ocr_dir: str | None, *, register_bytes: bytes | None = None,
                   summary_bytes: bytes | None = None, accept_crlf_binding: bool = False):
    """The targeted image-OCR register (P2/IMAGE_OCR_REGISTER.jsonl, image_ocr.py): (copy sha, image sequence) -> row,
    the OCR configuration, the register bytes, and the OCR derivative bytes by sha256 (each re-hashed).
    accept_crlf_binding (D-3 mode, git-blob inputs): the committed summary pins the CRLF rendering of the committed LF
    register (WP-2 finding R-1); the binding is then checked through that deterministic rendering."""
    if not register:
        return {}, None, b"", {}
    rb = Path(register).read_bytes() if register_bytes is None else register_bytes
    s = json.loads(Path(summary).read_text(encoding="utf-8") if summary_bytes is None else summary_bytes.decode("utf-8"))
    if s["register_sha256"] != sha(rb) and not (accept_crlf_binding and s["register_sha256"] == sha(crlf(rb))):
        raise SystemExit("image OCR summary does not belong to this register")
    rows, texts = {}, {}
    for line in rb.decode("utf-8").splitlines():
        d = json.loads(line)
        rows[(d["copy_sha256"], d["image_sequence"])] = d
        o = d["ocr_derivative_sha256"]
        if o and o not in texts:
            b = (Path(ocr_dir) / o[:2] / f"{o}.txt").read_bytes()
            if sha(b) != o:
                raise SystemExit(f"image OCR derivative {o[:12]} does not re-hash")
            texts[o] = b
    return rows, s["configuration"], rb, texts


def load_page_ocr(register: str | None, summary: str | None, ocr_dir: str | None, *, register_bytes: bytes | None = None,
                  summary_bytes: bytes | None = None):
    """The whole-copy page-OCR register (P2/PAGE_OCR_REGISTER.jsonl, image_ocr.py pages): copy sha -> row (with the
    page-OCR text bytes, re-hashed), the OCR configuration and the register bytes."""
    if not register:
        return {}, None, b""
    rb = Path(register).read_bytes() if register_bytes is None else register_bytes
    s = json.loads(Path(summary).read_text(encoding="utf-8") if summary_bytes is None else summary_bytes.decode("utf-8"))
    if s["register_sha256"] != sha(rb):
        raise SystemExit("page OCR summary does not belong to this register")
    rows = {}
    for line in rb.decode("utf-8").splitlines():
        d = json.loads(line)
        o = d["page_ocr_sha256"]
        b = (Path(ocr_dir) / o[:2] / f"{o}.txt").read_bytes()
        if sha(b) != o:
            raise SystemExit(f"page OCR text {o[:12]} does not re-hash")
        rows[d["copy_sha256"]] = {**d, "text": b}
    return rows, s["configuration"], rb


WORD3 = re.compile(r"[a-z]{3,}")
NATIVE_UNREADABLE_OVERLAP = 0.5


def vocabulary_overlap(a: str, b: str) -> float:
    """Jaccard overlap of the lower-case words (3+ letters) of two texts. Native text layers that are readable share
    most words with a 300-dpi page OCR of the same pages (>= 0.8 on the P2 population); font-encoding-garbled layers
    share almost none (< 0.3). The measured distribution is bimodal; the threshold 0.5 sits in the gap."""
    x, y = set(WORD3.findall(a.lower())), set(WORD3.findall(b.lower()))
    return len(x & y) / len(x | y) if x | y else 0.0


def image_state(copy_sha: str, seq: int, img_sha: str, decorative: dict[str, str], ocr: dict) -> tuple[str, str | None]:
    if img_sha in decorative:
        return "NOT_REQUIRED_DECORATIVE", None
    row = ocr.get((copy_sha, seq))
    if row is None or row["image_sha256"] != img_sha:
        return "NOT_RUN", None
    if row["error"] or not row["ocr_derivative_sha256"]:
        return "FAILED", None
    return "DONE", row["ocr_derivative_sha256"]


def site_occurrences(original: bytes, decorative: dict[str, str], ocr: dict | None = None) -> list[dict]:
    """Reference site recomputation for G07: re-read every embedded image of the original in page order (the same
    enumeration as the producer) and apply the pinned decorative register and the pinned image-OCR register (DONE
    only where that register holds an OCR derivative for exactly this occurrence and image bytes)."""
    import pymupdf
    h = sha(original)
    occ = []
    with pymupdf.open(stream=original, filetype="pdf") as pdf:
        for pg in pdf:
            for x in pg.get_images(full=True):
                try:
                    ib = pdf.extract_image(x[0])["image"]
                except Exception:   # noqa: BLE001
                    ib = b""
                s = sha(ib)
                st, od = image_state(h, len(occ) + 1, s, decorative, ocr or {})
                occ.append({"image_sequence_id": f"IMG:{h}:{len(occ) + 1}", "image_sha256": s,
                            "ocr_state": st, "ocr_derivative_sha256": od})
    return occ


def derivative_paths(texts: dict[str, bytes], *, by_own_sha256: bool) -> dict[str, bytes]:
    """Staged paths of the page-rederive derivatives ({source copy sha256: bytes}). 1.0.0 named each file by the SOURCE
    COPY sha256; the B01 section 1 layout (successor mode) names it by the derivative's own sha256, which is what the
    G06 receipt, the central build (S1) and the site look up."""
    if not by_own_sha256:
        return {f"derivatives/{h[:2]}/{h}.txt": d for h, d in texts.items()}
    out = {}
    for d in texts.values():
        s = sha(d)
        out[f"derivatives/{s[:2]}/{s}.txt"] = d
    return out


def successor_generation_id(input_bytes: bytes, predecessor_manifest: bytes, version: str, date: str = SUCCESSOR_DATE,
                            earlier: tuple[bytes, ...] = ()) -> str:
    """A successor never reuses an id: the predecessor manifest bytes (and those of any earlier generation it
    succeeds) and the tool version enter the hash."""
    gid = f"CG-{date}-streama-c14-{sha(input_bytes + predecessor_manifest + b''.join(earlier) + version.encode())[:8]}"
    if gid in {json.loads(m).get("corpus_generation_id") for m in (predecessor_manifest, *earlier)}:
        raise SystemExit("successor generation id equals a predecessor's")
    return gid


def git_head(repo: Path) -> str:
    return subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    for k in ("repo", "index", "cas", "v7-records", "v7-pages", "out", "register-out"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--relevance-decisions", help="P2-3 item-level relevance decisions (JSONL); applied as revision 2")
    ap.add_argument("--decorative-images", help="reviewed decorative-image register (P2/DECORATIVE_IMAGES.json)")
    ap.add_argument("--image-ocr", help="targeted image-OCR register (P2/IMAGE_OCR_REGISTER.jsonl)")
    ap.add_argument("--image-ocr-summary", help="its summary (P2/IMAGE_OCR_SUMMARY.json, holds the OCR configuration)")
    ap.add_argument("--image-ocr-dir", help="directory of the content-addressed image OCR derivatives")
    ap.add_argument("--page-ocr", help="whole-copy page-OCR register (P2/PAGE_OCR_REGISTER.jsonl)")
    ap.add_argument("--page-ocr-summary", help="its summary (P2/PAGE_OCR_SUMMARY.json)")
    ap.add_argument("--page-ocr-dir", help="directory of the content-addressed page-OCR texts")
    ap.add_argument("--check", action="store_true", help="rebuild in memory and compare with the staged output")
    ap.add_argument("--successor-of", help="predecessor GENERATION.json: build a successor generation (WP-2, tool 1.1.0)")
    ap.add_argument("--predecessor-hf-revision", help="HF revision at which the predecessor generation is preserved")
    ap.add_argument("--d3-successor", action="store_true", help="D-3 successor mode (tool 1.2.1; see module docstring)")
    ap.add_argument("--original-generation", help="D-3: GENERATION.json of the original generation (e4732b81)")
    ap.add_argument("--original-hf-revision", help="D-3: HF revision at which the original generation is preserved")
    ap.add_argument("--input-repo", help="D-3: git repository whose blobs at --input-commit are the pinned inputs")
    ap.add_argument("--input-commit", help="D-3: commit of the pinned repository inputs (and of the producer)")
    a = ap.parse_args(argv)
    pred_bytes = Path(a.successor_of).read_bytes() if a.successor_of else b""
    pred = json.loads(pred_bytes) if pred_bytes else None
    if pred is not None and (pred.get("contract") != C21 or not re.fullmatch(r"[0-9a-f]{40}", a.predecessor_hf_revision or "")):
        raise SystemExit("--successor-of needs a contract 2.1 GENERATION.json and --predecessor-hf-revision (40-hex)")
    d3 = bool(a.d3_successor)
    orig_bytes, orig = b"", None
    if d3:
        if pred is None or not a.original_generation or not re.fullmatch(r"[0-9a-f]{40}", a.original_hf_revision or "") \
                or not re.fullmatch(r"[0-9a-f]{40}", a.input_commit or ""):
            raise SystemExit("--d3-successor needs --successor-of, --predecessor-hf-revision, --original-generation, "
                             "--original-hf-revision and --input-commit (40-hex)")
        orig_bytes = Path(a.original_generation).read_bytes()
        orig = json.loads(orig_bytes)
        if orig.get("contract") != C21 or orig["corpus_generation_id"] == pred["corpus_generation_id"]:
            raise SystemExit("--original-generation must be another contract 2.1 generation")
    tool = ({**TOOL, "version": D3_TOOL_VERSION} if d3 else {**TOOL, "version": SUCCESSOR_TOOL_VERSION} if pred is not None
            else TOOL)
    repo = Path(a.repo)
    in_repo = Path(a.input_repo or a.repo)
    blobs: dict[str, bytes] = {}
    if d3:
        given = {"relevance_decisions": a.relevance_decisions, "decorative_images": a.decorative_images,
                 "image_ocr": a.image_ocr, "image_ocr_summary": a.image_ocr_summary, "page_ocr": a.page_ocr,
                 "page_ocr_summary": a.page_ocr_summary}
        blobs = {k: pinned_input(in_repo, a.input_commit, p, given.get(k)) for k, p in PINNED_REPO_INPUTS.items()}
        g = lambda k: "git:" + PINNED_REPO_INPUTS[k]  # noqa: E731 (truthy label of a blob input)
        decorative, deco_bytes = load_decorative(g("decorative_images"), blobs["decorative_images"])
        ocr, ocr_cfg, ocr_bytes, ocr_texts = load_image_ocr(g("image_ocr"), g("image_ocr_summary"), a.image_ocr_dir,
                                                            register_bytes=blobs["image_ocr"],
                                                            summary_bytes=blobs["image_ocr_summary"], accept_crlf_binding=True)
        pocr, pocr_cfg, pocr_bytes = load_page_ocr(g("page_ocr"), g("page_ocr_summary"), a.page_ocr_dir,
                                                   register_bytes=blobs["page_ocr"], summary_bytes=blobs["page_ocr_summary"])
    else:
        decorative, deco_bytes = load_decorative(a.decorative_images)
        ocr, ocr_cfg, ocr_bytes, ocr_texts = load_image_ocr(a.image_ocr, a.image_ocr_summary, a.image_ocr_dir)
        pocr, pocr_cfg, pocr_bytes = load_page_ocr(a.page_ocr, a.page_ocr_summary, a.page_ocr_dir)
    sys.path[:0] = [str(repo / "app" / "contract"), str(repo / "app" / "kbuild"), str(repo)]
    import pymupdf
    from mimamsa_contract.c16 import adapters, canonical, receipts, rules
    from mimamsa_contract.c16.evidence import split_pages
    from mimamsa_contract.restricted import register_from_bytes
    from mimamsa_kbuild import page_format
    if d3 and pymupdf.VersionBind != PYMUPDF_PIN:
        raise SystemExit(f"D-3 successor mode needs PyMuPDF {PYMUPDF_PIN} (pinned, D-5); this runtime has {pymupdf.VersionBind}")

    UNRES = adapters.UNRESOLVED
    reg_bytes = blobs["restricted_register"] if d3 else (repo / "config/restricted_material.json").read_bytes()
    register = register_from_bytes(reg_bytes)
    reg_sha = sha(reg_bytes)
    page_cfg_bytes = blobs["page_rederive_config"] if d3 else (repo / "app/kbuild/config/page_rederive.json").read_bytes()
    page_cfg = page_format.load_config(page_cfg_bytes)
    cfg = {"tool": tool, "hf": [HF_REPO, HF_REVISION], "page_rederive_config_sha256": sha(page_cfg_bytes),
           "marking_pattern": MARKING_ANY_PAGE.pattern,
           "image_rule": ("any embedded image holds the copy (G07 not run)" if not decorative else
                          "an embedded image holds the copy unless the reviewed decorative register names it (sha256 "
                          f"{sha(deco_bytes)[:16]}, {len(decorative)} images); G07 PASS only when every image is decorative"),
           "relevance_rule": "AFT relevant by definition; HC/SC NOT_RUN pending recorded decision",
           "relevance_review_rule": "P2-3 item-level review (RELEVANCE_REVIEW_CRITERIA.md) applied as admission revision 2"}
    if ocr_bytes:
        cfg["image_ocr_rule"] = (f"a content image is DONE when the pinned image-OCR register (sha256 {sha(ocr_bytes)[:16]}, "
                                 f"configuration {ocr_cfg['configuration_sha256'][:16]}) holds its OCR derivative; an image "
                                 "OCR'd below the confidence threshold keeps the copy held for human review; image OCR text "
                                 "is screened for access markings (G04)")
        cfg["derivative_method_rule"] = ("pages with no PDF text layer whose text is C14 Tesseract OCR, and pages whose only "
                                         "text is an invisible OCR layer under a page image, make the derivative OCR_PAGE_IMAGE")
    if pred is not None and not d3:
        cfg["successor_rule"] = (f"successor of {pred['corpus_generation_id']} (GENERATION.json sha256 {sha(pred_bytes)[:16]}): "
                                 "same inputs and gate rules; page-rederive derivatives staged by their own sha256 "
                                 "(derivatives/<sha[:2]>/<sha>.txt, B01 section 1); processing history per derivative")
        # the predecessor reproduces byte for byte only under PyMuPDF 1.26.6 (WP-2 finding R-2): record the runtime
        cfg["pymupdf"] = pymupdf.VersionBind
    if d3:
        gen_ref = lambda m, mb, rev: {"corpus_generation_id": m["corpus_generation_id"],  # noqa: E731
                                      "generation_manifest_sha256": sha(mb), "hf_repo": HF_REPO, "hf_revision": rev,
                                      "path": f"legal_knowledge/producer_generations/{m['corpus_generation_id']}/GENERATION.json"}
        cfg["successor_rule"] = ("D-3 successor: same population, inputs and decisions as the predecessor; G06 rule 2.0 binds "
                                 "the served derivative (new admission revision where the bound derivative changes); "
                                 "derivatives by their own sha256; processing history per derivative; pinned inputs from "
                                 "git blobs")
        cfg["g06_rule"] = {"id": G06_RULE_V2[0], "version": G06_RULE_V2[1], "supersedes_version": G06_RULE_V1[1],
                           "admission_rule_set": RULE_SET_V12, "text": G06_SELECTION_RULE}
        # D-4: machine-readable predecessor pointers (this generation succeeds 95dfc4c6, which succeeded e4732b81)
        cfg["succession"] = {"predecessor_generation": gen_ref(pred, pred_bytes, a.predecessor_hf_revision),
                             "original_generation": gen_ref(orig, orig_bytes, a.original_hf_revision),
                             "supersedes": [pred["corpus_generation_id"], orig["corpus_generation_id"]],
                             "predecessors_retained": True,
                             "route_b_v1_records": {"records": 628, "cite_generation": orig["corpus_generation_id"],
                                                    "disposition": "left unchanged (owner decision D-4 option B); the "
                                                                   "cited generation is retained and pinned; this "
                                                                   "record points from it to this successor"}}
        cfg["pinned_inputs_source"] = "git blobs (git show <commit>:<path>) at the producer commit; never the working tree"
        if ocr_bytes and json.loads(blobs["image_ocr_summary"])["register_sha256"] != sha(ocr_bytes):
            cfg["image_ocr_register_binding"] = ("the committed image-OCR summary pins the CRLF rendering "
                                                 f"({sha(crlf(ocr_bytes))[:16]}) of the committed LF register blob "
                                                 f"({sha(ocr_bytes)[:16]}); checked through that rendering (WP-2 R-1)")
    config_sha = sha(canonical.canonical_bytes(cfg))
    OCR_IMAGE_CFG = None if not ocr_cfg else {
        "engine": ocr_cfg["engine"], "engine_version": ocr_cfg["engine_version"][:64], "languages": ocr_cfg["languages"],
        "dpi": ocr_cfg["dpi"], "page_segmentation_mode": str(ocr_cfg["psm"]), "preprocessing": ocr_cfg["preprocessing"],
        "config_sha256": ocr_cfg["configuration_sha256"]}
    PAGE_OCR_CFG = None if not pocr_cfg else {
        "engine": pocr_cfg["engine"], "engine_version": pocr_cfg["engine_version"][:64], "languages": pocr_cfg["languages"],
        "dpi": pocr_cfg["dpi"], "page_segmentation_mode": str(pocr_cfg["psm"]), "preprocessing": pocr_cfg["preprocessing"],
        "config_sha256": pocr_cfg["configuration_sha256"]}
    c14_desc = {"engine": "tesseract", "invocation": "tesseract stdin stdout -l eng (page pixmap)", "source":
                "C14 AFT screening, legal_knowledge/audit_work/C14-CA02-JUDICIAL/consolidation (branch "
                "corpus/c14-collection-discovery-20261126); engine version, dpi and confidence not recorded"}
    C14_OCR_CFG = {"engine": "tesseract", "engine_version": "unrecorded (C14 AFT screening)", "languages": ["eng"],
                   "dpi": None, "page_segmentation_mode": None, "preprocessing": [],
                   "config_sha256": sha(canonical.canonical_bytes(c14_desc))}

    def producer_cfg(producer: str) -> dict:
        # PDF metadata can decode to lone surrogates; keep only valid text (unencodable characters become U+FFFD)
        producer = "".join("�" if 0xD800 <= ord(ch) <= 0xDFFF else ch for ch in (producer or ""))
        d = {"engine": "pdf-producer-ocr-layer", "producer": producer or "unrecorded",
             "basis": "invisible (render mode 3) text layer written under the page image by the scanning software"}
        return {"engine": "pdf-producer-ocr-layer", "engine_version": (producer or "unrecorded")[:64], "languages": ["und"],
                "dpi": None, "page_segmentation_mode": None, "preprocessing": [], "config_sha256": sha(canonical.canonical_bytes(d))}

    # ---- inputs
    index = json.loads(Path(a.index).read_text(encoding="utf-8"))
    cas = Path(a.cas)
    v7_bytes = Path(a.v7_records).read_bytes()
    pages_bytes = Path(a.v7_pages).read_bytes()
    v7 = [json.loads(x) for x in v7_bytes.decode("utf-8").split("\n") if x.strip()]
    pages: dict[str, dict[int, str]] = {}
    with gzip.open(io.BytesIO(pages_bytes), "rt", encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                did, pg, text = json.loads(line)
                pages.setdefault(did, {})[int(pg)] = text
    population = set()
    bin_lines = (blobs["binary_register"].decode("utf-8").splitlines() if d3 else
                 open(repo / "legal_knowledge/audit_work/V3-STREAM-A/P1/BINARY_REGISTER.jsonl", encoding="utf-8"))
    for line in bin_lines:
        r = json.loads(line)
        if r["p1_outcome"] == "MKR2_ADMISSION_CANDIDATE" and "C15_V7_CANDIDATE" in r["memberships"]:
            population.add(r["sha256"])
    orig_path = {}
    for p, e in index.items():
        m = re.search(r"/([0-9a-f]{64})/([^/]+)$", p)
        if m and p.startswith("legal_knowledge/preservation/") and m.group(2) != "text.txt" and not m.group(2).endswith(".meta.json"):
            orig_path[m.group(1)] = p
    recs = [r for r in v7 if r["original_sha256"] in population]
    if len(recs) != len(population) or len(population) != 2383:
        raise SystemExit(f"population mismatch: v7 {len(recs)} / P1 {len(population)}")
    reviews, rev_bytes = {}, b""
    if a.relevance_decisions or d3:
        rev_bytes = blobs["relevance_decisions"] if d3 else Path(a.relevance_decisions).read_bytes()
        for line in rev_bytes.decode("utf-8").splitlines():
            if line.strip():
                d = json.loads(line)
                if d["decision"] not in REVIEW_CODES or d["criterion"] not in REVIEW_CODES[d["decision"]]:
                    raise SystemExit(f"bad review decision: {d}")
                if (d["doc_id"], d["sha256"]) in reviews:
                    raise SystemExit(f"duplicate review: {d['doc_id']}")
                reviews[(d["doc_id"], d["sha256"])] = d
    commit = git_head(repo)
    if d3 and commit != a.input_commit:
        raise SystemExit(f"producer commit {commit[:12]} is not the --input-commit {a.input_commit[:12]}")
    gen_id = f"CG-20261206-streama-c14-{sha(v7_bytes + pages_bytes + reg_bytes + page_cfg_bytes + rev_bytes + deco_bytes + ocr_bytes + pocr_bytes)[:8]}"
    if d3:
        gen_id = successor_generation_id(v7_bytes + pages_bytes + reg_bytes + page_cfg_bytes + rev_bytes + deco_bytes + ocr_bytes
                                         + pocr_bytes, pred_bytes, tool["version"], date=D3_DATE, earlier=(orig_bytes,))
    elif pred is not None:
        gen_id = successor_generation_id(v7_bytes + pages_bytes + reg_bytes + page_cfg_bytes + rev_bytes + deco_bytes + ocr_bytes
                                         + pocr_bytes, pred_bytes, tool["version"])
    used_reviews = set()

    identities, admissions, artefacts, register_rows, texts = [], [], {}, [], {}
    rule2_count = 0
    served_texts: dict[str, bytes] = {}          # D-3: copy sha -> served derivative where it is not the page-rederive one
    reasons_count = collections.Counter()
    for r in sorted(recs, key=lambda x: x["original_sha256"]):
        h, v7_id = r["original_sha256"], r["doc_id"]
        doc_id = v7_id.lower()
        data = (cas / h[:2] / h).read_bytes()
        holds, notes = [], []
        host = urllib.parse.urlsplit(r.get("source_url") or "").netloc.lower()
        is_aft = v7_id.startswith("AFT-GUW-") and host == "aftrbghy.nic.in"
        review = None if is_aft else reviews.get((doc_id, h))
        if review:
            used_reviews.add((doc_id, h))
        # G01 / G02
        g01 = sha(data) == h and orig_path.get(h) is not None
        magic = data[:5]
        g02 = magic.startswith(b"%PDF-")
        # derivative from v7 page list (G06)
        plist = pages.get(v7_id) or {}
        deriv = pmap = None
        g06_ok = False
        try:
            if plist:
                deriv, pmap, _ = page_format.rederive(page_list=plist, config=page_cfg)
        except ValueError as exc:
            notes.append(f"page re-derivation refused: {exc}")
        want = r.get("page_text_sha256") or []
        c14_ocr_pages, producer_ocr_pages = [], []
        with pymupdf.open(stream=data, filetype="pdf") as pdf:
            n = len(pdf)
            producer = (pdf.metadata or {}).get("producer") or ""
            imgs, textless_with_drawings = [], []
            for i, pg in enumerate(pdf, 1):
                page_imgs = pg.get_images(full=True)
                for x in page_imgs:
                    try:
                        ib = pdf.extract_image(x[0])
                        ibytes, ext = ib["image"], ib.get("ext")
                    except Exception:   # noqa: BLE001 - an unreadable image is still an occurrence
                        ibytes, ext = b"", None
                    imgs.append({"page": i, "sha256": sha(ibytes), "ext": ext, "w": x[2], "h": x[3], "size": len(ibytes)})
                if pmap is not None and not (pmap.get(i) or "").strip() and pg.get_drawings():
                    textless_with_drawings.append(i)
                # where the page text came from (derivative method): no native layer -> C14 OCR; an invisible layer
                # under a page image -> the scanning software's OCR
                if pmap is not None and len("".join((pmap.get(i) or "").split())) >= 50:
                    native = pg.get_text()
                    if len("".join(native.split())) < 50:
                        c14_ocr_pages.append(i)
                    elif page_imgs:
                        vis = inv = 0
                        for sp in pg.get_texttrace():
                            k = len(sp.get("chars", ()))
                            if sp.get("type") == 3 or sp.get("opacity", 1) == 0:
                                inv += k
                            else:
                                vis += k
                        if inv > vis:
                            producer_ocr_pages.append(i)
        if pmap is not None and n == r["page_count"] and set(pmap) == set(range(1, n + 1)) and len(want) == n \
                and all(sha(pmap[k].encode("utf-8")) == want[k - 1] for k in range(1, n + 1)):
            g06_ok = True
        units_with_text = sum(1 for k in (pmap or {}) if pmap[k].strip())
        if g06_ok and units_with_text == 0:
            g06_ok = False
            notes.append("derivative has no text on any page")
        # native text layer readable? (vocabulary overlap with the whole-copy page OCR, where that OCR was run)
        page_ocr = ov = None
        if deriv is not None and h in pocr:
            pr = pocr[h]
            ov = vocabulary_overlap(deriv.decode("utf-8"), pr["text"].decode("utf-8"))
            if ov < NATIVE_UNREADABLE_OVERLAP and pr["pages"] == n and not pr["failed_pages"]:
                page_ocr = pr
                notes.append(f"native text layer unreadable (font encoding): vocabulary overlap {ov:.2f} with the 300-dpi "
                             f"page OCR (threshold {NATIVE_UNREADABLE_OVERLAP}); the page-OCR derivative "
                             f"{pr['page_ocr_sha256'][:12]} (mean confidence {pr['mean_page_confidence']}) is the readable text")
                if pr["low_confidence_pages"]:
                    notes.append(f"page OCR below the confidence threshold on page(s) {pr['low_confidence_pages'][:20]}: "
                                 "human review required")
        # G04 (only meaningful when every page's content is in the screened text: no images, no textless drawings)
        for i, im in enumerate(imgs, 1):
            im["state"], im["ocr_sha"] = image_state(h, i, im["sha256"], decorative, ocr)
        done = [im for im in imgs if im["state"] == "DONE"]
        low = [i for i, im in enumerate(imgs, 1) if im["state"] == "DONE"
               and ocr[(h, i)].get("review_class", "HOLD_LOW_CONFIDENCE_TEXT" if ocr[(h, i)]["low_confidence"] else "OK")
               == "HOLD_LOW_CONFIDENCE_TEXT"]
        screened = [pmap[k] for k in (pmap or {})] + [ocr_texts[im["ocr_sha"]].decode("utf-8") for im in done] + (
            [page_ocr["text"].decode("utf-8")] if page_ocr else [])
        hits = sorted({m.group(1).strip() for t in screened for m in MARKING_ANY_PAGE.finditer(t)})
        content_imgs = [im for im in imgs if im["state"] in ("NOT_RUN", "FAILED")]
        deco_n = sum(1 for im in imgs if im["state"] == "NOT_REQUIRED_DECORATIVE")
        g04 = g06_ok and not content_imgs and not textless_with_drawings and not hits
        if low:
            notes.append(f"image OCR below the confidence threshold on {len(low)} image(s) (sequences "
                         f"{', '.join(map(str, low[:20]))}{'...' if len(low) > 20 else ''}): human review required")
        ocr_pages = c14_ocr_pages or producer_ocr_pages
        # G03
        reg_hit = register.match(sha256=h, doc_id=doc_id, path=orig_path.get(h)) or register.match_text(r.get("source_url") or "")
        # carriers
        # eCourts open-data S3 buckets are a third-party mirror of court-issued copies, not a government host
        carrier = OFFICIAL_HOSTS.get(host) or ("GOVERNMENT_HOSTED_COPY" if host.endswith((".gov.in", ".nic.in")) else
                                               "THIRD_PARTY_ARCHIVAL_FACSIMILE" if host.startswith(("indian-high-court-judgments.",
                                                                                                    "indian-supreme-court-judgments."))
                                               else "UNKNOWN")
        # decision
        if reg_hit:
            reasons_count["EXCLUDED_RESTRICTED"] += 1
            register_rows.append({"sha256": h, "v7_doc_id": v7_id, "decision": "EXCLUDED_RESTRICTED_LOCAL_ONLY"})
            continue                                        # never exported
        if not g01:
            holds.append("HELD_INTEGRITY_UNVERIFIED")
        if not g06_ok:
            holds.append("HELD_EXTRACTION_INCOMPLETE")
        if content_imgs or low or (page_ocr and page_ocr["low_confidence_pages"]):
            holds.append("HELD_OCR_REQUIRED")
        if textless_with_drawings:
            holds.append("HELD_EXTRACTION_INCOMPLETE")
        if hits:
            holds.append("HELD_ACCESS_MARKING_REVIEW")
        if carrier == "UNKNOWN":
            holds.append("HELD_IDENTITY_UNRESOLVED")
        if not is_aft:
            holds.append("HELD_RELEVANCE_UNRESOLVED")
        order = ["HELD_INTEGRITY_UNVERIFIED", "HELD_ACCESS_MARKING_REVIEW", "HELD_IDENTITY_UNRESOLVED", "HELD_OCR_REQUIRED",
                 "HELD_EXTRACTION_INCOMPLETE", "HELD_RELEVANCE_UNRESOLVED"]
        decision = next((d for d in order if d in holds), "ADMITTED_AS_PRIMARY")
        eligible = decision == "ADMITTED_AS_PRIMARY"
        reasons_count[decision] += 1
        # eligibility after the P2-3 relevance review (revision 2); the identity describes the copy as finally admitted
        final_eligible = eligible or bool(review and review["decision"] == "RELEVANT"
                                          and not set(holds) - {"HELD_RELEVANCE_UNRESOLVED"})

        # ---- identity
        dsha = sha(deriv) if deriv is not None else None
        image_list = [{"image_sequence_id": f"IMG:{h}:{i}", "sequence": i, "image_sha256": im["sha256"],
                       "location": {"kind": "PDF_PAGE_XOBJECT", "container_part": None, "pdf_page": im["page"],
                                    "body_order": i, "occurrence_ref": None, "relationship_id": None},
                       "mime_type": {"png": "image/png", "jpeg": "image/jpeg", "jpg": "image/jpeg", "tiff": "image/tiff",
                                     "tif": "image/tiff", "bmp": "image/bmp", "gif": "image/gif"}.get((im["ext"] or "").lower(),
                                                                                                     "application/octet-stream"),
                       "pixel_width": im["w"] or None, "pixel_height": im["h"] or None, "size_bytes": im["size"],
                       "ocr_state": im["state"], "ocr_derivative_sha256": im["ocr_sha"],
                       **({"decorative_basis": decorative[im["sha256"]]} if im["state"] == "NOT_REQUIRED_DECORATIVE" else {})}
                      for i, im in enumerate(imgs, 1)]
        ders = []
        if deriv is not None:
            methods = (["NATIVE_TEXT_LAYER"] if units_with_text > len(ocr_pages) else []) + (["OCR_PAGE_IMAGE"] if ocr_pages else [])
            ders.append({"derivative_id": f"{doc_id}@{DERIV_PIPE[0]}/{DERIV_PIPE[1]}", "pipeline_name": DERIV_PIPE[0],
                         "pipeline_version": DERIV_PIPE[1], "derivative_text_sha256": dsha,
                         "pagination_basis": "SOURCE_PHYSICAL", "methods": methods,
                         "ocr_config": (C14_OCR_CFG if c14_ocr_pages else producer_cfg(producer)) if ocr_pages else None,
                         "text_reliability": "not_assessed", "quoting_permitted": False,
                         "coverage": {"units_total": len(pmap), "units_with_text": units_with_text,
                                      "images_total": len(image_list), "images_text_extracted": len(done)}})
            if c14_ocr_pages and producer_ocr_pages:
                notes.append(f"derivative mixes C14 OCR pages ({len(c14_ocr_pages)}) and producer OCR-layer pages "
                             f"({len(producer_ocr_pages)}); ocr_config names the C14 OCR")
        if page_ocr:
            ptext = page_ocr["text"].decode("utf-8")
            ders.append({"derivative_id": f"{doc_id}@{PAGE_OCR_PIPE[0]}/{PAGE_OCR_PIPE[1]}", "pipeline_name": PAGE_OCR_PIPE[0],
                         "pipeline_version": PAGE_OCR_PIPE[1], "derivative_text_sha256": page_ocr["page_ocr_sha256"],
                         "pagination_basis": "SOURCE_PHYSICAL", "methods": ["OCR_PAGE_IMAGE"], "ocr_config": PAGE_OCR_CFG,
                         "text_reliability": "not_assessed", "quoting_permitted": False,
                         "coverage": {"units_total": page_ocr["pages"],
                                      "units_with_text": sum(1 for p in page_ocr["page_detail"] if p["words"]),
                                      "images_total": len(image_list), "images_text_extracted": len(done)}})
            if not ptext.strip():
                raise SystemExit(f"{doc_id}: empty page OCR chosen as the readable derivative")
        hf_path = orig_path.get(h)
        history = []
        if pred is not None:
            # successor: how each declared derivative was produced (contract processing_step; inputs/outputs by sha256)
            # D-3: each step also says whether its derivative is the served one (G06 rule 2.0) or retained, and why
            native_tag = "" if not d3 else (
                RETAINED_TAG + f"native text layer unreadable (vocabulary overlap {ov:.2f} with the page OCR, threshold "
                f"{NATIVE_UNREADABLE_OVERLAP}); kept with its provenance; G06 rule 1.0 verified it (revision 1 receipt). "
                if page_ocr else SERVED_TAG)
            if deriv is not None:
                history.append({"seq": len(history) + 1, "operation": "EXTRACT_TEXT",
                                "tool": {"name": PAGE_REDERIVE_TOOL[0], "version": PAGE_REDERIVE_TOOL[1], "commit": commit,
                                         "config_sha256": sha(page_cfg_bytes)},
                                "inputs": [h, sha(v7_bytes), sha(pages_bytes)], "outputs": [dsha], "actor_kind": "AUTOMATED",
                                "result": "OK" if g06_ok else "PARTIAL",
                                "note": (native_tag + f"Cycle 15 v7 page list of {v7_id} (records.jsonl and pages.jsonl.gz, HF "
                                         "217020db) re-serialised to [[page N]] without normalisation; "
                                         + ("every page equals the v7 page_text_sha256" if g06_ok else
                                            "pages do not all equal the v7 page_text_sha256"))[:500]})
            if page_ocr:
                history.append({"seq": len(history) + 1, "operation": "OCR",
                                "tool": {"name": PAGE_OCR_TOOL[0], "version": PAGE_OCR_PIPE[1], "commit": None,
                                         "config_sha256": pocr_cfg["configuration_sha256"]},
                                "inputs": [h], "outputs": [page_ocr["page_ocr_sha256"]], "actor_kind": "AUTOMATED",
                                "result": "OK",
                                "note": ((SERVED_TAG if d3 else "") + f"whole-copy page OCR ({PAGE_OCR_TOOL[1]}), pinned "
                                         f"page-OCR register sha256 {sha(pocr_bytes)[:16]}; mean page confidence "
                                         f"{page_ocr['mean_page_confidence']}")[:500]})
        ident = {
            "contract": adapters.CONTRACT_ID, "record_kind": "document_identity", "doc_id": doc_id,
            "source_copy": {"sha256": h, "bytes": len(data), "mime_type": "application/pdf" if g02 else "application/octet-stream",
                            "detected_format": "PDF" if g02 else "UNKNOWN",
                            "page_count": n if g02 else UNRES("NOT_DETERMINED"),
                            "physical_pagination": "PHYSICAL_PAGES" if g02 else "UNKNOWN",
                            "vault_path": f"vault/sha256/{h[:2]}/{h}"},
            "representation": {"representation_kind": ("NATIVE_DIGITAL_PDF" if not image_list else "MIXED_PDF") if g02 else "UNRECOGNISED_FORMAT",
                               "origin_status": "CARRIER_ISSUED_COPY_CLAIMED" if carrier in ("ISSUING_AUTHORITY", "GOVERNMENT_HOSTED_COPY") and r.get("source_url")
                               else "ACQUIRED_COPY_ORIGIN_UNDETERMINED",
                               "content_scope": "UNDETERMINED", "completeness": "NOT_CHECKED"},
            "work_identity": {"work_kind": "JUDGMENT" if is_aft else "UNKNOWN",
                              "graph_node_ref": f"JUD:{doc_id}" if is_aft else UNRES("NOT_DETERMINED"),
                              "identity_basis": "METADATA_CANDIDATE", "identity_verification": "CANDIDATE",
                              "proceeding_numbers_as_printed": [],
                              **({"judgment_id": UNRES("NOT_DETERMINED")} if is_aft else {})},
            "embedded_images": image_list,
            "text_derivatives": ders,
            "provenance": {"acquisition": {"acquisition_channel": "CRAWLER", "source_url": r.get("source_url"), "retrieved_at": None,
                                           "source_system": "c14-collection", "source_record_id": v7_id,
                                           "original_filename": None,
                                           "hf": {"repo": HF_REPO, "revision": HF_REVISION, "path": hf_path} if hf_path else None},
                           "carrier_provenance": carrier, "observations": [], "processing_history": history},
            "restriction": ({"access_marking": None, "eligibility": "ELIGIBLE_ALL_USERS", "restriction_id": None,
                             "decided_by": "v3-streamA-route-b G03+G04", "basis": "not in the restricted-material register; no access marking on any page"}
                            if g04 else {"access_marking": hits[0] if hits else None, "eligibility": "NOT_ASSESSED", "restriction_id": None}),
            "integrity": {"source_integrity": "BYTE_VERIFIED" if g01 else "NOT_CHECKED",
                          "basis": f"re-downloaded at the pinned revision {HF_REVISION[:8]} (P1 pinned read) and re-hashed by this producer"
                          if g01 else "no pinned preservation path"},
            "research_eligibility": ({"state": "SEARCH_ONLY", "quoting_permitted": False, "source_page_citation_permitted": True,
                                      "whole_work_claims_permitted": False, "graph_evidence_permitted": False,
                                      "basis": ["COMPLETENESS_NOT_CHECKED"] + (["OCR_TEXT_SEARCH_ONLY"] if ocr_pages or page_ocr else [])}
                                     if final_eligible else
                                     {"state": "NOT_ASSESSED", "quoting_permitted": False, "source_page_citation_permitted": False,
                                      "whole_work_claims_permitted": False, "graph_evidence_permitted": False,
                                      "basis": ["ELIGIBILITY_NOT_ASSESSED"] + (["EMBEDDED_IMAGES_NOT_EXTRACTED"] if content_imgs else [])}),
            "corpus_generation_id": gen_id,
        }
        id_issues = rules.record_issues(ident, register=register)
        if id_issues:
            raise SystemExit(f"{doc_id}: identity invalid: {[str(i) for i in id_issues][:3]}")
        identities.append(ident)
        if deriv is not None:
            texts[h] = deriv

        # ---- gates
        res = {
            "G01_HASH_VERIFIED": "PASS" if g01 else "NOT_RUN",
            "G02_FORMAT_DETECTED": "PASS" if g02 else "FAIL",
            "G03_RESTRICTED_REGISTER": "PASS",
            "G04_ACCESS_MARKING_REVIEWED": "PASS" if g04 else "NOT_RUN",
            "G05_IDENTITY_RECORD_VALID": "PASS",
            "G06_TEXT_DERIVATIVE_VERIFIED": "PASS" if g06_ok else ("FAIL" if deriv is not None else "NOT_RUN"),
            "G07_EMBEDDED_IMAGES_ACCOUNTED": "NOT_APPLICABLE" if not image_list else ("PASS" if not content_imgs and not low else "NOT_RUN"),
            "G08_RELEVANCE_ASSESSED": "PASS" if is_aft else "NOT_RUN",
            "G09_DUPLICATE_RESOLVED": "PASS",
            "G10_SCHEMA_VALID": "PASS",
        }
        units = [sha(pmap[k].encode("utf-8")) for k in sorted(pmap)] if pmap else []
        payload = {
            "G01_HASH_VERIFIED": {"source": {"hf_repo": HF_REPO, "hf_revision": HF_REVISION, "path": hf_path or "unknown"},
                                  "measured_sha256": sha(data), "measured_bytes": len(data)},
            "G02_FORMAT_DETECTED": {"magic_hex": magic.hex(), "detected_format": "PDF", "mime_type": "application/pdf"},
            "G03_RESTRICTED_REGISTER": {"fields_checked": ["doc_id", "paths", "record_strings", "sha256"], "matches": 0},
            "G04_ACCESS_MARKING_REVIEWED": {"pages_screened": n, "images_screened": deco_n + len(done), "markings_found": [],
                                            "method": ("standalone-line marking pattern on the text of every page; no embedded images and no textless drawn pages"
                                                       if not imgs else
                                                       "marking pattern on every page's text and on the OCR text of every content image; "
                                                       "decorative images are register-reviewed court emblems; no textless drawn pages"
                                                       if done else
                                                       "marking pattern on every page's text; the only images are register-reviewed court emblems; no textless drawn pages"),
                                            "ocr_config_sha256": ocr_cfg["configuration_sha256"] if done else None},
            "G07_EMBEDDED_IMAGES_ACCOUNTED": {"occurrences": [{"image_sequence_id": i["image_sequence_id"], "image_sha256": i["image_sha256"],
                                                               "ocr_state": i["ocr_state"], "ocr_derivative_sha256": i["ocr_derivative_sha256"]}
                                                              for i in image_list]},
            "G05_IDENTITY_RECORD_VALID": {"identity_record_sha256": canonical.record_sha256(ident), "issues": 0},
            "G06_TEXT_DERIVATIVE_VERIFIED": {"units_total": len(units), "units_with_text": units_with_text, "unit_text_sha256": units},
            "G08_RELEVANCE_ASSESSED": {"decided_by_kind": "OWNER", "decided_by": "owner brief (CLAUDE.md)", "basis": AFT_BASIS},
            "G09_DUPLICATE_RESOLVED": {"compared_scope": "MKR-1 served originals, C13, route A, the local collection and C14 (P1 binary register, 8,476 binaries)",
                                       "method": "BYTE_HASH", "result": "UNIQUE"},
            "G10_SCHEMA_VALID": {"copy_records_sha256": receipts.copy_records_digest(ident, [], []), "issues": 0},
        }
        def make_gates(results, pl, with_receipts):
            out_g = []
            for g in GATES:
                entry = {"gate_id": g, "result": results[g], "evidence_ref": None}
                if results[g] in ("PASS", "FAIL") and g == "G08_RELEVANCE_ASSESSED" and review:
                    entry["evidence_ref"] = f"{review.get('reassessment') or 'P2-3'} item review {review['criterion']}"
                if results[g] == "PASS":
                    entry["evidence_ref"] = entry["evidence_ref"] or f"route B {g[:3]} receipt"
                    if with_receipts:
                        art = {"contract": C21, "record_kind": "gate_receipt_artefact", "gate_id": g, "receipt_kind": RECEIPT_KINDS[g],
                               "verification_class": "ASSERTED_BOUND" if RECEIPT_KINDS[g] in ASSERTED else "SITE_RECOMPUTABLE",
                               "subject": {"doc_id": doc_id, "source_copy_sha256": h}, "corpus_generation_id": gen_id,
                               "derivative_sha256": dsha if g == "G06_TEXT_DERIVATIVE_VERIFIED" else None,
                               "rule": {"id": "streama-route-b-" + g[:3].lower(), "version": "1.0"}, "config_sha256": config_sha,
                               "register_sha256": reg_sha if g == "G03_RESTRICTED_REGISTER" else None, "outcome": "PASS",
                               "revision": 1, "supersedes_receipt_sha256": None,
                               "producer": {**tool, "commit": commit[:8], "config_sha256": config_sha}, "payload": pl[g]}
                        rs = receipts.artefact_sha256(art)
                        artefacts[receipts.artefact_path(art)] = receipts.artefact_bytes(art)
                        entry["receipt"] = {"receipt_kind": art["receipt_kind"], "subject_sha256": h, "derivative_sha256": art["derivative_sha256"],
                                            "rule_id": art["rule"]["id"], "rule_version": "1.0", "config_sha256": config_sha,
                                            "register_sha256": art["register_sha256"], "outcome": "PASS", "receipt_sha256": rs}
                out_g.append(entry)
            return out_g

        def make_adm(rev, dec, elig, gts, by, why, supersedes=None, rule_set=RULE_SET_V11):
            x = {"contract": adapters.CONTRACT_ID, "record_kind": "corpus_admission", "admission_id": "", "revision": rev,
                 "supersedes_admission_id": supersedes, "subject": {"doc_id": doc_id, "source_copy_sha256": h},
                 "corpus_generation_id": gen_id, "decision": dec, "source_disposition": None, "duplicate_of": None,
                 "restriction_id": None, "gates": gts, "application_eligible": elig,
                 "service_scope": "SEARCHABLE" if elig else "NONE", "publication_effect": "NONE", "legal_effect": "NONE",
                 "decided_by": by, "decided_at": None, "rule_set": dict(rule_set), "reasons": why}
            x["admission_id"] = canonical.admission_id(x)
            return x

        # revision 1: the automated gate decision (unchanged by later reviews)
        rev1_elig = eligible
        adm1 = make_adm(1, decision, rev1_elig, make_gates(res, payload, rev1_elig),
                        {"kind": "AUTOMATED_RULE", "id": "v3-streamA-route-b"},
                        (["all mandatory gates passed with typed receipts (route B)"] if rev1_elig else sorted(set(holds))) + notes)
        admissions.append(adm1)
        final = decision
        # revision 2: the P2-3 item-level relevance review (RELEVANT / NOT_RELEVANT); BORDERLINE adds no revision
        if review and review["decision"] in ("RELEVANT", "NOT_RELEVANT"):
            res2 = dict(res, G08_RELEVANCE_ASSESSED="PASS" if review["decision"] == "RELEVANT" else "FAIL")
            stage_lbl = review.get("reassessment") or "P2-3"
            who = review.get("reviewer") or REVIEWER
            pl2 = dict(payload, G08_RELEVANCE_ASSESSED={"decided_by_kind": "PRODUCER_OPERATOR", "decided_by": who,
                                                        "basis": f"{review['criterion']} ({stage_lbl} criteria; two blind passes agreed): "
                                                                 f"{review['rationale']} [p.{review['page']}]"[:500]
                                                        if stage_lbl == "P2-7" else
                                                        f"{review['criterion']} (P2-3 criteria): {review['rationale']} [p.{review['page']}]"[:500]})
            if review["decision"] == "NOT_RELEVANT":
                final, elig2 = "REJECTED_NON_RELEVANT", False
            else:
                final = next((d for d in order if d in holds and d != "HELD_RELEVANCE_UNRESOLVED"), "ADMITTED_AS_PRIMARY")
                elig2 = final == "ADMITTED_AS_PRIMARY"
            admissions.append(make_adm(2, final, elig2, make_gates(res2, pl2, elig2),
                                       {"kind": "PRODUCER_OPERATOR", "id": who},
                                       [f"{stage_lbl} item-level relevance review: {review['decision']} ({review['criterion']})"] +
                                       ([] if elig2 or final == "REJECTED_NON_RELEVANT" else sorted(set(holds) - {"HELD_RELEVANCE_UNRESOLVED"})),
                                       supersedes=adm1["admission_id"]))
        # D-3: G06 rule 2.0 for an eligible copy whose served derivative is not the one G06 rule 1.0 bound
        served_sha = dsha
        g06_rule2 = False
        head = admissions[-1]
        if d3 and page_ocr and head["application_eligible"]:
            ptext_b = page_ocr["text"]
            ppages = split_pages(ptext_b.decode("utf-8")) or {}
            p_uwt = sum(1 for p in page_ocr["page_detail"] if p["words"])
            if not (sha(ptext_b) == page_ocr["page_ocr_sha256"] and sorted(ppages) == list(range(1, n + 1))
                    and page_ocr["pages"] == n and not page_ocr["failed_pages"] and 0 < p_uwt
                    and p_uwt <= sum(1 for t in ppages.values() if t.strip())):
                raise SystemExit(f"{doc_id}: the served page-OCR derivative does not pass G06 rule 2.0 (decision would change)")
            old = next(gg for gg in head["gates"] if gg["gate_id"] == "G06_TEXT_DERIVATIVE_VERIFIED")["receipt"]
            pocr_sha = page_ocr["page_ocr_sha256"]
            art = {"contract": C21, "record_kind": "gate_receipt_artefact", "gate_id": "G06_TEXT_DERIVATIVE_VERIFIED",
                   "receipt_kind": "DERIVATIVE_VERIFICATION", "verification_class": "SITE_RECOMPUTABLE",
                   "subject": {"doc_id": doc_id, "source_copy_sha256": h}, "corpus_generation_id": gen_id,
                   "derivative_sha256": pocr_sha, "rule": {"id": G06_RULE_V2[0], "version": G06_RULE_V2[1]},
                   "config_sha256": config_sha, "register_sha256": None, "outcome": "PASS", "revision": 2,
                   "supersedes_receipt_sha256": old["receipt_sha256"],
                   "producer": {**tool, "commit": commit[:8], "config_sha256": config_sha},
                   "payload": {"units_total": n, "units_with_text": p_uwt,
                               "unit_text_sha256": [sha(ppages[k].encode("utf-8")) for k in sorted(ppages)]}}
            rs = receipts.artefact_sha256(art)
            artefacts[receipts.artefact_path(art)] = receipts.artefact_bytes(art)
            gts = json.loads(json.dumps(head["gates"]))
            for gg in gts:
                if gg["gate_id"] == "G06_TEXT_DERIVATIVE_VERIFIED":
                    gg["evidence_ref"] = "route B G06 receipt, rule 2.0 (served page-OCR derivative)"
                    gg["receipt"] = {"receipt_kind": "DERIVATIVE_VERIFICATION", "subject_sha256": h,
                                     "derivative_sha256": pocr_sha, "rule_id": G06_RULE_V2[0], "rule_version": G06_RULE_V2[1],
                                     "config_sha256": config_sha, "register_sha256": None, "outcome": "PASS",
                                     "receipt_sha256": rs}
            why3 = ["D-3 admission revision (owner decision 2026-12-08): producer rule set streama-route-b-admission 1.2 "
                    "(owner decision Q2, 2026-12-09) changes the G06 gate definition to G06 rule 2.0, which binds the "
                    "derivative the document actually serves",
                    f"served derivative: page OCR {pocr_sha[:16]} (v3a-page-ocr/tesseract-eng-psm1-300dpi-1), {n} pages; "
                    f"the native text layer is unreadable (vocabulary overlap {ov:.2f} < {NATIVE_UNREADABLE_OVERLAP})",
                    f"native page-rederive derivative {dsha[:16]} retained with its processing history; G06 rule 1.0 "
                    f"verified it (receipt {old['receipt_sha256'][:16]}, superseded by the rule 2.0 receipt {rs[:16]})",
                    "decision, eligibility and every other gate unchanged"]
            admissions.append(make_adm(head["revision"] + 1, head["decision"], True, gts,
                                       {"kind": "AUTOMATED_RULE", "id": "v3-streamA-route-b"}, why3,
                                       supersedes=head["admission_id"], rule_set=RULE_SET_V12))
            served_sha, g06_rule2 = pocr_sha, True
            served_texts[h] = ptext_b
        reasons_count["final:" + final] += 1
        rule2_count += int(g06_rule2)
        register_rows.append({"sha256": h, "doc_id": doc_id, "v7_doc_id": v7_id, "decision": decision, "final_decision": final,
                              **({"served_derivative_sha256": served_sha, "g06_rule2_revision": g06_rule2} if d3 else {}),
                              "relevance_review": ({k: review[k] for k in ("decision", "criterion")} if review else None),
                              "holds": sorted(set(holds)), "pages": n, "images": len(image_list), "marking_hits": hits,
                              "carrier": carrier, "derivative_sha256": dsha,
                              "readable_text": ("PAGE_OCR" if page_ocr else "DERIVATIVE" if deriv is not None else None),
                              "page_ocr_sha256": page_ocr["page_ocr_sha256"] if page_ocr else None, "notes": notes})

    unused = set(reviews) - used_reviews
    if unused:
        raise SystemExit(f"{len(unused)} relevance decisions match no non-AFT copy, e.g. {sorted(unused)[:3]}")

    # ---- exchange
    pops = {"identities.jsonl": identities, "anchors.jsonl": [], "relationships.jsonl": [], "taxonomy.jsonl": [],
            "admissions.jsonl": admissions, "reviewed_records.jsonl": []}
    kinds = {"identities.jsonl": "document_identity", "anchors.jsonl": "evidence_anchor", "relationships.jsonl": "corpus_relationship",
             "taxonomy.jsonl": "taxonomy_node", "admissions.jsonl": "corpus_admission", "reviewed_records.jsonl": "reviewed_record"}
    files = {name: canonical.dumps_jsonl(rows) for name, rows in pops.items()}
    manifest = {"contract": C21, "record_kind": "corpus_generation_manifest", "corpus_generation_id": gen_id, "built_at": None,
                "files": sorted(({"path": k, "record_kind": kinds[k], "records": len(pops[k]), "sha256": sha(v)} for k, v in files.items()),
                                key=lambda f: f["path"]),
                "pinned_inputs": {"git": [{"commit": commit, "purpose": "contract, producer and P1 register"}] +
                                         ([{"commit": commit, "purpose": f"P2-3 relevance decisions ({len(reviews)} items, sha256 {sha(rev_bytes)[:16]})"}]
                                          if rev_bytes else []) +
                                         ([{"commit": commit, "purpose": f"P2 decorative-image register ({len(decorative)} images, sha256 {sha(deco_bytes)[:16]})"}]
                                          if deco_bytes else []) +
                                         ([{"commit": commit, "purpose": f"P2 image-OCR register ({len(ocr)} images, sha256 {sha(ocr_bytes)[:16]}, "
                                                                         f"OCR configuration {ocr_cfg['configuration_sha256'][:16]})"}]
                                          if ocr_bytes else []) +
                                         ([{"commit": commit, "purpose": f"P2 page-OCR register ({len(pocr)} copies, sha256 {sha(pocr_bytes)[:16]}, "
                                                                         f"OCR configuration {pocr_cfg['configuration_sha256'][:16]})"}]
                                          if pocr_bytes else []) +
                                         ([{"commit": commit, "purpose": f"WP-2 successor of {pred['corpus_generation_id']} "
                                                                         f"(GENERATION.json sha256 {sha(pred_bytes)[:16]}): page-rederive "
                                                                         "derivatives by their own sha256, processing history"}]
                                          if pred is not None and not d3 else []) +
                                         ([{"commit": commit, "purpose": f"D-3 successor of {pred['corpus_generation_id']} "
                                                                         f"(GENERATION.json sha256 {sha(pred_bytes)[:16]}): G06 rule 2.0 "
                                                                         "binds the served derivative; pinned inputs read from git blobs"}]
                                          if d3 else []),
                                  "hf": [{"repo": HF_REPO, "revision": HF_REVISION, "purpose": "C14 originals (P1 pinned read)"},
                                         {"repo": HF_REPO, "revision": "217020dbd969e14c2373697f4094fa00557962a6",
                                          "purpose": "Cycle 15 v7 package (records.jsonl, pages.jsonl.gz)"}] +
                                        ([{"repo": HF_REPO, "revision": a.predecessor_hf_revision,
                                           "purpose": f"predecessor generation {pred['corpus_generation_id']} (retained, unchanged)"}]
                                         if pred is not None else []) +
                                        ([{"repo": HF_REPO, "revision": a.original_hf_revision,
                                           "purpose": f"original generation {orig['corpus_generation_id']} (retained, unchanged)"}]
                                         if d3 else []),
                                  "restricted_register_sha256": reg_sha,
                                  "tools": [{**tool, "commit": commit[:8], "config_sha256": config_sha}]
                                           + (extraction_runtime(pymupdf) if d3 else [])},
                "registries": {"instrument_codes": sorted(adapters.ABBREVIATIONS[k]["code"] for k in adapters.ABBREVIATIONS if adapters.ABBREVIATIONS[k]["code"]),
                               "external_judgments": []}}
    files["GENERATION.json"] = (json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
    issues = rules.exchange_issues(files, mode="strict", register=register)
    # reference site recomputation for every eligible admission's site-recomputable receipts
    facts = {}
    for ident in identities:
        h = ident["source_copy"]["sha256"]
        f = receipts.recompute_site_facts(original=(cas / h[:2] / h).read_bytes(), derivative=served_texts.get(h, texts.get(h)),
                                          register_matches=0,
                                          identity_issues=len(rules.record_issues(ident, register=register)),
                                          exchange_issues=len(issues),
                                          occurrences=site_occurrences((cas / h[:2] / h).read_bytes(), decorative, ocr))
        for k, v in f.items():
            facts[(h, k)] = v
    r_issues, verification = receipts.resolve_receipts(
        admissions=admissions, identities=identities, anchors=[], relationships=[], artefacts=artefacts,
        exchange_contract=C21, manifest_register_sha256=reg_sha, site_register_sha256=reg_sha, site_facts=facts,
        inventory_paths=set(artefacts))
    elig = [x for x in admissions if x["application_eligible"]]
    report = {"record_kind": "v3_streamA_route_b_report", "corpus_generation_id": gen_id, "producer_commit": commit,
              "population": len(recs), "identities": len(identities), "admissions": len(admissions),
              "eligible": len(elig), "by_decision": dict(sorted(reasons_count.items())),
              "receipt_artefacts": len(artefacts), "exchange_issues": [str(i) for i in issues][:50],
              "receipt_issues": [str(i) for i in r_issues][:50],
              "receipt_verification": dict(collections.Counter(v for d in verification.values() for v in d.values())),
              "generation_manifest_sha256": sha(files["GENERATION.json"]), "config_sha256": config_sha,
              "inputs": {"v7_records_sha256": sha(v7_bytes), "v7_pages_sha256": sha(pages_bytes), "restricted_register_sha256": reg_sha,
                         "page_rederive_config_sha256": sha(page_cfg_bytes), "pinned_index_sha256": sha(Path(a.index).read_bytes()),
                         "relevance_decisions_sha256": sha(rev_bytes) if rev_bytes else None, "relevance_decisions": len(reviews),
                         "decorative_images_sha256": sha(deco_bytes) if deco_bytes else None, "decorative_images": len(decorative),
                         "image_ocr_register_sha256": sha(ocr_bytes) if ocr_bytes else None, "image_ocr_images": len(ocr),
                         "image_ocr_configuration_sha256": ocr_cfg["configuration_sha256"] if ocr_cfg else None,
                         "page_ocr_register_sha256": sha(pocr_bytes) if pocr_bytes else None, "page_ocr_copies": len(pocr),
                         "page_ocr_configuration_sha256": pocr_cfg["configuration_sha256"] if pocr_cfg else None,
                         "native_unreadable_overlap_threshold": NATIVE_UNREADABLE_OVERLAP},
              "strict_valid": not issues and not r_issues}
    if pred is not None:
        report["predecessor"] = {"corpus_generation_id": pred["corpus_generation_id"], "generation_manifest_sha256": sha(pred_bytes),
                                 "hf_revision": a.predecessor_hf_revision}
        report["tool_version"] = tool["version"]
        report["pymupdf"] = pymupdf.VersionBind
    if d3:
        import platform
        import zlib
        report["original"] = {"corpus_generation_id": orig["corpus_generation_id"], "generation_manifest_sha256": sha(orig_bytes),
                              "hf_revision": a.original_hf_revision}
        report["extraction_runtime"] = extraction_runtime(pymupdf)
        report["runtime"] = {"python": f"{platform.python_implementation()} {platform.python_version()}",
                             "zlib": zlib.ZLIB_RUNTIME_VERSION, "pymupdf": pymupdf.VersionBind, "mupdf": pymupdf.VersionFitz}
        report["g06_rule2_revisions"] = rule2_count
        report["producer_config_sha256"] = config_sha
        report["input_commit"] = a.input_commit
        report["pinned_repo_inputs"] = {k: {"path": p, "sha256": sha(blobs[k])} for k, p in PINNED_REPO_INPUTS.items()}
    out = Path(a.out)
    staged = {f"exchange/{k}": v for k, v in files.items()}
    if d3:
        # the producer configuration that GENERATION.json (tools[0]) and every receipt bind by config_sha256, holding the
        # G06 rule 2.0 text and the D-4 succession record; content-addressed
        staged[f"producer_config/{config_sha}.json"] = canonical.canonical_bytes(cfg)
    staged.update({k: v for k, v in artefacts.items()})
    staged.update(derivative_paths(texts, by_own_sha256=pred is not None))
    used_ocr = {i["ocr_derivative_sha256"] for x in identities for i in x["embedded_images"] if i["ocr_derivative_sha256"]}
    staged.update({f"image_ocr/{o[:2]}/{o}.txt": ocr_texts[o] for o in sorted(used_ocr)})
    used_pocr = {d["derivative_text_sha256"] for x in identities for d in x["text_derivatives"]
                 if d["pipeline_name"] == PAGE_OCR_PIPE[0]}
    by_pocr = {pr["page_ocr_sha256"]: pr["text"] for pr in pocr.values()}
    staged.update({f"page_ocr/{o[:2]}/{o}.txt": by_pocr[o] for o in sorted(used_pocr)})
    reg_out = "".join(json.dumps(x, sort_keys=True, ensure_ascii=False) + "\n" for x in register_rows).encode("utf-8")
    if a.check:
        bad = [p for p, d in staged.items() if not (out / p).is_file() or (out / p).read_bytes() != d]
        bad += [] if Path(a.register_out).read_bytes() == reg_out else ["register"]
        print(json.dumps({"check": "OK" if not bad else "DIFFERS", "differs": bad[:20]}, indent=1))
        return 0 if not bad else 1
    for p, d in staged.items():
        (out / p).parent.mkdir(parents=True, exist_ok=True)
        (out / p).write_bytes(d)
    sums = "".join(f"{sha(d)}  {p}\n" for p, d in sorted(staged.items()))
    (out / "SHA256SUMS").write_text(sums, encoding="utf-8")
    Path(a.register_out).write_bytes(reg_out)
    rep_path = Path(a.register_out).with_name("ROUTE_B_REPORT.json" if pred is None else
                                              "D3_SUCCESSOR_REPORT.json" if d3 else "SUCCESSOR_REPORT.json")
    rep_path.write_text(json.dumps(report, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("corpus_generation_id", "population", "identities", "eligible", "by_decision",
                                             "receipt_artefacts", "receipt_verification", "strict_valid")}, indent=1))
    print("exchange issues:", report["exchange_issues"][:5], "receipt issues:", report["receipt_issues"][:5])
    return 0 if report["strict_valid"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
