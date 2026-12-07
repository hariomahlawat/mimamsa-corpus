"""V3 Stream A F-1: derivative texts the eligible C16 copies need are fetched from the pinned generation (S1) and
shipped as text/<sha256>.txt (S4), so the site can verify them; nothing else is fetched or shipped."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

import fake_hf
from mimamsa_kbuild import hf_fetch
from mimamsa_kbuild.errors import BuildRefused
from mimamsa_kbuild.hf_fetch import FetchStats
from mimamsa_kbuild.release import c16_derivative_needs
from mimamsa_kbuild.stages import _c16_derivative_texts, _generation_derivatives

REV = "4" * 40
BASE = "legal_knowledge/producer_generations/CG-20261207-syn-derivs-0000000b/"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


T = {k: f"derivative text {k}\n".encode() for k in ("text", "img", "img_pending", "gate", "held", "absent")}
S = {k: sha(v) for k, v in T.items()}


def ident(doc, copy, *, texts=(), images=()):
    return {"doc_id": doc, "source_copy": {"sha256": copy},
            "text_derivatives": [{"derivative_id": f"d{i}", "derivative_text_sha256": s} for i, s in enumerate(texts)],
            "embedded_images": [{"ocr_state": st, "ocr_derivative_sha256": s} for st, s in images]}


def adm(doc, copy, eligible, *, rev=1, gate_derivative=None):
    gates = [{"gate_id": "G06", "receipt": {"derivative_sha256": gate_derivative}}] if gate_derivative else []
    return {"admission_id": f"ADM-{doc}-{rev}", "supersedes_admission_id": f"ADM-{doc}-{rev - 1}" if rev > 1 else None,
            "subject": {"doc_id": doc, "source_copy_sha256": copy}, "revision": rev, "application_eligible": eligible, "gates": gates}


IDS = [ident("a", "1" * 64, texts=[S["text"]], images=[("DONE", S["img"]), ("PENDING", S["img_pending"])]),
       ident("b", "2" * 64, texts=[S["absent"]]),
       ident("c", "3" * 64, texts=[S["held"]])]
ADMS = [adm("a", "1" * 64, True, gate_derivative=S["gate"]), adm("b", "2" * 64, True),
        adm("c", "3" * 64, True), adm("c", "3" * 64, False, rev=2)]   # c's effective admission is held


def test_needs_cover_eligible_text_image_and_gate_derivatives_only():
    assert c16_derivative_needs(IDS, ADMS) == {S["text"], S["img"], S["gate"], S["absent"]}


def _repo(tmp_path, files):
    fake = fake_hf.FakeHF({(fake_hf.REPO, REV): files})
    lister, opener = fake.transport(fake_hf.REPO, REV)
    return hf_fetch.PinnedRepo(fake_hf.REPO, REV, tmp_path / "cache", lister=lister, opener=opener,
                               transfer=hf_fetch.Transfer(max_workers=1, max_bytes_per_second=0, min_free_disk_bytes=1, retries=0))


class NoReg:
    def is_restricted(self, **_k):
        return False


def _gen_files(extra=None):
    jl = lambda rows: "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows).encode()
    files = {BASE + "identities.jsonl": jl(IDS), BASE + "admissions.jsonl": jl(ADMS)}
    dirs = {"text": "derivatives", "img": "image_ocr", "img_pending": "image_ocr", "gate": "page_ocr", "held": "derivatives"}
    for k, d in dirs.items():   # "absent" is not in the generation
        files[f"{BASE}{d}/{S[k][:2]}/{S[k]}.txt"] = T[k]
    files.update(extra or {})
    man = {"files": [{"path": n, "sha256": sha(files[BASE + n])} for n in ("identities.jsonl", "admissions.jsonl")]}
    return files, man


def test_s1_fetches_exactly_the_needed_derivatives(tmp_path):
    files, man = _gen_files()
    repo = _repo(tmp_path, files)
    got = repo.fetch([BASE + f["path"] for f in man["files"]], register=NoReg())
    der = _generation_derivatives(repo, man, BASE, got, NoReg())
    assert {v["sha256"] for v in der.values()} == {S["text"], S["img"], S["gate"]}
    for v in der.values():
        assert repo.cas_path(v["sha256"]).read_bytes() == next(b for b in T.values() if sha(b) == v["sha256"])


def test_s1_refuses_a_derivative_whose_bytes_do_not_match_its_name(tmp_path):
    files, man = _gen_files()
    files[f"{BASE}derivatives/{S['text'][:2]}/{S['text']}.txt"] = b"tampered\n"
    repo = _repo(tmp_path, files)
    got = repo.fetch([BASE + f["path"] for f in man["files"]], register=NoReg())
    with pytest.raises(BuildRefused):
        _generation_derivatives(repo, man, BASE, got, NoReg())


def test_s4_ships_needed_derivatives_not_already_shipped(tmp_path):
    paths = {}
    for k in ("text", "img", "gate"):
        p = tmp_path / S[k]
        p.write_bytes(T[k])
        paths[S[k]] = p

    class Inp:
        derivatives = paths
    out = _c16_derivative_texts(Inp(), {"identities": IDS, "admissions": ADMS}, [{"doc_id": "a", "text_sha256": S["text"]}])
    # the v1 text already ships S["text"]; S["absent"] is not in the generation (the site fails that copy closed)
    assert out == {f"text/{S['img']}.txt": paths[S["img"]], f"text/{S['gate']}.txt": paths[S["gate"]]}
