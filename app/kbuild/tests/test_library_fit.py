import hashlib
import json
import os
import shutil
import subprocess

import pytest

from mimamsa_kbuild import REPO, library_fit as fit, product_inputs
from mimamsa_kbuild.errors import BuildRefused

REPAIRS = fit.load((REPO / fit.RULES).read_bytes())
HAS = fit.in_source(REPAIRS, REPO)


def library(change=None, leave_out=None):
    out = []
    for r in REPAIRS:
        for d, pages in r["documents"].items():
            if d != leave_out:
                out.append({"doc_id": d, "source_copy_sha256": "1", "pages": [{"page": 1, "text_sha256": "t"}, *(
                    {"page": int(p), "text_sha256": "scan" if (d, p) == change else t[0]} for p, t in pages.items())]})
    return out + [{"doc_id": "another", "source_copy_sha256": "2", "pages": [{"page": 1, "text_sha256": "x"}]}]


def test_the_program_of_this_commit_has_every_repair_it_lists():
    assert HAS == {r["id"] for r in REPAIRS}   # a repair taken out of the code must be taken out of the list, knowingly
    assert sum(len(p) for r in REPAIRS for p in r["documents"].values()) == 30


def test_repair_and_pages_together_fit():
    assert fit.check(REPAIRS, HAS, library()) == []


def test_every_page_is_needed():
    for d, pages in REPAIRS[0]["documents"].items():
        for p in pages:
            assert fit.check(REPAIRS, HAS, library(change=(d, p))) == [("PAGE_NOT_CORRECTED", d, int(p))]


def test_a_missing_document_and_a_missing_page_are_found():
    d = "rules-aft-procedure-rules-2008"
    assert fit.check(REPAIRS, HAS, library(leave_out=d)) == [("DOCUMENT_NOT_HELD", d, None)]
    lib = library()
    lib[0]["pages"].pop()
    assert [f[0] for f in fit.check(REPAIRS, HAS, lib)] == ["PAGE_NOT_CORRECTED"]


def test_the_pages_without_the_repair_are_found():
    assert {f[0] for f in fit.check(REPAIRS, set(), library())} == {"PROGRAM_LACKS_REPAIR"}
    assert fit.check(REPAIRS, set(), []) == []


def test_the_signed_build_refuses_them_apart():
    product_inputs.require_library_fit(library())
    for lib in (library(change=("rules-aft-procedure-rules-2008", "23")), [], library(leave_out="rules-aft-amendment-procedure-rules-2011")):
        with pytest.raises(BuildRefused, match="LIBRARY_FIT"):
            product_inputs.require_library_fit(lib)


def test_a_made_up_library_may_lack_the_documents_but_not_hold_them_wrongly():
    product_inputs.require_library_fit([], fixture=True)
    with pytest.raises(BuildRefused, match="PAGE_NOT_CORRECTED"):
        product_inputs.require_library_fit(library(change=("rules-aft-procedure-rules-2008", "23")), fixture=True)


def test_an_unreadable_or_absent_list_refuses(tmp_path):
    with pytest.raises(BuildRefused, match="LIBRARY_FIT"):
        product_inputs.require_library_fit(library(), tmp_path)
    for bad in (b"{}", b'{"format": "mimamsa-library-fit/1", "repairs": []}', b'{"format": "mimamsa-library-fit/1", "repairs": [{"id": "a", "documents": {"d": {}}}]}'):
        with pytest.raises(ValueError, match="LIBRARY_FIT"):
            fit.load(bad)


@pytest.mark.parametrize("held, vectors, says", [(True, False, "REACHED_THE_VECTORS"), (False, False, "LIBRARY: this program and this library do not belong together"),
                                                 (True, True, "MEANING: the search data does not cover this library")])
