"""tools/release/offline_bundle.py: full and update assembly, verification, pinned identities, exclusion scan."""
import hashlib
import json
import os
import io
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parents[1] / "tools" / "release" / "offline_bundle.py"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def tree(root, files):
    root.mkdir(parents=True, exist_ok=True)
    lines = []
    for rel, data in sorted(files.items()):
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        lines.append(f"{sha(data)} *{rel}\n")
    (root / "SHA256SUMS").write_bytes("".join(lines).encode())
    return sha("".join(lines).encode())


def wheel(members):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for n, d in members.items():
            z.writestr(n, d)
    return buf.getvalue()


WHEEL = wheel({"pkg/__init__.py": b"x = 1\n"})
KEY = b"-----BEGIN OPENSSH PRIVATE KEY-----\nb3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQAAAAAAAAABAAAAMwAAAAtzc2gtZWQyNTUxOQ"


def run(*args):
    p = subprocess.run([sys.executable, "-I", str(TOOL), *map(str, args)], capture_output=True, text=True)
    return p.returncode, json.loads(p.stdout.strip().splitlines()[-1])


@pytest.fixture
def inputs(tmp_path):
    app_id = tree(tmp_path / "pkg", {"bin/web/app.dll": b"web-1", "model/m.onnx": b"model"})
    corp_id = tree(tmp_path / "rel", {"RELEASE.json": b"{}", "text/a.txt": b"a judgment"})
    (tmp_path / "rel" / "SHA256SUMS.sig").write_bytes(b"sig")
    (tmp_path / "trust.json").write_bytes(b'{"keys": []}')
    pre = tmp_path / "pre"
    (pre / "wheels").mkdir(parents=True)
    (pre / "wheels" / "x.whl").write_bytes(WHEEL)
    (pre / "vc.exe").write_bytes(b"vc")
    wheels_id = sha(f"{sha(WHEEL)}  x.whl\n".encode())
    (pre / "PREREQUISITES.json").write_text(json.dumps({"items": [
        {"name": "vc", "file": "vc.exe", "sha256": sha(b"vc"), "version": "14"},
        {"name": "wheels", "file": "wheels", "sha256": wheels_id, "version": "1"}]}))
    return tmp_path, app_id, corp_id


def spec(tmp, app_id, corp_id, kind="full", base=None, required=("vc", "wheels")):
    s = {"release": "T1", "kind": kind, "signing": {"class": "DEVELOPMENT"}, "qualification": {"state": "test"}, "restrictions": {},
         "components": [
             {"name": "application", "type": "tree", "path": "app", "source": "<T>/pkg", "identity": app_id},
             {"name": "corpus", "type": "tree", "path": "corpus/release", "source": "<T>/rel", "identity": corp_id,
              "extra_files": {"SHA256SUMS.sig": sha(b"sig")}},
             {"name": "trust", "type": "files", "path": "corpus/trust", "files": {"trust_list.json": {"source": "<T>/trust.json", "sha256": sha(b'{"keys": []}')}}},
             {"name": "prerequisites", "type": "prerequisites", "path": "prerequisites", "source": "<T>/pre",
              "required": [{"name": n} for n in required]}]}
    if base:
        s["base_bundle_json"] = str(base)
    p = tmp / f"spec-{kind}-{len(os.listdir(tmp))}.json"
    p.write_text(json.dumps(s))
    return p


def test_full_assemble_and_verify(inputs):
    tmp, app_id, corp_id = inputs
    code, o = run("assemble", "--spec", spec(tmp, app_id, corp_id), "--out", tmp / "b", "--root", f"T={tmp}")
    assert code == 0 and o["status"] == "COMPLETE", o
    code, v = run("verify", "--bundle", tmp / "b")
    assert code == 0 and v["ok"] and v["bundle_id"] == o["bundle_id"]
    meta = json.loads((tmp / "b" / "BUNDLE.json").read_text())
    assert meta["rebuilt_anything"] is False and meta["applies_to"] is None
    assert (tmp / "b" / "prerequisites" / "wheels" / "x.whl").read_bytes() == WHEEL
    assert not (tmp / "b.staging").exists()


