"""Adverse controls for the r1_media_inventory output-location guard (Codex 5bbbb973 finding 3).

All fixtures are disposable (pytest tmp_path); the frozen package is never used. Each refused case must leave the
fixture package byte-identical and with no new entries."""
import hashlib, json, os, subprocess, sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(os.path.dirname(HERE), "r1_media_inventory.py")
sys.path.insert(0, os.path.dirname(HERE))
import r1_media_inventory as inv  # noqa: E402


def snapshot(root):
    out = {}
    for dp, dn, fn in os.walk(root):
        for d in dn:
            out[os.path.relpath(os.path.join(dp, d), root) + "/"] = None
        for f in fn:
            p = os.path.join(dp, f)
            out[os.path.relpath(p, root)] = hashlib.sha256(open(p, "rb").read()).hexdigest()
    return out


@pytest.fixture
def pkg(tmp_path):
    p = tmp_path / "pkg-fixture"
    (p / "inner").mkdir(parents=True)
    (p / "payload.bin").write_bytes(b"payload")
    (p / "inner" / "x.txt").write_text("x")
    (p / "SHA256SUMS").write_text(
        f"{hashlib.sha256(b'payload').hexdigest()} *payload.bin\n{hashlib.sha256(b'x').hexdigest()} *inner/x.txt\n")
    return str(p)


def refused(pkg, out):
    with pytest.raises(inv.GuardError):
        inv.guard_output(pkg, out, inv.package_file_ids(pkg))


def junction(link, target):
    import _winapi
    _winapi.CreateJunction(target, link)


def symlink_or_skip(target, link, is_dir):
    try:
        os.symlink(target, link, target_is_directory=is_dir)
    except OSError as e:
        pytest.skip(f"symbolic link creation not permitted on this host ({e.winerror if hasattr(e, 'winerror') else e})")


def test_out_equal_to_package(pkg):
    refused(pkg, pkg)


def test_out_inside_package_new_dir(pkg):
    refused(pkg, os.path.join(pkg, "companion"))


def test_out_inside_package_existing_dir(pkg):
    refused(pkg, os.path.join(pkg, "inner"))


def test_out_case_and_separator_variants(pkg):
    refused(pkg, pkg.upper())
    refused(pkg, pkg + os.sep)
    refused(pkg, os.path.join(pkg, "inner", "..", "companion"))


def test_out_short_8dot3_name(pkg):
    import ctypes
    buf = ctypes.create_unicode_buffer(1024)
    n = ctypes.windll.kernel32.GetShortPathNameW(pkg, buf, 1024)
    if not n or buf.value.lower() == pkg.lower():
        pytest.skip("8.3 short names not available on this volume")
    refused(pkg, buf.value)
    refused(pkg, os.path.join(buf.value, "companion"))


def test_out_junction_to_package(pkg, tmp_path):
    j = str(tmp_path / "j-pkg"); junction(j, pkg)
    refused(pkg, j)
    refused(pkg, os.path.join(j, "companion"))


def test_out_junction_to_package_subdir(pkg, tmp_path):
    j = str(tmp_path / "j-inner"); junction(j, os.path.join(pkg, "inner"))
    refused(pkg, j)


def test_out_below_junction_chain(pkg, tmp_path):
    j1 = str(tmp_path / "j1"); junction(j1, str(tmp_path))  # j1 -> parent of pkg
    refused(pkg, os.path.join(j1, os.path.basename(pkg), "companion"))


def test_out_directory_symlink_to_package(pkg, tmp_path):
    link = str(tmp_path / "s-pkg"); symlink_or_skip(pkg, link, True)
    refused(pkg, link)


def test_existing_output_file_symlink_into_package(pkg, tmp_path):
    out = tmp_path / "out"; out.mkdir()
    symlink_or_skip(os.path.join(pkg, "payload.bin"), str(out / "MEDIA_INVENTORY.json"), False)
    refused(pkg, str(out))


def test_existing_output_file_hardlink_to_package_file(pkg, tmp_path):
    out = tmp_path / "out"; out.mkdir()
    os.link(os.path.join(pkg, "payload.bin"), str(out / "THIRD_PARTY_NOTICES.md"))
    refused(pkg, str(out))


def test_existing_output_file_with_other_hardlink(pkg, tmp_path):
    out = tmp_path / "out"; out.mkdir()
    other = tmp_path / "elsewhere.txt"; other.write_text("e")
    os.link(str(other), str(out / "SHA256SUMS"))
    refused(pkg, str(out))


def test_existing_output_file_junction_named_like_output(pkg, tmp_path):
    out = tmp_path / "out"; out.mkdir()
    junction(str(out / "MEDIA_INVENTORY.json"), pkg)
    refused(pkg, str(out))


def test_sibling_and_parent_allowed(pkg, tmp_path):
    ids = inv.package_file_ids(pkg)
    inv.guard_output(pkg, str(tmp_path / "companions"), ids)
    inv.guard_output(pkg, str(tmp_path), ids)  # parent directory: outputs land beside, not in, the package
    out = tmp_path / "existing"; out.mkdir(); (out / "MEDIA_INVENTORY.json").write_text("{}")
    inv.guard_output(pkg, str(out), ids)  # plain pre-existing output file is replaced atomically


@pytest.mark.parametrize("case", ["inside", "junction", "hardlink"])
def test_cli_refuses_and_leaves_package_unchanged(pkg, tmp_path, case):
    before = snapshot(pkg)
    if case == "inside":
        out = os.path.join(pkg, "companion")
    elif case == "junction":
        out = str(tmp_path / "jcli"); junction(out, pkg)
    else:
        out = str(tmp_path / "hl"); os.mkdir(out); os.link(os.path.join(pkg, "payload.bin"), os.path.join(out, "SHA256SUMS"))
    r = subprocess.run([sys.executable, "-I", TOOL, "--package", pkg, "--nuget", str(tmp_path / "no-nuget"), "--out", out],
                       capture_output=True, text=True)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "refused" in json.loads(r.stdout.strip().splitlines()[-1])
    assert snapshot(pkg) == before
    assert open(os.path.join(pkg, "payload.bin"), "rb").read() == b"payload"
