"""An installed site must offer what the release's evaluated search needs, or Setup must say so before the release is activated."""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SETUP = REPO / "tools" / "release" / "offline_bundle" / "setup" / "Mimamsa-Setup.ps1"
HARNESS = REPO / "tests" / "fixtures" / "setup_product_harness.ps1"
PROFILE = REPO / "config" / "research" / "wp7.json"
PS = shutil.which("powershell") or shutil.which("pwsh")
pytestmark = pytest.mark.skipif(sys.platform != "win32" or PS is None, reason="Windows Setup harness; needs Windows PowerShell")
FILES = ["part1_paras.private.json", "part1_refs_v2.private.json", "provision_units.private.json"]


@pytest.fixture
def root(tmp_path):
    (tmp_path / "data" / "site").mkdir(parents=True)
    (tmp_path / "app").mkdir()
    m = tmp_path / "package" / "meaning"
    (m / "bge-m3" / "onnx").mkdir(parents=True)
    (m / "bge-m3" / "onnx" / "model_int8.onnx").write_bytes(b"model")
    (m / "MODEL.json").write_text(json.dumps({"folder": "bge-m3", "model_sha256": "a" * 64, "tokenizer_sha256": "b" * 64}))
    s = tmp_path / "manual"
    s.mkdir()
    for f in FILES:
        (s / f).write_text("{}")
    (s / "manual_reader.json").write_text(json.dumps({"schema": "manual-reader-1", "publication": "TEXT_ADMIN", "decision_ref": "made up",
                                                      "files": {f: hashlib.sha256(b"{}").hexdigest() for f in FILES}}))
    (s / "something-else.txt").write_text("not to be copied")
    return tmp_path


def setup(root, case, manual=False):
    a = [PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(HARNESS), "-Script", str(SETUP), "-Root", str(root), "-Case", case]
    p = subprocess.run(a + (["-ManualStore", str(root / "manual")] if manual else []), capture_output=True, text=True, timeout=120)
    assert p.returncode == 0, p.stdout + p.stderr
    r = json.loads(p.stdout)
    r["env"] = dict(x.split("=", 1) for x in r["env"])
    return r


def release_with(root, profile):
    d = root / "data" / "site" / "generations" / "G1" / "research-profile"
    d.mkdir(parents=True)
    (d / "profile.json").write_text(profile, encoding="utf-8")


def test_the_site_is_given_every_setting_the_evaluated_profile_requires(root):
    release_with(root, PROFILE.read_text(encoding="utf-8"))
    r = setup(root, "model stage", manual=True)
    assert r["error"] == ""
    need = json.loads(PROFILE.read_text(encoding="utf-8"))
    env = {k.replace("__", ":"): v for k, v in r["env"].items()}
    assert {k: env.get(k) for k in need["requires"]} == need["requires"]
    from_release = {"Mimamsa:Research:Agent:Meaning:VectorsFile", "Mimamsa:Research:Agent:Meaning:VectorsSha256", "Mimamsa:Quotation:PolicyFile"}
    assert set(need["requires_set"]) - from_release <= set(env) and not from_release & set(env)     # those three come with the signed release
    assert env["Mimamsa:Research:Agent:Meaning:ModelSha256"] == "a" * 64 and env["Mimamsa:Research:Agent:Meaning:TokenizerSha256"] == "b" * 64
    assert env["Mimamsa:ProvisionView:Enabled"] == "true"
    assert (Path(env["Mimamsa:Research:Agent:Meaning:ModelDir"]) / "onnx" / "model_int8.onnx").is_file()
    # staging re-embeds a sample with the same model and the same words
    argv = r["argv"]
    assert argv[argv.index("--meaning-model") + 1] == env["Mimamsa:Research:Agent:Meaning:ModelDir"]
    assert argv[argv.index("--manual-units") + 1] == env["Mimamsa:Manual:Reader:StorePath"]