def test_verify_detects_tamper_and_unlisted(inputs):
    tmp, app_id, corp_id = inputs
    run("assemble", "--spec", spec(tmp, app_id, corp_id), "--out", tmp / "b", "--root", f"T={tmp}")
    (tmp / "b" / "app" / "model" / "m.onnx").write_bytes(b"modeX")
    (tmp / "b" / "extra.txt").write_bytes(b"x")
    code, v = run("verify", "--bundle", tmp / "b")
    assert code == 1 and "app/model/m.onnx" in v["mismatch"] and "extra.txt" in v["unlisted"] and "application" in v["component_failures"]


def test_refuses_identity_mismatch_and_cleans_staging(inputs):
    tmp, app_id, corp_id = inputs
    code, o = run("assemble", "--spec", spec(tmp, "0" * 64, corp_id), "--out", tmp / "b", "--root", f"T={tmp}")
    assert code == 2 and "pinned" in o["refused"]
    assert not (tmp / "b").exists() and not (tmp / "b.staging").exists()


def test_refuses_input_changed_against_own_manifest(inputs):
    tmp, app_id, corp_id = inputs
    (tmp / "rel" / "text" / "a.txt").write_bytes(b"changed")
    code, o = run("assemble", "--spec", spec(tmp, app_id, corp_id), "--out", tmp / "b", "--root", f"T={tmp}")
    assert code == 2 and "text/a.txt" in o["refused"]


@pytest.mark.parametrize("rel,data", [("text/k.txt", b"-----BEGIN OPENSSH PRIVATE KEY-----\nb3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQAAAAAAAAABAAAAMwAAAAtzc2gtZWQyNTUxOQ"), ("secrets/x.json", b"{}"), ("text/db.pw", b"x"),
                                      ("text/t.txt", b"token hf_" + b"a" * 34), ("text/site.sql", b"select 1"), ("text/k.pem", b"x"),
                                      ("text/c.json", b'{"Db": "Host=h;Username=u;Password=s3cr3t-value"}'),
                                      # beyond the first scan chunk (16 MiB): no file is too large to scan
                                      ("text/big.txt", b"a" * (17 << 20) + KEY)],
                         # short ids: a 17 MiB id would reach PYTEST_CURRENT_TEST and break spawning the assembler
                         ids=["ssh-key", "secrets-dir", "pw-file", "hf-token", "sql", "pem", "conn-password", "key-after-16MiB"])
def test_exclusion_scan_refuses(inputs, rel, data):
    tmp, app_id, corp_id = inputs
    files = {"RELEASE.json": b"{}", "text/a.txt": b"a judgment", rel: data}
    corp_id = tree(tmp / "rel", files)
    code, o = run("assemble", "--spec", spec(tmp, app_id, corp_id), "--out", tmp / "b", "--root", f"T={tmp}")
    assert code == 2 and "exclusion scan" in o["refused"], o


def test_missing_prerequisite_refused_unless_incomplete(inputs):
    tmp, app_id, corp_id = inputs
    sp = spec(tmp, app_id, corp_id, required=("vc", "wheels", "postgres"))
    code, o = run("assemble", "--spec", sp, "--out", tmp / "b", "--root", f"T={tmp}")
    assert code == 2 and "postgres" in o["refused"]
    code, o = run("assemble", "--spec", sp, "--out", tmp / "b", "--root", f"T={tmp}", "--allow-incomplete")
    assert code == 0 and o["status"].startswith("INCOMPLETE") and o["incomplete"] == ["postgres"]


def test_update_bundle_carries_only_changes_and_binds_base(inputs):
    tmp, app_id, corp_id = inputs
    run("assemble", "--spec", spec(tmp, app_id, corp_id), "--out", tmp / "b1", "--root", f"T={tmp}")
    base = tmp / "b1" / "BUNDLE.json"
    corp2 = tree(tmp / "rel", {"RELEASE.json": b'{"v": 2}', "text/a.txt": b"a judgment"})
    code, o = run("assemble", "--spec", spec(tmp, app_id, corp2, kind="update", base=base), "--out", tmp / "u", "--root", f"T={tmp}")
    assert code == 0, o
    meta = json.loads((tmp / "u" / "BUNDLE.json").read_text())
    assert meta["applies_to"]["bundle_id"] == sha((tmp / "b1" / "SHA256SUMS").read_bytes())
    changed = {c["name"] for c in meta["components"] if not c.get("unchanged_from_base")}
    assert changed == {"corpus"}
    assert not (tmp / "u" / "app").exists() and (tmp / "u" / "corpus" / "release" / "RELEASE.json").exists()
    assert run("verify", "--bundle", tmp / "u")[1]["ok"]


