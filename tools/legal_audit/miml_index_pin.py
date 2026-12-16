#!/usr/bin/env python3
"""Pinned, attested MIML indexes (V3A-05).

The disclosure index (``disclosure_index.json``, 9-word runs, 40-word gate) and the leak-guard fingerprint file
(``fingerprints.json``, 12-word residue) are private: they live in the MIML store and never enter Git. Before
V3A-05 a check accepted ANY readable file at that path, including an empty, syntactically valid one with an empty
key, so a passing run proved nothing about protected source coverage.

Design
------
* **Index manifest (private).** Next to each artifact the store holds ``<artifact>.manifest.json``:

    format                     miml-index-manifest-1
    artifact                   disclosure_index | fingerprints
    artifact_file              file name in the store
    artifact_sha256            SHA-256 of the artifact bytes
    n                          word-window length (9 for the index, 12 for the fingerprints)
    key_commitment             SHA-256("mimamsa-miml-key-commitment-v1" NUL artifact NUL key); the key itself
                               stays in the artifact; the commitment authenticates it without revealing it
    source_inventory           sorted [{rendition_id, original_sha256, derived_sha256}] of the manual renditions
                               the artifact covers (metadata only, from the store ledger)
    source_inventory_sha256    SHA-256 of that list (canonical JSON)
    public_inventory           sorted [class, recorded path, sha256] of the public comparison set actually
                               subtracted; public_inventory_sha256 is its hash. Strict verification refuses an
                               unrecorded set, any item on config/restricted_material.json (sha256, doc_id or
                               hosted path; restricted material is not public wording) and any excluded class
                               (C5_PROVENANCE_UNDOCUMENTED*: the 31 C5 copies with undocumented provenance)
    public_set                 how the set was assembled: exclusion counts (never names), register sha256
    coverage                   manual coverage counts: entries (index grams / fingerprints), renditions, and per
                               rendition counts where the build recorded them
    build                      {attestation: BUILT_BY_TOOL | RETROACTIVE, tool_commit, tool_sha256, at}

  The manifest holds hashes and counts only: no wording, no key.

* **Committed pin.** ``config/miml/index_pins.json`` records, per artifact, the SHA-256 of the accepted manifest
  (and, for diagnostics, the artifact SHA-256, the key commitment and the coverage counts). It is the only
  committed trace of the private material and reveals nothing about it.

* **Strict verification** (``verify``) refuses, with a code, when: no store; artifact missing; manifest missing;
  no pin; manifest hash differs from the pin; artifact hash differs from the manifest; key empty, not 32 bytes or
  not matching the commitment; window length differs; the store's current source inventory differs from the
  manifest's; zero manual coverage (no renditions, no entries, or a covered rendition with zero entries); entry
  count differs from the manifest.

``attest`` (Admin) writes the manifest for an artifact already in the store (e.g. one built before V3A-05) and
prints the pin entry to commit. It never prints wording or the key.

    python -I miml_index_pin.py --root <store> attest --artifact disclosure_index|fingerprints --public-manifest TSV
    python -I miml_index_pin.py --root <store> verify [--artifact ...] [--pin FILE]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import miml_store  # noqa: E402

ROOT = miml_store.ROOT
PIN_REL = "config/miml/index_pins.json"
PIN_ENV = "MIMAMSA_MIML_PIN"   # override (tests, synthetic stores); every report records which pin was used
PINS_FORMAT = "miml-index-pins-1"
MANIFEST_FORMAT = "miml-index-manifest-1"
KEY_DOMAIN = b"mimamsa-miml-key-commitment-v1"
KEY_BYTES = 32
ARTIFACTS = {
    "disclosure_index": {"file": "disclosure_index.json", "format": "miml-disclosure-index-1", "n": 9},
    "fingerprints": {"file": "fingerprints.json", "format": "miml-fingerprints-1", "n": 12},
}
RESTRICTED_REGISTER_REL = "config/restricted_material.json"
# Owner decision 2026-12-08: copies with undocumented provenance (the 31 C5 copies) never enter the public
# comparison set; restricted material (config/restricted_material.json) is not public wording either.
EXCLUDED_PUBLIC_CLASS_PREFIXES = ("C5_PROVENANCE_UNDOCUMENTED",)
TOOL_FILES = ("tools/legal_audit/miml_disclosure_check.py", "tools/legal_audit/miml_leak_guard.py",
              "tools/legal_audit/miml_index_pin.py", "tools/legal_audit/miml_store.py")


class IndexUnverified(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code, self.message = code, message


def manifest_name(artifact: str) -> str:
    return ARTIFACTS[artifact]["file"].removesuffix(".json") + ".manifest.json"


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def key_commitment(artifact: str, key: bytes) -> str:
    return hashlib.sha256(KEY_DOMAIN + b"\0" + artifact.encode("ascii") + b"\0" + key).hexdigest()


def source_inventory(store: miml_store.PrivateTextStore) -> list[dict]:
    return sorted(({"rendition_id": rid, "original_sha256": r["original_sha256"], "derived_sha256": r["derived_sha256"]}
                   for rid, r in store.renditions().items() if r["derived_sha256"]), key=lambda x: x["rendition_id"])


def inventory_sha256(inv: list[dict]) -> str:
    return hashlib.sha256(canonical(inv)).hexdigest()


def tool_provenance() -> dict:
    try:
        commit = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, check=True,
                                text=True).stdout.strip() or None
        dirty = bool(subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--", *TOOL_FILES],
                                    capture_output=True, check=True, text=True).stdout.strip())
    except (OSError, subprocess.CalledProcessError):
        commit, dirty = None, None
    return {"tool_commit": commit, "tool_files_modified": dirty,
            "tool_sha256": {f: miml_store.sha256_text_lf(ROOT / f) for f in TOOL_FILES if (ROOT / f).exists()}}


# ---------------------------------------------------------------- public comparison set
def excluded_public_class(cls: str) -> bool:
    return any(cls.startswith(p) for p in EXCLUDED_PUBLIC_CLASS_PREFIXES)


def load_restricted(path: Path | None = None) -> dict:
    """Identifiers of restricted material: sha256 (source and derived), doc_ids and hosted paths."""
    p = Path(path) if path else ROOT / RESTRICTED_REGISTER_REL
    raw = p.read_bytes()
    d = json.loads(raw.decode("utf-8"))
    shas, ids, paths = set(), set(), set()
    for it in d.get("items", []):
        if it.get("source_sha256"):
            shas.add(it["source_sha256"].lower())
        shas.update(s.lower() for s in it.get("derived_sha256") or [])
        if it.get("doc_id"):
            ids.add(it["doc_id"])
        paths.update(h.replace("\\", "/").strip("/") for h in it.get("hosted_paths") or [] if h)
    return {"sha256": shas, "doc_ids": ids, "paths": paths,
            "register_sha256": hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()}


def is_restricted(path: str, sha: str, reg: dict) -> bool:
    if (sha or "").lower() in reg["sha256"]:
        return True
    norm = path.replace("\\", "/")
    parts = norm.split("/")
    for doc_id in reg["doc_ids"]:
        if doc_id in parts or any(Path(x).name.split(".")[0] == doc_id for x in parts):
            return True
    return any(norm.endswith(h) for h in reg["paths"])


def public_inputs(dirs=(), manifest_tsv: Path | None = None, roots: dict[str, Path] | None = None,
                  register: dict | None = None) -> tuple[list[tuple[str | None, str, str, Path]], dict]:
    """The public comparison set as (class or None, recorded path, sha256, file) after the owner rules: restricted
    items and excluded classes are dropped and only counted (never named). ``dirs`` are walked; a
    PUBLIC_COMPARISON_SET.tsv (class, path, sha256, ...) resolves ``<NAME>/`` prefixes through ``roots`` and its
    bytes must hash to the row."""
    import csv
    register = register if register is not None else load_restricted()
    out, excluded = [], {}

    def drop(why):
        excluded[why] = excluded.get(why, 0) + 1
    for d in dirs:
        d = Path(d)
        for p in sorted(q for q in d.rglob("*") if q.is_file()):
            rec = (Path(d.name) / p.relative_to(d)).as_posix()
            sha = miml_store.sha256_file(p)
            if is_restricted(rec, sha, register):
                drop("RESTRICTED_REGISTER")
                continue
            out.append((None, rec, sha, p))
    if manifest_tsv:
        with Path(manifest_tsv).open(encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh, delimiter="\t"):
                cls = row["class"]
                if excluded_public_class(cls):
                    drop("EXCLUDED_CLASS")
                    continue
                if is_restricted(row["path"], row["sha256"], register):
                    drop("RESTRICTED_REGISTER")
                    continue
                m = re.match(r"^<([A-Z_]+)>/(.*)$", row["path"])
                if not m or m.group(1) not in (roots or {}):
                    raise IndexUnverified("MIML_PUBLIC_SET_UNMAPPED", "public manifest row has an unmapped root")
                p = roots[m.group(1)] / m.group(2)
                if miml_store.sha256_file(p) != row["sha256"]:
                    raise IndexUnverified("MIML_PUBLIC_SET_HASH", "public manifest row does not hash to its file")
                out.append((cls, row["path"], row["sha256"], p))
    return out, {"excluded": excluded, "restricted_register_sha256": register["register_sha256"]}


def public_inventory_of(inputs) -> list[list[str]]:
    return sorted([c or "", rec, sha] for c, rec, sha, _ in inputs)


def public_set_issues(inventory, register: dict) -> tuple[str, str] | None:
    """A recorded public inventory must hold no restricted item and no excluded class."""
    if not isinstance(inventory, list):
        return "MIML_PUBLIC_INVENTORY_UNRECORDED", "the index does not record its public comparison set"
    for cls, rec, sha in inventory:
        if excluded_public_class(cls or ""):
            return "MIML_EXCLUDED_CLASS_IN_PUBLIC_SET", "the public comparison set holds an excluded (undocumented-provenance) class"
        if is_restricted(rec, sha, register):
            return "MIML_RESTRICTED_IN_PUBLIC_SET", "the public comparison set holds an item on the restricted-material register"
    return None


# ---------------------------------------------------------------- artifact parsing (hash and parse ONE read)
def read_artifact(store_root: Path, artifact: str) -> tuple[bytes, dict]:
    p = Path(store_root) / ARTIFACTS[artifact]["file"]
    if not p.is_file():
        raise IndexUnverified("MIML_INDEX_MISSING", f"no {ARTIFACTS[artifact]['file']} in the private store")
    data = p.read_bytes()
    try:
        d = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise IndexUnverified("MIML_INDEX_MALFORMED", f"{artifact} is not JSON") from None
    if not isinstance(d, dict) or d.get("format") != ARTIFACTS[artifact]["format"]:
        raise IndexUnverified("MIML_INDEX_MALFORMED", f"{artifact} has an unknown format")
    return data, d


def artifact_key(d: dict) -> bytes:
    try:
        key = bytes.fromhex(d.get("key_hex") or "")
    except ValueError:
        key = b""
    if len(key) != KEY_BYTES:
        raise IndexUnverified("MIML_KEY_INVALID", f"key is {len(key)} bytes; a {KEY_BYTES}-byte random key is required")
    return key


def artifact_entries(artifact: str, d: dict) -> int:
    if artifact == "disclosure_index":
        return sum(len(v) for v in (d.get("grams_by_region") or {}).values())
    return len(d.get("fingerprints") or [])


# ---------------------------------------------------------------- manifest and pins
def make_manifest(artifact: str, *, artifact_bytes: bytes, key: bytes, n: int, inventory: list[dict], entries: int,
                  per_rendition: dict | None, attestation: str, public_inventory: list | None, public_meta: dict | None = None,
                  extra_coverage: dict | None = None) -> dict:
    return {"format": MANIFEST_FORMAT, "artifact": artifact, "artifact_file": ARTIFACTS[artifact]["file"],
            "artifact_sha256": hashlib.sha256(artifact_bytes).hexdigest(), "n": n,
            "key_commitment": key_commitment(artifact, key),
            "source_inventory": inventory, "source_inventory_sha256": inventory_sha256(inventory),
            "public_inventory": public_inventory,
            "public_inventory_sha256": None if public_inventory is None else inventory_sha256(public_inventory),
            "public_set": public_meta or {},
            "coverage": {"entries": entries, "renditions": len(inventory), "per_rendition_entries": per_rendition,
                         **(extra_coverage or {})},
            "build": {"attestation": attestation, "at": miml_store.now_iso(), **tool_provenance()}}


def write_manifest(store_root: Path, manifest: dict) -> tuple[Path, str]:
    if miml_store.git_root_of(Path(store_root)) is not None:
        raise miml_store.StoreRefused("index manifest must stay outside every Git working tree")
    data = json.dumps(manifest, indent=1, sort_keys=True).encode("ascii") + b"\n"
    p = Path(store_root) / manifest_name(manifest["artifact"])
    tmp = p.with_suffix(".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, p)
    return p, hashlib.sha256(data).hexdigest()


def pin_entry(manifest: dict, manifest_sha: str) -> dict:
    return {"manifest_sha256": manifest_sha, "artifact_sha256": manifest["artifact_sha256"],
            "key_commitment": manifest["key_commitment"], "source_inventory_sha256": manifest["source_inventory_sha256"],
            "coverage_entries": manifest["coverage"]["entries"], "coverage_renditions": manifest["coverage"]["renditions"],
            "attestation": manifest["build"]["attestation"]}


def pin_path(explicit: Path | str | None = None) -> tuple[Path, str]:
    if explicit:
        return Path(explicit), "ARGUMENT"
    if os.environ.get(PIN_ENV):
        return Path(os.environ[PIN_ENV]), "ENV_" + PIN_ENV
    return ROOT / PIN_REL, "COMMITTED"


def load_pin(artifact: str, explicit=None) -> tuple[dict, dict]:
    p, source = pin_path(explicit)
    if not p.is_file():
        raise IndexUnverified("MIML_PIN_MISSING", f"no index pin file ({source})")
    data = p.read_bytes().replace(b"\r\n", b"\n")
    try:
        d = json.loads(data.decode("utf-8"))
    except ValueError:
        raise IndexUnverified("MIML_PIN_MISSING", "index pin file is not JSON") from None
    if d.get("format") != PINS_FORMAT or not isinstance(d.get("pins", {}).get(artifact), dict):
        raise IndexUnverified("MIML_PIN_MISSING", f"no pin for {artifact}")
    return d["pins"][artifact], {"pin_source": source, "pin_file_sha256": hashlib.sha256(data).hexdigest()}


# ---------------------------------------------------------------- strict verification
def verify(store_root, artifact: str, *, pin=None, restricted_register=None) -> dict:
    """Verify the artifact against its private manifest and the committed pin. Returns
    {'parsed': artifact JSON, 'key': bytes, 'record': verification record (hashes and counts only)}.
    Raises IndexUnverified on any failure."""
    if not store_root:
        raise IndexUnverified("MIML_NO_STORE", f"no private store: pass --root or set {miml_store.STORE_ENV}")
    try:
        store = miml_store.PrivateTextStore(store_root)
    except miml_store.StoreRefused as exc:
        raise IndexUnverified("MIML_NO_STORE", str(exc)) from None
    data, d = read_artifact(store.root, artifact)
    key = artifact_key(d)
    mp = store.root / manifest_name(artifact)
    if not mp.is_file():
        raise IndexUnverified("MIML_MANIFEST_MISSING", f"no {mp.name} in the private store (run miml_index_pin.py attest)")
    mdata = mp.read_bytes()
    msha = hashlib.sha256(mdata).hexdigest()
    m = json.loads(mdata.decode("utf-8"))
    pin, pin_meta = load_pin(artifact, pin)
    if pin.get("manifest_sha256") != msha:
        raise IndexUnverified("MIML_PIN_MISMATCH", f"{artifact} manifest {msha[:12]} is not the pinned manifest "
                                                   f"{str(pin.get('manifest_sha256'))[:12]}")
    if m.get("format") != MANIFEST_FORMAT or m.get("artifact") != artifact:
        raise IndexUnverified("MIML_MANIFEST_MALFORMED", "manifest format or artifact name differs")
    asha = hashlib.sha256(data).hexdigest()
    if asha != m.get("artifact_sha256"):
        raise IndexUnverified("MIML_INDEX_HASH_MISMATCH", f"{artifact} {asha[:12]} is not the attested {str(m.get('artifact_sha256'))[:12]}")
    if key_commitment(artifact, key) != m.get("key_commitment"):
        raise IndexUnverified("MIML_KEY_MISMATCH", f"{artifact} key does not match the attested key commitment")
    want_n = ARTIFACTS[artifact]["n"]
    if int(d.get("n", -1)) != want_n or m.get("n") != want_n:
        raise IndexUnverified("MIML_WINDOW_MISMATCH", f"{artifact} window must be {want_n} words")
    inv = source_inventory(store)
    if not inv or m["coverage"].get("renditions", 0) < 1:
        raise IndexUnverified("MIML_NO_COVERAGE", "no manual rendition with derived text is covered")
    if inventory_sha256(inv) != m.get("source_inventory_sha256") or inventory_sha256(m.get("source_inventory") or []) != m.get("source_inventory_sha256"):
        raise IndexUnverified("MIML_SOURCE_INVENTORY_MISMATCH", "the store's manual renditions differ from those the index covers")
    pub = m.get("public_inventory")
    if isinstance(pub, list) and inventory_sha256(pub) != m.get("public_inventory_sha256"):
        raise IndexUnverified("MIML_PUBLIC_INVENTORY_UNRECORDED", "public inventory does not hash to its recorded value")
    issue = public_set_issues(pub, load_restricted(restricted_register))
    if issue:
        raise IndexUnverified(*issue)
    entries = artifact_entries(artifact, d)
    if entries < 1 or m["coverage"].get("entries", 0) < 1:
        raise IndexUnverified("MIML_NO_COVERAGE", f"{artifact} has zero manual entries")
    if entries != m["coverage"]["entries"]:
        raise IndexUnverified("MIML_COVERAGE_MISMATCH", f"{artifact} holds {entries} entries; the manifest attests {m['coverage']['entries']}")
    per = m["coverage"].get("per_rendition_entries")
    if per is not None:
        missing = [r["rendition_id"] for r in inv if int(per.get(r["rendition_id"], 0)) < 1]
        if missing:
            raise IndexUnverified("MIML_NO_COVERAGE", f"{len(missing)} covered rendition(s) contribute zero entries")
    if artifact == "disclosure_index":
        st = d.get("stats") or {}
        if st.get("renditions_indexed") is not None and int(st["renditions_indexed"]) != len(inv):
            raise IndexUnverified("MIML_NO_COVERAGE", "index renditions_indexed differs from the covered inventory")
    record = {"artifact": artifact, "verified": True, "manifest_sha256": msha, "artifact_sha256": asha,
              "key_commitment": m["key_commitment"], "source_inventory_sha256": m["source_inventory_sha256"],
              "coverage_entries": entries, "coverage_renditions": len(inv),
              "coverage_basis": "PER_RENDITION" if per is not None else "TOTAL_ONLY",
              "attestation": m["build"]["attestation"], "public_inventory_sha256": m.get("public_inventory_sha256"),
              "public_inventory_items": len(pub), "public_set_excluded": (m.get("public_set") or {}).get("excluded"),
              **pin_meta}
    return {"parsed": d, "key": key, "record": record}


def unverified_record(artifact: str, exc: IndexUnverified) -> dict:
    return {"artifact": artifact, "verified": False, "code": exc.code, "message": exc.message}


# ---------------------------------------------------------------- CLI
def inventory_from_tsv(tsv: Path) -> tuple[list[list[str]], str]:
    """Rows (class, path, sha256) of a PUBLIC_COMPARISON_SET.tsv, as recorded (not re-hashed), and the TSV's hash."""
    import csv
    raw = Path(tsv).read_bytes()
    with Path(tsv).open(encoding="utf-8", newline="") as fh:
        rows = sorted([r["class"], r["path"], r["sha256"]] for r in csv.DictReader(fh, delimiter="\t"))
    return rows, hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()


