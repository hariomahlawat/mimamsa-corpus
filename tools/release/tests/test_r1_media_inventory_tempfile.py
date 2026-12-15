"""F3 (Codex 7f313ca8): temporary-output aliasing. Disposable fixtures only; the frozen package is never used.

A complete, valid miniature package is run through the normal generator entry point (main()). The attacker plants
hard links to an input payload at (a) the old predictable temporary names and (b) the first name the temporary-name
generator will propose. The corrected writer must create only fresh files (O_EXCL), publish atomically, clean up, and
leave every input byte unchanged."""
import hashlib, json, os, sys, tempfile

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import r1_media_inventory as inv  # noqa: E402

PAYLOAD = b"body { color: black; }\n"
NAMES = ("MEDIA_INVENTORY.json", "THIRD_PARTY_NOTICES.md", "SHA256SUMS")


def h(b):
    return hashlib.sha256(b).hexdigest()


def snapshot(root):
    out = {}
    for dp, dn, fn in os.walk(root):
        for f in fn:
            p = os.path.join(dp, f)
            out[os.path.relpath(p, root)] = h(open(p, "rb").read())
    return out


@pytest.fixture
def pkg(tmp_path):
    """Minimal package that the real pipeline accepts with no problems."""
    p = tmp_path / "pkg-fixture"
    files = {
        "bin/web/Mimamsa.Web.deps.json": json.dumps({"targets": {"t": {}}, "libraries": {}}).encode(),
        "bin/activation/Mimamsa.Activation.deps.json": json.dumps({"targets": {"t": {}}, "libraries": {}}).encode(),
        "bin/web/Mimamsa.Web.runtimeconfig.json": json.dumps(
            {"runtimeOptions": {"framework": {"name": "Microsoft.NETCore.App", "version": "10.0.0"}}}).encode(),
        "bin/activation/Mimamsa.Activation.runtimeconfig.json": json.dumps(
            {"runtimeOptions": {"framework": {"name": "Microsoft.NETCore.App", "version": "10.0.0"}}}).encode(),
        "bin/web/wwwroot/vendor/pdfjs/SHA256SUMS": b"",
        "model/cpu-int4-kld-block-128/MODEL_SHA256SUMS": b"",
        "bin/web/wwwroot/assets/app.css": PAYLOAD,
    }
    for rel, data in files.items():
        f = p / rel; f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(data)
    (p / "SHA256SUMS").write_text("".join(f"{h(d)} *{r}\n" for r, d in sorted(files.items())))
    return str(p)


def run_main(pkg, out, upstream):
    argv = sys.argv
    sys.argv = ["r1_media_inventory.py", "--package", pkg, "--nuget", os.path.join(os.path.dirname(out), "no-nuget"),
                "--out", out, "--upstream-licences", upstream]
    try:
        inv.main()
    except SystemExit as e:
        return e.code
    finally:
        sys.argv = argv
    return 0


@pytest.fixture
def upstream():
    return os.path.join(os.path.dirname(HERE), "upstream_licences")


def old_predictable_writer(out, name, data):  # the b9b4381b implementation, kept only to prove the fixture bites
    tmp = os.path.join(out, f".{name}.tmp-{os.getpid()}")
    with open(tmp, "wb") as fh:
        fh.write(data)
    os.replace(tmp, os.path.join(out, name))


def plant_links(pkg, out, names):
    target = os.path.join(pkg, "bin/web/wwwroot/assets/app.css")
    for n in names:
        os.link(target, os.path.join(out, n))
    return target


def test_fixture_reproduces_codex_case_against_old_writer(pkg, tmp_path):
    """Control: with the old writer, a hard link at the predictable temp name changes the input payload."""
    out = tmp_path / "out"; out.mkdir()
    target = plant_links(pkg, str(out), [f".{NAMES[0]}.tmp-{os.getpid()}"])
    old_predictable_writer(str(out), NAMES[0], b"ATTACKER-VISIBLE OUTPUT")
    assert open(target, "rb").read() != PAYLOAD  # the vulnerability Codex reported, reproduced on the fixture