# Every setting of the evaluation build (r6, commit b460ace9) that decides what a question finds, with its value where that is not a path or hash.
EVALUATED = {
    "Research:Agent:Enabled": "true", "Research:Agent:Improved": "true", "Research:Agent:Notices": "true", "Research:Agent:Profile": None,
    "Research:Agent:ProfileSha256": None, "Research:Agent:ProfileData": None, "Research:Agent:Meaning:ModelDir": None,
    "Research:Agent:Meaning:ModelSha256": None, "Research:Agent:Meaning:TokenizerSha256": None, "Research:Agent:Meaning:VectorsFile": None,
    "Research:Agent:Meaning:VectorsSha256": None, "Quotation:PolicyFile": None, "Quotation:PolicySha256": None, "ProvisionView:Enabled": "true",
    "Manual:Reader:Enabled": "true", "Manual:Reader:StorePath": None, "Manual:Reader:ManifestPath": None,
    "Search:Engine": "disk", "Search:IndexDir": None, "Text:Store": "disk", "Text:Dir": None, "Site": None, "RestrictedRegister": None,
}
FROM_THE_RELEASE = {"Research:Agent:Profile", "Research:Agent:ProfileSha256", "Research:Agent:ProfileData", "Research:Agent:Meaning:VectorsFile",
                    "Research:Agent:Meaning:VectorsSha256", "Quotation:PolicyFile", "Quotation:PolicySha256"}
# what an installed site has besides, none of which changes what is found
OF_A_SITE = {"DbSchema", "Research:Agent:Synthesis", "Feedback:Path", "Activation:Enabled", "Activation:Pipe", "Activation:KeyFile",
             "Activation:AllowedSids", "Activation:DevelopmentTrust"}


def test_an_installed_site_searches_with_the_settings_of_the_evaluation_build_and_no_others(root):
    r = setup(root, "model", manual=True)
    env = {k.removeprefix("Mimamsa__").replace("__", ":"): v for k, v in r["env"].items() if k.startswith("Mimamsa__")}
    assert set(env) == (set(EVALUATED) - FROM_THE_RELEASE) | OF_A_SITE
    assert {k: env[k] for k, v in EVALUATED.items() if v and k in env} == {k: v for k, v in EVALUATED.items() if v}
    assert env["Research:Agent:Synthesis"] == "false"


def test_private_text_of_an_interrupted_run_is_removed_by_the_next_one(root):
    d = root / "data" / "manual.incoming"
    d.mkdir()
    (d / FILES[0]).write_text("{}")
    r = setup(root, "model")
    assert r["error"] == "" and not r["left"] and r["manual"] == []


def test_only_the_named_files_of_the_manual_are_copied_and_its_folder_is_closed(root):
    r = setup(root, "model", manual=True)
    assert sorted(r["manual"]) == sorted(FILES + ["manual_reader.json"])
    assert r["readable"] == 0      # the folder is closed before the first private file is in it
    assert "/inheritance:r" in r["rights"][0] and "MimamsaWeb:(OI)(CI)RX" in r["rights"][0]


@pytest.mark.parametrize("case,manual,code", [("model stage", False, "MANUAL_STORE_NEEDED"), ("stage", True, "SEARCH_MODEL_NEEDED")])
def test_a_release_whose_needs_are_not_met_is_not_staged(root, case, manual, code):
    release_with(root, PROFILE.read_text(encoding="utf-8"))
    r = setup(root, case, manual)
    assert r["error"].startswith(code) and r["argv"] == []


def test_a_site_without_model_and_manual_is_as_before(root):
    r = setup(root, "stage")
    assert r["error"] == "" and not [k for k in r["env"] if "Meaning" in k or "Manual" in k or "Improved" in k or "ProvisionView" in k]
    assert "Mimamsa__Research__Agent__ModelPath" in r["env"]      # R1 as it was
    assert "--meaning-model" not in r["argv"] and "--manual-units" not in r["argv"]


@pytest.mark.parametrize("harm", ["changed", "missing", "no manifest", "other format"])
def test_a_faulty_manual_folder_is_refused_and_the_one_in_place_stays(root, harm):
    assert setup(root, "model", manual=True)["error"] == ""
    s, f = root / "manual", root / "manual" / FILES[0]
    if harm == "changed":
        f.write_text("{ }")
    elif harm == "missing":
        f.unlink()
    elif harm == "no manifest":
        (s / "manual_reader.json").unlink()
    else:
        (s / "manual_reader.json").write_text('{"schema": "other"}')
    r = setup(root, "model", manual=True)
    assert r["error"].startswith("MANUAL_STORE_REFUSED")
    assert (root / "data" / "manual" / FILES[0]).read_text() == "{}"
