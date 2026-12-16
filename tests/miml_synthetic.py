"""Synthetic private MIML store for V3A-05 tests: invented manual text only, in a temporary folder outside every Git
tree. Never touches the real store. Builds and attests both the 9-word index and the 12-word fingerprints and
writes a pin file for them (passed explicitly; the committed pin is never used by these tests)."""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "legal_audit"))
import miml_disclosure_check as D  # noqa: E402
import miml_index_pin as P  # noqa: E402
import miml_leak_guard as G  # noqa: E402
import miml_store as S  # noqa: E402

SYN = ("zorvath quillon brambeth toxendral maffick ulverine presk gondrel vashti omberly kretch lunisk parvane draffle "
       "estrom wyvelt").split()
CANARY_PREFIX = "canarymiml"


def uniq_words(seed: int, n: int, prefix: str = "") -> list[str]:
    """Distinct synthetic tokens so every window is unique."""
    return [f"{prefix}{SYN[(seed + i) % len(SYN)]}{seed}x{i}" for i in range(n)]


def empty_register(base: Path) -> Path:
    p = base / "restricted_register.json"
    p.write_text(json.dumps({"schema_version": 1, "purpose": "synthetic", "items": []}), encoding="utf-8")
    return p


def make_store(base: Path, manual_words: list[str], *, public_texts: dict[str, str] | None = None,
               register: Path | None = None) -> dict:
    """Store with one synthetic original + derived rendition; public dir; both artifacts built, attested, pinned."""
    base = Path(base)
    store = S.PrivateTextStore(base / "store", create=True)
    orig = base / "originals"
    orig.mkdir()
    data = ("SYNTHETIC ORIGINAL\n" + " ".join(uniq_words(99, 50))).encode("utf-8")
    (orig / "MML 1.doc").write_bytes(data)
    man = base / "manifest.csv"
    with man.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["filename", "bytes", "sha256", "source_type", "review_status", "access_marking",
                    "original_file_unchanged", "repository_path"])
        w.writerow(["MML 1.doc", len(data), hashlib.sha256(data).hexdigest(), "manual_user_upload", "UNVERIFIED",
                    "NOT_YET_ASSESSED", "YES", "x"])
    recs = S.admit_originals(store, orig, manifest_path=man, admitted_from="SYNTHETIC_TEST", expected_names=["MML 1.doc"])
    derived = base / "derived.txt"
    derived.write_text(" ".join(manual_words), encoding="utf-8")
    S.admit_derived(store, recs[0]["rendition_id"], derived, tool_versions={"t": "synthetic"}, locator_format="DOC_LINE")
    pub = base / "public"
    pub.mkdir()
    for name, text in (public_texts or {"act-synthetic.txt": "placeholder public statute text"}).items():
        (pub / name).write_text(text, encoding="utf-8")
    register = register or empty_register(base)
    reg = P.load_restricted(register)
    _, msha9, pin9 = D.build_and_attest(store, [pub], register=reg)
    _, msha12, pin12 = G.build_and_attest(store, [pub], register=reg)
    pin = base / "index_pins.json"
    write_pin(pin, {"disclosure_index": pin9, "fingerprints": pin12})
    return {"store": store, "root": store.root, "pin": pin, "register": register, "public": pub,
            "pins": {"disclosure_index": pin9, "fingerprints": pin12}}


def write_pin(path: Path, pins: dict) -> None:
    path.write_text(json.dumps({"format": P.PINS_FORMAT, "pins": pins}, indent=1) + "\n", encoding="utf-8")