def test_full_run_with_planted_temp_hardlinks_leaves_input_unchanged(pkg, tmp_path, upstream, monkeypatch):
    out = tmp_path / "out"; out.mkdir()
    before = snapshot(pkg)
    planted_first = ".MEDIA_INVENTORY.json.PLANTED.tmp"
    old_names = [f".{n}.tmp-{os.getpid()}" for n in NAMES]
    target = plant_links(pkg, str(out), old_names + [planted_first])

    # make the temporary-name generator propose the planted name first, then real random names
    real_seq = tempfile._RandomNameSequence

    class Seq(real_seq):
        def __init__(self):
            super().__init__(); self.first = True

        def __next__(self):
            if self.first:
                self.first = False
                return "PLANTED"
            return super().__next__()
    monkeypatch.setattr(tempfile, "_name_sequence", Seq())

    rc = run_main(pkg, str(out), upstream)
    assert rc == 0
    assert snapshot(pkg) == before
    assert open(target, "rb").read() == PAYLOAD
    for n in old_names + [planted_first]:  # planted aliases untouched, still the original bytes
        assert open(os.path.join(str(out), n), "rb").read() == PAYLOAD
    for n in NAMES:
        st = os.stat(os.path.join(str(out), n))
        assert st.st_nlink == 1
    sums = open(os.path.join(str(out), "SHA256SUMS"), encoding="ascii").read()
    for line in sums.splitlines():
        d, f = line.split(" *")
        assert h(open(os.path.join(str(out), f), "rb").read()) == d
    leftovers = [f for f in os.listdir(out) if f.endswith(".tmp") and f != planted_first]
    assert leftovers == []


def test_original_inside_package_case_refused_on_valid_fixture(pkg, upstream):
    before = snapshot(pkg)
    rc = run_main(pkg, os.path.join(pkg, "companion"), upstream)
    assert rc == 2
    assert snapshot(pkg) == before
    assert not os.path.exists(os.path.join(pkg, "companion"))


def test_failed_publication_cleans_up_and_keeps_destination(tmp_path, monkeypatch):
    out = tmp_path / "out"; out.mkdir()
    (out / "SHA256SUMS").write_bytes(b"previous\n")

    def boom(src, dst):
        raise OSError("simulated rename failure")
    monkeypatch.setattr(inv.os, "replace", boom)
    with pytest.raises(OSError):
        inv.write_atomic(str(out), "SHA256SUMS", b"new\n")
    assert (out / "SHA256SUMS").read_bytes() == b"previous\n"
    assert [f for f in os.listdir(out) if f.endswith(".tmp")] == []


def test_publication_replaces_hardlinked_destination_entry_not_its_target(tmp_path):
    """Defence in depth below the guard: os.replace swaps the directory entry, never writes into the old inode."""
    out = tmp_path / "out"; out.mkdir()
    other = tmp_path / "other.bin"; other.write_bytes(b"keep")
    os.link(str(other), str(out / "SHA256SUMS"))
    inv.write_atomic(str(out), "SHA256SUMS", b"new\n")
    assert other.read_bytes() == b"keep"
    assert (out / "SHA256SUMS").read_bytes() == b"new\n"


def test_in_place_input_change_is_detected(pkg, tmp_path, upstream, monkeypatch):
    """If anything rewrote an input in place (same inode), the post-run byte check must fail the run."""
    out = tmp_path / "out"; out.mkdir()
    real = inv.write_atomic
    victim = os.path.join(pkg, "bin/web/wwwroot/assets/app.css")

    def tampering(o, name, data):
        real(o, name, data)
        if name == "SHA256SUMS":
            with open(victim, "r+b") as fh:
                fh.write(b"X")
    monkeypatch.setattr(inv, "write_atomic", tampering)
    assert run_main(pkg, str(out), upstream) == 1