def test_the_evaluation_build_script_asks(tmp_path, monkeypatch, held, vectors, says):
    """The real script and the real check in a small repository; what the script starts before them is a stand-in. Fails when the call is removed."""
    repo, site = tmp_path / "repo", tmp_path / "site"
    code = {r["code"] for r in REPAIRS}
    for rel in {"tools/dev/New-InternalBuild.ps1", "tools/release/check_library_fit.py", "app/kbuild/mimamsa_kbuild/library_fit.py", fit.RULES, *code}:
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO / rel, repo / rel)
    for rel, text in {"tools/dev/Start-ResearchCandidate.ps1": "param($Settings, $PdfjsDist, $Out, [switch]$BuildOnly)\nNew-Item -ItemType Directory $Out | Out-Null\n",
                      "tools/quotation/check_register.py": "", "config/research/wp7.json": '{"tables": {}}', "config/restricted_material.json": "{}"}.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text, encoding="utf-8")
    git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "core.autocrlf=false", "-c", "commit.gpgsign=false"]
    for a in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "x"]):
        subprocess.run([*git, *a], check=True, capture_output=True)
    records = site / "generations" / "g1" / "records"
    records.mkdir(parents=True)
    (site / "ACTIVE").write_text("g1", encoding="utf-8")
    lib = library() if held else library(change=("rules-aft-procedure-rules-2008", "23"))
    (records / "derived_text.jsonl").write_text("".join(json.dumps(r) + "\n" for r in lib), encoding="utf-8")
    (tmp_path / "register.json").write_text("{}", encoding="utf-8")
    settings = {"Mimamsa:Site": str(site), "Mimamsa:Research:Agent:ProfileData": str(tmp_path),
                "Mimamsa:Quotation:PolicyFile": str(tmp_path / "register.json"), "Mimamsa:Quotation:PolicySha256": hashlib.sha256(b"{}").hexdigest(),
                "Mimamsa:Research:Agent:Meaning:VectorsFile": str(tmp_path / "REACHED_THE_VECTORS"), "Mimamsa:Research:Agent:Meaning:VectorsSha256": "0"}
    if vectors:   # everything is there and has its hash, but the program says that the vectors do not cover the library
        (tmp_path / "v.mvs").write_bytes(b"v")
        (tmp_path / "model" / "onnx").mkdir(parents=True)
        (tmp_path / "model" / "onnx" / "model_int8.onnx").write_bytes(b"m")
        settings |= {"Mimamsa:Research:Agent:Meaning:VectorsFile": str(tmp_path / "v.mvs"), "Mimamsa:Research:Agent:Meaning:VectorsSha256": hashlib.sha256(b"v").hexdigest(),
                     "Mimamsa:Research:Agent:Meaning:ModelDir": str(tmp_path / "model"), "Mimamsa:Research:Agent:Meaning:ModelSha256": hashlib.sha256(b"m").hexdigest()}
        stub = tmp_path / "bin"
        stub.mkdir()
        if os.name == "nt":
            (stub / "dotnet.cmd").write_text('@echo off\nif "%2"=="--check-meaning" exit /b 1\nexit /b 0\n', encoding="ascii")
        else:
            (stub / "dotnet").write_text('#!/bin/sh\n[ "$2" != "--check-meaning" ]\n', encoding="ascii")
            (stub / "dotnet").chmod(0o755)
        monkeypatch.setenv("PATH", str(stub) + os.pathsep + os.environ["PATH"])
    (tmp_path / "settings.json").write_text(json.dumps(settings), encoding="utf-8")
    launch = {"port": 1, "pgPort": 1, "database": "abc", **{k: "x" for k in ("pgBin", "pgData", "adminRole", "adminPasswordFile", "appRole", "appPasswordFile")}}
    (tmp_path / "launch.json").write_text(json.dumps(launch), encoding="utf-8")
    r = subprocess.run(["pwsh", "-NoProfile", "-NonInteractive", "-File", str(repo / "tools/dev/New-InternalBuild.ps1"), "-Settings", str(tmp_path / "settings.json"),
                        "-PdfjsDist", str(tmp_path), "-Out", str(tmp_path / "out"), "-Launch", str(tmp_path / "launch.json")],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    assert r.returncode != 0 and says in r.stdout + r.stderr, (r.stdout + r.stderr)[-1500:]   # with fitting pages it goes on, to the vectors that are not there