def test_update_with_read_only_unchanged_inputs(inputs):
    # the accepted package is stored read-only; its unchanged staging copy must still be dropped from an update
    import stat
    tmp, app_id, corp_id = inputs
    run("assemble", "--spec", spec(tmp, app_id, corp_id), "--out", tmp / "b1", "--root", f"T={tmp}")
    corp2 = tree(tmp / "rel", {"RELEASE.json": b'{"v": 2}', "text/a.txt": b"a judgment"})
    ro = [p for p in (tmp / "pkg").rglob("*") if p.is_file()]
    for p in ro:
        p.chmod(stat.S_IREAD)
    try:
        code, o = run("assemble", "--spec", spec(tmp, app_id, corp2, kind="update", base=tmp / "b1" / "BUNDLE.json"),
                      "--out", tmp / "u", "--root", f"T={tmp}")
        assert code == 0, o
        assert not (tmp / "u" / "app").exists() and run("verify", "--bundle", tmp / "u")[1]["ok"]
    finally:
        for p in ro:
            p.chmod(stat.S_IWRITE | stat.S_IREAD)


def test_unresolved_placeholder_refused(inputs):
    tmp, app_id, corp_id = inputs
    code, o = run("assemble", "--spec", spec(tmp, app_id, corp_id), "--out", tmp / "b")
    assert code == 2 and "placeholder" in o["refused"]


def test_connection_string_placeholders_are_not_secrets(inputs):
    tmp, app_id, corp_id = inputs
    files = {"RELEASE.json": b"{}", "text/a.txt": b"a judgment", "text/doc.md": b"Password=<pw> or Password=$pw or Password=%PW%",
             # library code seen in the RC-3 inputs: a PEM header constant and password keyword arguments
             "text/ssh.py": b'_SK_START = b"-----BEGIN OPENSSH PRIVATE KEY-----"\n_SK_END = b"-----END OPENSSH PRIVATE KEY-----"\n',
             "text/cli.py": b"pdfium.PdfDocument(args.input, password=args.password, autoclose=True)",
             "text/w.mjs": b"(s.fieldFlags=0);s.password=this.hasFieldFlag(x)"}
    corp_id = tree(tmp / "rel", files)
    code, o = run("assemble", "--spec", spec(tmp, app_id, corp_id), "--out", tmp / "b", "--root", f"T={tmp}")
    assert code == 0, o


@pytest.mark.parametrize("data", [wheel({"pkg/k.py": KEY}), wheel({"secrets/x.json": b"{}"}), b"not a zip"])
def test_exclusion_scan_inspects_archives(inputs, data):
    tmp, app_id, corp_id = inputs
    pre = tmp / "pre"
    (pre / "wheels" / "x.whl").write_bytes(data)
    meta = json.loads((pre / "PREREQUISITES.json").read_text())
    meta["items"][1]["sha256"] = sha(f"{sha(data)}  x.whl\n".encode())
    (pre / "PREREQUISITES.json").write_text(json.dumps(meta))
    code, o = run("assemble", "--spec", spec(tmp, app_id, corp_id), "--out", tmp / "b", "--root", f"T={tmp}")
    assert code == 2 and "exclusion scan" in o["refused"], o


def test_chained_updates_keep_unchanged_extra_file_pins(inputs):
    # full bundle, then two updates with identical inputs: the second must still see the corpus (and its .sig pin) as
    # unchanged, comparing against the first update's record of it
    tmp, app_id, corp_id = inputs
    run("assemble", "--spec", spec(tmp, app_id, corp_id), "--out", tmp / "b1", "--root", f"T={tmp}")
    code, o = run("assemble", "--spec", spec(tmp, app_id, corp_id, kind="update", base=tmp / "b1" / "BUNDLE.json"), "--out", tmp / "u1", "--root", f"T={tmp}")
    assert code == 0, o
    u1 = {c["name"]: c for c in json.loads((tmp / "u1" / "BUNDLE.json").read_text())["components"]}
    assert u1["corpus"]["unchanged_from_base"] and u1["corpus"]["extra_files"]
    p = tmp / "spec-u2.json"
    p.write_text(spec(tmp, app_id, corp_id, kind="update", base=tmp / "u1" / "BUNDLE.json").read_text())
    code, o = run("assemble", "--spec", p, "--out", tmp / "u2", "--root", f"T={tmp}")
    assert code == 0, o
    u2 = {c["name"]: c for c in json.loads((tmp / "u2" / "BUNDLE.json").read_text())["components"]}
    assert u2["corpus"].get("unchanged_from_base") and not (tmp / "u2" / "corpus" / "release").exists()
    assert {n for n, c in u2.items() if not c.get("unchanged_from_base")} == {n for n, c in u1.items() if not c.get("unchanged_from_base")}
    assert run("verify", "--bundle", tmp / "u2")[1]["ok"]


