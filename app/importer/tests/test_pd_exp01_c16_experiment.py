"""PD-EXP-01 (owner, 18 Dec 2026), site importer: an EXPERIMENT_UNVERIFIED corrected text of a C16-governed copy that
names exactly the copy's G06-verified derivative is served in its place only for a -exp- release imported in development
mode; the generation records it (c16_experiment). Any other release, or a marker naming another derivative, is quarantined
exactly as V3A-02 requires (C16_SERVED_TEXT_NOT_G06_BOUND). Synthetic bytes only, through a signed bundle."""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import pytest  # noqa: E402

import c16_cases as cc  # noqa: E402
from mimamsa_importer import active_generation, c16  # noqa: E402
from test_v3a02_g06_binding import _bundle, _copy  # noqa: E402


def _run(tmp_path, monkeypatch, *, release, marker):
    hn = cc.C16Harness(tmp_path / "work")
    real = cc.v1_derived

    def marked(doc_id, sha, text, path, pages):
        d = real(doc_id, sha, text, path, pages)
        if doc_id == cc.DOC_A and marker is not None:
            d["pipeline"]["tools"] = {c16.C16_EXPERIMENT_TOOL: c16.C16_EXPERIMENT_VALUE, c16.C16_EXPERIMENT_G06_TOOL: marker(g06)}
        return d

    files, arts, _, adms = cc.exchange(hn.cp)
    g06 = cc.h(hn.cp.a_text)
    bound = hn.cp.a_text
    hn.cp.a_pages = [p.replace("section", "sect1on") for p in hn.cp.a_pages]   # the corrected (different) text
    hn.cp.a_text = cc.derivative_text(hn.cp.a_pages)
    monkeypatch.setattr(cc, "v1_derived", marked)
    b = hn.bundle(exchange_files=files, artefacts=arts, extra={f"text/{g06}.txt": (bound, "text")}, release=release)
    site = tmp_path / "site"
    r = hn.run(b, site)
    assert r.activated, r.refused_reasons
    return hn, r, site, g06


EXP = "R16-b01-exp-1-20261218-00000001"


def test_an_experiment_development_import_serves_the_marked_correction(tmp_path, monkeypatch):
    hn, r, site, g06 = _run(tmp_path, monkeypatch, release=EXP, marker=lambda g: g)
    a = _copy(r, cc.DOC_A)
    assert a["outcome"] == "ELIGIBLE" and a["served"] and "C16_SERVED_TEXT_NOT_G06_BOUND" not in a["codes"]
    gen = active_generation(site)
    assert gen["import_mode"] == "development"
    assert gen["c16_experiment"] == {"marking": "EXPERIMENT_UNVERIFIED",
                                     "rebound": [[cc.DOC_A, cc.h(hn.cp.a), cc.h(hn.cp.a_text), g06]]}


@pytest.mark.parametrize("release,marker", [
    ("R16-b01-synthetic-20261218-00000001", lambda g: g),          # not an experiment release
    (EXP, lambda g: "b" * 64),                                     # names another derivative
    (EXP, None),                                                   # unmarked corrected text
])
def test_every_other_case_is_quarantined(tmp_path, monkeypatch, release, marker):
    _, r, site, _ = _run(tmp_path, monkeypatch, release=release, marker=marker)
    a = _copy(r, cc.DOC_A)
    assert a["outcome"] == "QUARANTINED" and not a["served"] and "C16_SERVED_TEXT_NOT_G06_BOUND" in a["codes"]
    assert "c16_experiment" not in active_generation(site)


def test_a_production_import_never_honours_the_marker():
    assert c16.experiment_release(EXP, "development") and not c16.experiment_release(EXP, "production")
    assert not c16.experiment_release("R16-b01-synthetic-20261218-00000001", "development")