def attest(store_root: Path, artifact: str, public_manifest: Path, restricted_register=None) -> tuple[dict, str]:
    """RETROACTIVE manifest for an artifact already in the store: recorded inventory = the store's current one,
    checked against what the artifact itself records where it can be; public inventory = the rows of the
    comparison-set TSV the artifact was built from (refused if it holds a restricted item or an excluded class)."""
    pub, tsv_sha = inventory_from_tsv(public_manifest)
    reg = load_restricted(restricted_register)
    issue = public_set_issues(pub, reg)
    if issue:
        raise IndexUnverified(*issue)
    store = miml_store.PrivateTextStore(store_root)
    data, d = read_artifact(store.root, artifact)
    key = artifact_key(d)
    inv = source_inventory(store)
    entries = artifact_entries(artifact, d)
    if not inv or entries < 1:
        raise IndexUnverified("MIML_NO_COVERAGE", "refusing to attest an artifact with zero manual coverage")
    if int(d.get("n", -1)) != ARTIFACTS[artifact]["n"]:
        raise IndexUnverified("MIML_WINDOW_MISMATCH", f"{artifact} window must be {ARTIFACTS[artifact]['n']} words")
    extra = {}
    if artifact == "disclosure_index":
        st = d.get("stats") or {}
        if st.get("renditions_indexed") is not None and int(st["renditions_indexed"]) != len(inv):
            raise IndexUnverified("MIML_SOURCE_INVENTORY_MISMATCH",
                                  f"index records {st['renditions_indexed']} renditions; the store has {len(inv)} with derived text")
        extra = {k: st.get(k) for k in ("manual_9grams", "surviving_9grams", "surviving_by_region", "renditions_indexed")}
    m = make_manifest(artifact, artifact_bytes=data, key=key, n=int(d["n"]), inventory=inv, entries=entries,
                      per_rendition=None, attestation="RETROACTIVE", public_inventory=pub,
                      public_meta={"source": "PUBLIC_COMPARISON_SET_TSV", "tsv_sha256": tsv_sha,
                                   "restricted_register_sha256": reg["register_sha256"]},
                      extra_coverage=extra)
    _, msha = write_manifest(store.root, m)
    return m, msha


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Attest and verify pinned MIML indexes (hashes and counts only)")
    ap.add_argument("--root", help=f"private store root (or env {miml_store.STORE_ENV})")
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("attest")
    t.add_argument("--artifact", choices=sorted(ARTIFACTS), required=True)
    t.add_argument("--public-manifest", type=Path, required=True,
                   help="the PUBLIC_COMPARISON_SET.tsv the artifact was built from (rows are recorded, never printed)")
    v = sub.add_parser("verify")
    v.add_argument("--artifact", choices=sorted(ARTIFACTS), action="append")
    v.add_argument("--pin", type=Path)
    a = ap.parse_args(argv)
    root = a.root or os.environ.get(miml_store.STORE_ENV)
    if a.cmd == "attest":
        try:
            m, msha = attest(Path(root), a.artifact, a.public_manifest)
        except IndexUnverified as exc:
            print(json.dumps({"attested": False, "code": exc.code, "message": exc.message}))
            return 2
        print(json.dumps({"attested": True, "pin_entry": {a.artifact: pin_entry(m, msha)}}, indent=1))
        return 0
    rc, out = 0, []
    for art in a.artifact or sorted(ARTIFACTS):
        try:
            out.append(verify(root, art, pin=a.pin)["record"])
        except IndexUnverified as exc:
            out.append(unverified_record(art, exc))
            rc = 2
    print(json.dumps(out, indent=1))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