def test_capabilities_only_when_the_spec_names_them(inputs):
    # R1.1 5.6: a spec may declare what its application supports; specs without it (R1-RC3) assemble unchanged
    tmp, app_id, corp_id = inputs
    run("assemble", "--spec", spec(tmp, app_id, corp_id), "--out", tmp / "b0", "--root", f"T={tmp}")
    assert "capabilities" not in json.loads((tmp / "b0" / "BUNDLE.json").read_text())
    sp = json.loads(spec(tmp, app_id, corp_id).read_text()); sp["capabilities"] = ["activation-pipe-maintenance-identity"]
    p = tmp / "spec-caps.json"; p.write_text(json.dumps(sp))
    code, o = run("assemble", "--spec", p, "--out", tmp / "b1", "--root", f"T={tmp}")
    assert code == 0, o
    assert json.loads((tmp / "b1" / "BUNDLE.json").read_text())["capabilities"] == ["activation-pipe-maintenance-identity"]


def test_update_carries_resigned_corpus(inputs):
    # same SHA256SUMS, new signature: the corpus is NOT unchanged and must be carried
    tmp, app_id, corp_id = inputs
    run("assemble", "--spec", spec(tmp, app_id, corp_id), "--out", tmp / "b1", "--root", f"T={tmp}")
    (tmp / "rel" / "SHA256SUMS.sig").write_bytes(b"sig2")
    sp = json.loads(spec(tmp, app_id, corp_id, kind="update", base=tmp / "b1" / "BUNDLE.json").read_text())
    sp["components"][1]["extra_files"]["SHA256SUMS.sig"] = sha(b"sig2")
    p = tmp / "spec-resigned.json"; p.write_text(json.dumps(sp))
    code, o = run("assemble", "--spec", p, "--out", tmp / "u", "--root", f"T={tmp}")
    assert code == 0, o
    meta = json.loads((tmp / "u" / "BUNDLE.json").read_text())
    assert {c["name"] for c in meta["components"] if not c.get("unchanged_from_base")} == {"corpus"}
    assert (tmp / "u" / "corpus" / "release" / "SHA256SUMS.sig").read_bytes() == b"sig2"


def test_refusal_removes_staging_with_read_only_inputs(inputs):
    # accepted inputs are stored read-only; their copies in staging must still be removed when assembly is refused
    import stat
    tmp, app_id, corp_id = inputs
    corp_id = tree(tmp / "rel", {"RELEASE.json": b"{}", "text/a.txt": b"a judgment", "text/k.txt": KEY})
    ro = [p for p in (tmp / "pkg").rglob("*") if p.is_file()]
    for p in ro:
        p.chmod(stat.S_IREAD)
    try:
        code, o = run("assemble", "--spec", spec(tmp, app_id, corp_id), "--out", tmp / "b", "--root", f"T={tmp}")
        assert code == 2 and "exclusion scan" in o["refused"], o
        assert not (tmp / "b").exists() and not (tmp / "b.staging").exists()
    finally:
        for p in ro:
            p.chmod(stat.S_IWRITE | stat.S_IREAD)


def test_files_from_a_commit_are_checkout_independent(tmp_path):
    # R1.1 5.7: with "commit", files components ship the committed bytes with that commit's attributes applied
    # (*.cmd eol=crlf, everything else as stored), whatever core.autocrlf the assembling checkout uses
    import importlib.util
    REPO = str(TOOL.parents[2])
    spec_ = importlib.util.spec_from_file_location("ob", os.path.join(REPO, "tools", "release", "offline_bundle.py"))
    ob = importlib.util.module_from_spec(spec_); spec_.loader.exec_module(ob)
    c = {"name": "root", "path": ".", "commit": "HEAD",
         "files": {"Setup.cmd": {"source": "tools/release/offline_bundle/Setup.cmd"},
                   "README-FIRST.txt": {"source": "tools/release/offline_bundle/README-FIRST.txt"}}}
    a = ob.copy_files_component(c, str(tmp_path / "a"), {})
    b = ob.copy_files_component(c, str(tmp_path / "b"), {})
    assert a["identity"] == b["identity"] and a["commit"] == subprocess.run(["git", "-C", REPO, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    cmd = (tmp_path / "a" / "Setup.cmd").read_bytes(); txt = (tmp_path / "a" / "README-FIRST.txt").read_bytes()
    assert b"\r\n" in cmd and b"\n" not in cmd.replace(b"\r\n", b"")            # cmd.exe gets CRLF
    stored = subprocess.run(["git", "-C", REPO, "cat-file", "blob", "HEAD:tools/release/offline_bundle/README-FIRST.txt"], capture_output=True).stdout
    assert txt == stored                                                         # everything else: the stored bytes


def _ob():
    import importlib.util
    s = importlib.util.spec_from_file_location("ob", str(TOOL))
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
    return m


def test_committed_files_ignore_user_attributes_and_filters(tmp_path, monkeypatch):
    # a machine-wide attributes file asking for CRLF on .txt must not change the shipped bytes (identity stays put)
    ob = _ob()
    c = {"name": "root", "path": ".", "commit": "HEAD", "files": {"README-FIRST.txt": {"source": "tools/release/offline_bundle/README-FIRST.txt"}}}
    before = ob.copy_files_component(c, str(tmp_path / "a"), {})
    attrs = tmp_path / "user-attributes"; attrs.write_text("*.txt text eol=crlf\n* filter=nope\n")
    monkeypatch.setenv("GIT_CONFIG_COUNT", "2")
    monkeypatch.setenv("GIT_CONFIG_KEY_0", "core.attributesFile"); monkeypatch.setenv("GIT_CONFIG_VALUE_0", str(attrs))
    monkeypatch.setenv("GIT_CONFIG_KEY_1", "core.autocrlf"); monkeypatch.setenv("GIT_CONFIG_VALUE_1", "true")
    after = ob.copy_files_component(c, str(tmp_path / "b"), {})
    assert before["identity"] == after["identity"]
    assert b"\r\n" not in (tmp_path / "b" / "README-FIRST.txt").read_bytes()


def test_committed_files_refuse_a_destination_already_written(tmp_path):
    ob = _ob()
    c = {"name": "root", "path": ".", "commit": "HEAD", "files": {"Setup.cmd": {"source": "tools/release/offline_bundle/Setup.cmd"}}}
    ob.copy_files_component(c, str(tmp_path), {})
    with pytest.raises(FileExistsError):
        ob.copy_files_component(dict(c, name="other"), str(tmp_path), {})


def test_web_pool_fits_the_web_role_connection_limit():
    # R1.1 5.5: the service connects as the restricted web role; its pool must stay below the role's CONNECTION LIMIT
    import re
    repo = TOOL.parents[2]
    setup = (repo / "tools/release/offline_bundle/setup/Mimamsa-Setup.ps1").read_text(encoding="utf-8")
    roles = (repo / "app/b1/src/Mimamsa.Core/Install/SiteDatabaseSetup.cs").read_text(encoding="utf-8")
    pool = int(re.search(r"^\$WebMaxPool = (\d+)", setup, re.M).group(1))
    limit = int(re.search(r"CONNECTION LIMIT (\d+)", roles).group(1))
    assert "Dsn $WebRole (Role-Pw $WebRole) $DbName $WebMaxPool" in setup
    assert 0 < pool < limit


FIT = {"format": "mimamsa-library-fit/1", "repairs": [{"id": "r", "code": "x.cs", "marker": "m", "documents": {"rules-t": {"2": [sha(b"right")]}}}]}


def text_record(page_two):
    return (json.dumps({"doc_id": "rules-t", "source_copy_sha256": "c", "pages": [{"page": 1, "text_sha256": "t"}, {"page": 2, "text_sha256": sha(page_two)}]}) + "\n").encode()


@pytest.mark.parametrize("rules,records,why", [(FIT, text_record(b"right"), None), (FIT, text_record(b"scan"), "PAGE_NOT_CORRECTED"), (FIT, b"", "DOCUMENT_NOT_HELD"),
                                               (FIT, None, "names no library"), (None, text_record(b"right"), None)],
                         ids=["together", "page-not-corrected", "document-missing", "no-library", "a-program-of-before-with-other-documents"])
def test_a_program_travels_only_with_the_corrected_pages_it_needs(inputs, rules, records, why):
    tmp, _, _ = inputs
    app_id = tree(tmp / "pkg", {"bin/web/app.dll": b"web-1", "model/m.onnx": b"model", **({"bin/web/library_fit.json": json.dumps(rules).encode()} if rules else {})})
    corp_id = tree(tmp / "rel", {"RELEASE.json": b"{}", "text/a.txt": b"a judgment", **({"data/derived_text.jsonl": records} if records is not None else {})})
    code, o = run("assemble", "--spec", spec(tmp, app_id, corp_id), "--out", tmp / "b", "--root", f"T={tmp}")
    assert (code == 0) if why is None else (code == 2 and why in o["refused"]), o
    assert (tmp / "b").exists() == (why is None)


def test_the_path_is_the_one_the_release_media_have():
    """The bundles carry the S8 release bundle, whose payload paths release.py names; an invented path hid that the check found nothing."""
    release = (TOOL.parents[2] / "app/kbuild/mimamsa_kbuild/release.py").read_text(encoding="utf-8")
    assert '("data/derived_text.jsonl", "derived_text_jsonl", "derived_text")' in release
    assert '"data/derived_text.jsonl"' in TOOL.read_text(encoding="utf-8")


def test_an_imported_library_is_read_too_and_two_are_refused(inputs):
    tmp, app_id, _ = inputs
    app_id = tree(tmp / "pkg", {"bin/web/app.dll": b"web-1", "model/m.onnx": b"model", "bin/web/library_fit.json": json.dumps(FIT).encode()})
    base = {"RELEASE.json": b"{}", "text/a.txt": b"a judgment", "records/derived_text.jsonl": text_record(b"scan")}
    code, o = run("assemble", "--spec", spec(tmp, app_id, tree(tmp / "rel", base)), "--out", tmp / "b", "--root", f"T={tmp}")
    assert code == 2 and "PAGE_NOT_CORRECTED" in o["refused"], o
    both = tree(tmp / "rel", {**base, "data/derived_text.jsonl": text_record(b"right")})
    code, o = run("assemble", "--spec", spec(tmp, app_id, both), "--out", tmp / "b", "--root", f"T={tmp}")
    assert code == 2 and "more than one library" in o["refused"], o


def test_corrected_pages_do_not_travel_with_a_program_that_lacks_the_repair(inputs):
    tmp, _, _ = inputs
    real = json.loads((TOOL.parents[2] / "app/b1/src/Mimamsa.Web/library_fit.json").read_text(encoding="utf-8"))["repairs"][0]["documents"]
    records = "".join(json.dumps({"doc_id": d, "source_copy_sha256": "c", "pages": [{"page": int(p), "text_sha256": t[0]} for p, t in pages.items()]}) + "\n" for d, pages in real.items())
    corp_id = tree(tmp / "rel", {"RELEASE.json": b"{}", "text/a.txt": b"a judgment", "data/derived_text.jsonl": records.encode()})
    code, o = run("assemble", "--spec", spec(tmp, sha((tmp / "pkg" / "SHA256SUMS").read_bytes()), corp_id), "--out", tmp / "b", "--root", f"T={tmp}")
    assert code == 2 and "PROGRAM_LACKS_REPAIR" in o["refused"], o


def test_an_update_of_the_program_alone_is_judged_by_the_library_the_site_holds(inputs):
    tmp, app_id, _ = inputs
    corp_id = tree(tmp / "rel", {"RELEASE.json": b"{}", "text/a.txt": b"a judgment", "data/derived_text.jsonl": text_record(b"scan")})
    code, o = run("assemble", "--spec", spec(tmp, app_id, corp_id), "--out", tmp / "b", "--root", f"T={tmp}")
    assert code == 0, o
    new = tree(tmp / "pkg", {"bin/web/app.dll": b"web-2", "model/m.onnx": b"model", "bin/web/library_fit.json": json.dumps(FIT).encode()})
    code, o = run("assemble", "--spec", spec(tmp, new, corp_id, "update", tmp / "b" / "BUNDLE.json"), "--out", tmp / "u", "--root", f"T={tmp}")
    assert code == 2 and "PAGE_NOT_CORRECTED" in o["refused"], o
