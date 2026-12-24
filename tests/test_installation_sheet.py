"""The owner's installation sheet: Setup compares the bundle, the first exclusion media and the kind of site with it; the importer
compares every key of the trust lists it reads. All keys, lists and sheets here are made up."""
import base64
import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parents[1]
SETUP = REPO / "tools" / "release" / "offline_bundle" / "setup"
HARNESS = REPO / "tests" / "fixtures" / "setup_sheet_harness.ps1"
PS = shutil.which("powershell") or shutil.which("pwsh")
windows = pytest.mark.skipif(sys.platform != "win32" or PS is None, reason="Windows Setup harness; needs Windows PowerShell")

spec = importlib.util.spec_from_file_location("import_corpus", SETUP / "import_corpus.py")
importer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(importer)


def sha(b):
    return hashlib.sha256(b).hexdigest()


REG, REL, LST, OTHER = (sha(x) for x in (b"register key", b"release key", b"list key", b"another key"))


@pytest.fixture
def site(tmp_path):
    (tmp_path / "bundle").mkdir()
    (tmp_path / "bundle" / "SHA256SUMS").write_bytes(b"sums\n")
    (tmp_path / "media").mkdir()
    for n in ("TRUST_LIST.json", "u.json", "u.sig"):
        (tmp_path / "media" / n).write_bytes(n.encode())
    return tmp_path


def values(root, /, **change):
    v = {"site": "development", "bundle": sha(b"sums\n"), **{f"exclusion.{n}": sha(n.encode()) for n in ("TRUST_LIST.json", "u.json", "u.sig")},
         "exclusion.sequence": 1, "exclusion.key.register": REG, "exclusion.key.trust_list": LST, "corpus.key.release": REL}
    v.update({k.replace("__", "."): x for k, x in change.items()})
    return v


def write(site, v, name="sheet.txt", head="MIMAMSA INSTALLATION SHEET 1"):
    p = site / name
    p.write_text("\n".join(["# from paper", head, *(f"{k} = {x}" for k, x in v.items() if x is not None)]) + "\n", encoding="utf-8")
    return p


def setup(site, sheet=None, **kw):
    a = [PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(HARNESS), "-Script", str(SETUP / "Mimamsa-Setup.ps1"), "-Root", str(site)]
    if sheet:
        a += ["-SheetFile", str(sheet)]
    for k, x in kw.items():
        a += [f"-{k}"] if x is True else [f"-{k}", str(x)]
    p = subprocess.run(a, capture_output=True, text=True, timeout=120)
    assert p.stdout.strip(), p.stderr
    return p.stdout.strip().splitlines()[-1]


@windows
def test_a_development_bundle_without_a_sheet_goes_on_and_a_production_bundle_does_not(site):
    assert setup(site) == "OK no sheet"
    assert setup(site, Class="PRODUCTION").startswith("REFUSED SHEET_REQUIRED")


@windows
def test_a_matching_sheet_is_kept_and_binds_the_site(site):
    grouped = values(site, bundle=" ".join(sha(b"sums\n").upper()[i:i + 8] for i in range(0, 64, 8)))      # as typed from paper
    assert setup(site, write(site, grouped), Media=site / "media", Save=True) == "OK development"
    kept = json.loads((site / "record.json").read_text(encoding="utf-8"))
    assert kept["bundle"] == sha(b"sums\n") and kept["exclusion.key.register"] == [REG]
    assert setup(site, write(site, values(site, exclusion__key__register=OTHER))) == "OK development"      # no data yet: nothing is bound
    (site / "install.json").write_text("{}")
    assert setup(site) == "OK development"      # a later step uses the kept sheet
    assert setup(site, write(site, values(site, exclusion__key__register=OTHER))).startswith("REFUSED SHEET_KEYS_CHANGED")
    assert setup(site, write(site, values(site, site="production"))).startswith("REFUSED SHEET_SITE_CHANGED")
    (site / "bundle" / "SHA256SUMS").write_bytes(b"other sums\n")      # another bundle needs its own sheet
    assert setup(site).startswith("REFUSED SHEET_BUNDLE")
    assert setup(site, write(site, values(site, bundle=sha(b"other sums\n")))) == "OK development"
    # another bundle may bring another release key, named on its sheet; the keys for exclusions change on the site only
    assert setup(site, write(site, values(site, bundle=sha(b"other sums\n"), corpus__key__release=OTHER))) == "OK development"
    assert setup(site, write(site, values(site, bundle=sha(b"other sums\n"), exclusion__key__trust_list=OTHER))).startswith("REFUSED SHEET_KEYS_CHANGED")


@windows
@pytest.mark.parametrize("name", ["TRUST_LIST.json", "u.json", "u.sig"])
def test_other_exclusion_media_are_refused(site, name):
    (site / "media" / name).write_bytes(b"changed")
    assert setup(site, write(site, values(site)), Media=site / "media").startswith(f"REFUSED SHEET_EXCLUSION: {name}")
    (site / "media" / name).unlink()
    assert setup(site, write(site, values(site)), Media=site / "media").startswith(f"REFUSED SHEET_EXCLUSION: {name} is missing")


@windows
@pytest.mark.parametrize("change, code", [
    ({"bundle": OTHER}, "SHEET_BUNDLE"), ({"bundle": OTHER[:40]}, "SHEET_VALUE"), ({"corpus__key__release": REL[:-1] + "g"}, "SHEET_VALUE"),
    ({"bundle": f"{sha(b'x')}, {sha(b'y')}"}, "SHEET_VALUE"), ({"exclusion__key__trust_list": None}, "SHEET_INCOMPLETE"), ({"site": "pilot"}, "SHEET_FORMAT"),
    ({"exclusion.sequence": "latest"}, "SHEET_VALUE"),
    ({"corpus__key__model": OTHER}, "SHEET_FORMAT"), ({"site": "production"}, "SHEET_SITE")])
def test_a_faulty_or_differing_sheet_stops_setup(site, change, code):
    assert setup(site, write(site, values(site, **change))).startswith(f"REFUSED {code}")
    assert not (site / "record.json").exists()


@windows
def test_a_sheet_never_turns_one_kind_of_site_into_the_other(site):
    assert setup(site, write(site, values(site)), Class="PRODUCTION").startswith("REFUSED SHEET_SITE")
    assert setup(site, write(site, values(site, site="production")), Class="PRODUCTION").startswith("REFUSED PRODUCTION_NOT_AVAILABLE")


@windows
def test_a_sheet_on_the_media_it_checks_is_refused(site):
    for folder in ("bundle", "media"):
        assert setup(site, write(site, values(site), f"{folder}/sheet.txt"), Media=site / "media").startswith("REFUSED SHEET_ON_MEDIA")
    (site / "saved").mkdir()
    assert setup(site, write(site, values(site), "saved/sheet.txt"), Backup=site / "saved").startswith("REFUSED SHEET_ON_MEDIA")


@windows
def test_the_development_switch_is_refused_with_a_production_bundle_and_needed_with_a_development_one(site):
    assert setup(site, Mutating=True, Class="PRODUCTION") == "OK"
    assert "-AcceptDevelopmentBuild is refused" in setup(site, Mutating=True, Class="PRODUCTION", Accept=True)
    assert "DEVELOPMENT-signed" in setup(site, Mutating=True)
    assert setup(site, Mutating=True, Accept=True) == "OK"


def test_the_importer_goes_by_what_the_site_is(tmp_path):
    """The command line cannot make a production site take development media, nor the other way round. Without a sheet: nothing."""
    pytest.importorskip("jsonschema")
    pytest.importorskip("cryptography")
    s = tmp_path / "site"
    s.mkdir()

    def run(mode):
        p = subprocess.run([sys.executable, str(SETUP / "import_corpus.py"), "--src", str(REPO), "--libs", str(tmp_path), "--site", str(s), "--release", str(tmp_path),
                            "--trust", str(tmp_path / "none.json"), "--register", str(tmp_path / "r.json"), "--work", str(tmp_path / "w"), "--mode", mode],
                           capture_output=True, text=True, timeout=120)
        return json.loads(p.stdout.splitlines()[-1])["message"] if p.returncode == 2 else p.stderr
    assert "not a production site" in run("production")      # a folder that no installer made is a development site
    (s / "control").mkdir()      # an installed site whose file is gone is no longer a development site
    assert all("does not say" in run(m) for m in ("development", "production"))
    (s / "SITE_KIND").write_text("production\n")
    assert "not a development site" in run("development")
    assert "only with the owner's sheet" in run("production")
    for damaged in (b"", b"prod", b"\xff"):
        (s / "SITE_KIND").write_bytes(damaged)
        assert all("does not say" in run(m) for m in ("development", "production"))
    (s / "SITE_KIND").write_text("development\n")
    assert "none.json" in run("development")      # goes on, to the missing trust list


def key(raw, *purposes, revoked=False):
    return SimpleNamespace(raw=raw, purposes=frozenset(purposes), revoked=revoked, holder="OWNER", key_id="x")


@pytest.mark.parametrize("keys, fits", [
    ([key(b"register key", "register")], True),
    ([key(b"another key", "register")], False),
    ([key(b"register key", "register", "release")], False),      # a register key never vouches for a release
    ([key(b"register key", "register"), key(b"another key", "trust_list")], False),
    ([key(b"register key", "register"), key(b"another key", "register", revoked=True)], True)])
def test_every_usable_key_is_on_the_sheet_for_every_purpose(keys, fits):
    sheet = {"exclusion.key.register": [REG], "exclusion.key.trust_list": [LST], "corpus.key.register": [OTHER], "corpus.key.release": [REL], "exclusion.TRUST_LIST.json": sha(b"list")}
    assert (importer.check_list(sheet, "exclusion", b"list", SimpleNamespace(keys=keys), "the list") is None) is fits


class Trust(SimpleNamespace):
    def usable(self, purpose, mode):
        return (k for k in self.keys if purpose in k.purposes and not k.revoked)


def test_the_exclusion_list_needs_its_own_keys():
    sheet = {"exclusion.key.register": [REG], "exclusion.key.trust_list": [LST]}
    one, two = key(b"register key", "register"), key(b"list key", "trust_list")
    need = ("register", "trust_list")
    assert importer.check_list(sheet, "exclusion", b"", Trust(keys=[one, two]), "x", None, need) is None
    assert "no usable key for 'trust_list'" in importer.check_list(sheet, "exclusion", b"", Trust(keys=[one]), "x", None, need)
    two.revoked = True
    assert "no usable key for 'trust_list'" in importer.check_list(sheet, "exclusion", b"", Trust(keys=[one, two]), "x", None, need)


def test_the_right_keys_in_another_list_are_not_enough():
    sheet = {"exclusion.key.register": [REG], "exclusion.TRUST_LIST.json": sha(b"list")}
    t = SimpleNamespace(keys=[key(b"register key", "register")])
    assert importer.check_list(sheet, "exclusion", b"list", t, "x", "exclusion.TRUST_LIST.json") is None
    assert "is not the file" in importer.check_list(sheet, "exclusion", b"list with a raised sequence", t, "x", "exclusion.TRUST_LIST.json")


def lists(site, **purposes):
    def entry(raw, ps, revoked=False):
        return {"public_key_hex": raw.hex(), "purposes": ps, "revoked": revoked, "valid_until": purposes.get("until") if raw == b"list key" else None}
    release = purposes.get("release", ["release"])
    (site / "media" / "u.json").write_text('{"sequence": 7}')
    (site / "media" / "TRUST_LIST.json").write_text(json.dumps({"keys": [entry(b"register key", ["register"]), entry(b"list key", purposes.get("last", ["trust_list"])),
                                                                         entry(b"another key", ["register"], True)] + purposes.get("more", [])}))
    t = site / "bundle" / "corpus" / "trust"
    t.mkdir(parents=True)
    (t / "trust_list.json").write_text(json.dumps({"keys": [entry(b"release key", release)]}))
    seal(site / "bundle")


def seal(bundle):
    files = sorted(f.relative_to(bundle).as_posix() for f in bundle.rglob("*") if f.is_file() and f.name != "SHA256SUMS")
    (bundle / "SHA256SUMS").write_text("".join(f"{sha((bundle / f).read_bytes())} *{f}\n" for f in files), newline="\n")


def make(site, out, kind="development", *more):
    return subprocess.run([sys.executable, "-I", str(REPO / "tools" / "release" / "make_installation_sheet.py"), "--bundle", str(site / "bundle"),
                           "--exclusion-media", str(site / "media"), "--site", kind, "--out", str(out), *map(str, more)], capture_output=True, text=True)


@windows
def test_the_sheet_the_tool_makes_is_the_one_setup_accepts(site):
    lists(site)
    assert make(site, site / "s.txt").returncode == 0
    text = (site / "s.txt").read_text(encoding="utf-8")
    assert "exclusion.sequence = 7\n" in text and f"exclusion.key.register = {REG}\n" in text and OTHER not in text
    assert setup(site, site / "s.txt", Media=site / "media") == "OK development"


@windows
def test_an_update_that_leaves_the_library_list_out_gets_its_sheet_from_the_bundle_before(site):
    lists(site)
    assert make(site, site / "s1.txt").returncode == 0
    assert setup(site, site / "s1.txt", Media=site / "media", Save=True) == "OK development"
    (site / "install.json").write_text("{}")
    shutil.move(site / "bundle", site / "base")
    (site / "bundle").mkdir()
    made_from = {"bundle_id": sha((site / "base" / "SHA256SUMS").read_bytes())}
    (site / "bundle" / "BUNDLE.json").write_text(json.dumps({"components": [{"name": "corpus-trust", "unchanged_from_base": True}], "applies_to": made_from}))
    seal(site / "bundle")
    assert "BASE_BUNDLE_NEEDED" in make(site, site / "s2.txt").stderr
    shutil.copytree(site / "base", site / "other")
    (site / "other" / "x.txt").write_text("x")
    seal(site / "other")
    assert "BASE_BUNDLE_OTHER" in make(site, site / "s2.txt", "development", "--base-bundle", site / "other").stderr
    assert make(site, site / "s2.txt", "development", "--base-bundle", site / "base").returncode == 0
    assert setup(site, site / "s2.txt") == "OK development"
    (site / "base" / "corpus" / "trust" / "trust_list.json").write_text("{}")
    assert "BUNDLE_DAMAGED" in make(site, site / "s3.txt", "development", "--base-bundle", site / "base").stderr


@windows
def test_new_keys_in_the_librarys_own_list_come_with_another_bundle(site):
    """They are not the keys for exclusions, whatever purpose they claim."""
    assert setup(site, write(site, values(site)), Save=True) == "OK development"
    (site / "install.json").write_text("{}")
    more = {"corpus__key__register": OTHER, "corpus__key__trust_list": OTHER}
    assert setup(site, write(site, values(site, **more))).startswith("REFUSED SHEET_KEYS_CHANGED")      # the same bundle has the same list
    (site / "bundle" / "SHA256SUMS").write_bytes(b"other sums\n")
    assert setup(site, write(site, values(site, bundle=sha(b"other sums\n"), **more))) == "OK development"
    assert setup(site, write(site, values(site, bundle=sha(b"other sums\n"), exclusion__key__release=OTHER))).startswith("REFUSED SHEET_KEYS_CHANGED")


def test_the_tool_does_not_count_an_expired_key(site):
    lists(site, until="2020-01-01")
    assert "KEY_MISSING" in make(site, site / "s.txt").stderr


def test_an_expired_key_beside_a_usable_one_is_on_the_sheet(site):
    """The importer asks for every key that is not revoked, so the tool lists them all."""
    lists(site, more=[{"public_key_hex": b"old key".hex(), "purposes": ["register"], "revoked": False, "valid_until": "2020-01-01"}])
    assert make(site, site / "s.txt").returncode == 0
    listed = next(x for x in (site / "s.txt").read_text(encoding="utf-8").splitlines() if x.startswith("exclusion.key.register"))
    assert sha(b"old key") in listed and REG in listed


def test_the_tool_refuses_media_without_a_trust_list_key_and_a_sheet_on_the_media(site):
    lists(site, last=["register"], release=["release", "trust_list"])      # a list key in the library's list does not help the exclusion list
    assert "KEY_MISSING" in make(site, site / "s.txt").stderr
    assert "SHEET_ON_MEDIA" in make(site, site / "media" / "s.txt").stderr
    assert not (site / "s.txt").exists()


@windows
@pytest.mark.parametrize("change, says", [(None, "Checked: 2 files"), ("changed", "STOP"), ("junction", "STOP"), ("extra", "STOP"), ("missing", "STOP")])
def test_the_commands_printed_for_the_installer_find_every_difference(site, change, says):
    """The commands are taken from the page itself, as the installer types them."""
    b = site / "bundle"
    (b / "setup").mkdir()
    (b / "setup" / "a b.ps1").write_bytes(b"1")
    (b / "x.txt").write_bytes(b"2")
    (b / "SHA256SUMS").write_bytes(f"{sha(b'1')} *setup/a b.ps1\n{sha(b'2')} *x.txt\n".encode())
    if change == "changed":
        (b / "setup" / "a b.ps1").write_bytes(b"3")
    elif change == "extra":
        (b / "setup" / "version.dll").write_bytes(b"4")
    elif change == "missing":
        (b / "x.txt").unlink()
    elif change == "junction":
        (site / "elsewhere").mkdir()
        subprocess.run(["cmd", "/c", "mklink", "/J", str(b / "more"), str(site / "elsewhere")], check=True, capture_output=True)
    page = (REPO / "docs" / "release" / "INSTALLATION_SHEET.md").read_text(encoding="utf-8")
    code = "\n".join(part.split("```")[0] for part in page.split("```powershell\n")[1:]).replace(r"'D:\bundle'", f"'{b}'")
    p = subprocess.run([PS, "-NoProfile", "-Command", code], capture_output=True, text=True, timeout=120)
    out = p.stdout.split()
    assert out[0].lower() == sha((b / "SHA256SUMS").read_bytes()) and says in p.stdout, p.stdout + p.stderr


@pytest.mark.parametrize("wrong", ["corpus.key.release", "exclusion.TRUST_LIST.json", "exclusion.key.register", "exclusion.u.sig", "expired"])
def test_the_importer_stops_before_it_touches_the_site(tmp_path, wrong):
    """The real importer with real trust lists: refused on each difference, and nothing is written to the site."""
    pytest.importorskip("jsonschema")
    pytest.importorskip("cryptography")
    def trust_list(raw, *purposes, until=None):
        return json.dumps({"contract_version": "1.0.0", "record_kind": "trust_list", "sequence": 1, "issued_at": "2026-12-24T00:00:00Z",
                           "keys": [{"key_id": "dev-" + sha(raw), "public_key_hex": raw.hex(), "holder": "DEVELOPMENT", "purposes": list(purposes),
                                     "valid_until": until, "revoked": False}]}).encode()
    a, b = bytes(range(32)), bytes(range(32, 64))
    files = {"TRUST_LIST.json": trust_list(a, "register", "trust_list", until="2020-01-01" if wrong == "expired" else None), "u.json": b"{}", "u.sig": b"s"}
    media = tmp_path / "media"
    media.mkdir()
    for n, d in files.items():
        (media / n).write_bytes(d)
    (tmp_path / "trust.json").write_bytes(trust_list(b, "release"))
    sheet = {**{"exclusion." + n: sha(d) for n, d in files.items()}, "exclusion.key.register": [sha(a)], "corpus.key.release": [sha(b)], "exclusion.key.trust_list": [sha(a)]}
    if wrong != "expired":
        sheet[wrong] = [OTHER] if ".key." in wrong else OTHER
    (tmp_path / "site").mkdir()
    p = subprocess.run([sys.executable, str(SETUP / "import_corpus.py"), "--src", str(REPO), "--libs", str(tmp_path), "--site", str(tmp_path / "site"),
                        "--release", str(tmp_path), "--trust", str(tmp_path / "trust.json"), "--register", str(tmp_path / "r.json"),
                        "--work", str(tmp_path / "work"), "--mode", "development", "--exclusion-media", str(media), "--sheet", base64.b64encode(json.dumps(sheet).encode()).decode()],
                       capture_output=True, text=True, timeout=120)
    assert p.returncode == 2 and json.loads(p.stdout.splitlines()[-1])["code"] == "SHEET_MISMATCH", p.stdout + p.stderr
    assert ("no usable key for 'register'" in p.stdout) is (wrong == "expired")
    assert not list((tmp_path / "site").iterdir())


def signed(tmp_path):
    """A site with real, throwaway keys: its trust list and one signed exclusion update in force."""
    pytest.importorskip("jsonschema")
    ed = pytest.importorskip("cryptography.hazmat.primitives.asymmetric.ed25519")
    sys.path[:0] = [str(REPO / "app" / "importer"), str(REPO / "app" / "contract")]
    from cryptography.hazmat.primitives import serialization as ser
    k = {n: ed.Ed25519PrivateKey.from_private_bytes(sha(n.encode()).encode()[:32]) for n in ("reg1", "reg2", "list1", "list2", "reg3", "rel1")}
    raw = {n: x.public_key().public_bytes(ser.Encoding.Raw, ser.PublicFormat.Raw) for n, x in k.items()}

    def trust(seq, *names, revoked=()):
        return json.dumps({"contract_version": "1.0.0", "record_kind": "trust_list", "sequence": seq, "issued_at": "2026-12-24T00:00:00Z",
                           "keys": [{"key_id": "dev-" + sha(raw[n]), "public_key_hex": raw[n].hex(), "holder": "DEVELOPMENT", "valid_until": None, "revoked": n in revoked,
                                     "purposes": ["register" if n.startswith("reg") else "release" if n.startswith("rel") else "trust_list"]} for n in names]}).encode()

    def offer(body, by, name="update"):
        d = tmp_path / name
        d.mkdir(exist_ok=True)
        (d / "TRUST_LIST.json").write_bytes(body)
        (d / "TRUST_LIST.sig").write_bytes(k[by].sign(body))
        return d
    return k, raw, trust, offer


@pytest.fixture
def held(tmp_path, monkeypatch):
    """The step's own rules on a real trust list. The exclusion store is stood in for: healthy while the first register key is trusted."""
    k, raw, trust, offer = signed(tmp_path)
    s = tmp_path / "site"
    (s / "trust").mkdir(parents=True)
    (s / "trust" / "TRUST_LIST.json").write_bytes(trust(1, "reg1", "list1"))
    spec2 = importlib.util.spec_from_file_location("accept_trust_list", SETUP / "accept_trust_list.py")
    m = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(m)
    import mimamsa_contract.exclusions as ex

    class Store:
        def __init__(self, d): pass

        def effective_state(self, t, mode):
            if not any(x.raw == raw["reg1"] for x in t.usable("register", mode)):
                raise ValueError("BAD_SIGNATURE")
    monkeypatch.setattr(ex, "ExclusionStore", Store)

    def run(folder, capsys):
        monkeypatch.setattr(sys, "argv", ["x", "--src", str(REPO), "--libs", str(tmp_path), "--site", str(s), "--update", str(folder), "--mode", "development"])
        code = m.main()
        return code, json.loads(capsys.readouterr().out)
    return SimpleNamespace(raw=raw, trust=trust, offer=offer, run=run, module=m, site=s, place=s / "trust" / "TRUST_LIST.json")


def test_a_lost_key_is_replaced_by_the_owners_next_list(held, capsys):
    new = held.trust(2, "reg1", "reg2", "rel1", "list1", "list2")      # a release key on this list is checked by the import as well
    code, out = held.run(held.offer(new, "list1"), capsys)
    assert code == 0 and held.place.read_bytes() == new and out["sha256"] == sha(new)
    assert out["keys"] == {"register": sorted(sha(held.raw[n]) for n in ("reg1", "reg2")), "release": [sha(held.raw["rel1"])], "trust_list": sorted(sha(held.raw[n]) for n in ("list1", "list2"))}
    code, out = held.run(held.offer(new, "list1"), capsys)      # the step was interrupted and is repeated
    assert code == 0 and out["already"]


@pytest.mark.parametrize("kind, says", [("production", "not a development site"), ("produktion", "does not say what this site is")])
def test_the_step_goes_by_what_the_site_was_installed_as(held, capsys, kind, says):
    (held.site / "SITE_KIND").write_text(kind + "\n")
    before = held.place.read_bytes()
    code, out = held.run(held.offer(held.trust(2, "reg1", "list1"), "list1"), capsys)      # asked with --mode development
    assert code == 2 and says in out["message"] and held.place.read_bytes() == before


def test_two_updates_at_once_do_not_undo_each_other(held, capsys, monkeypatch):
    from mimamsa_importer import siteops
    monkeypatch.setattr(siteops, "TIMEOUT_SECONDS", 0.1)
    before = held.place.read_bytes()
    with siteops.site_lock(held.site):
        code, out = held.run(held.offer(held.trust(2, "reg1", "list1"), "list1"), capsys)
    assert code == 2 and "Contended" in out["message"] and held.place.read_bytes() == before


def test_no_exclusion_update_is_accepted_while_the_list_is_replaced(held, capsys, monkeypatch):
    m = held.module
    monkeypatch.setattr(m, "GUARD_SECONDS", 0.1)
    guard = held.site / "journal" / "LOCK.guard"
    before = held.place.read_bytes()
    folder = held.offer(held.trust(2, "reg1", "list1"), "list1")
    if sys.platform == "win32":      # as .NET holds it: FileShare.None
        import ctypes
        from ctypes import wintypes
        guard.parent.mkdir()
        make = ctypes.WinDLL("kernel32", use_last_error=True).CreateFileW
        make.restype = wintypes.HANDLE
        make.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        INVALID = ctypes.c_void_p(-1).value
        h = make(str(guard), 0xC0000000, 0, None, 4, 0, None)
        assert h != INVALID
        try:
            code, out = held.run(folder, capsys)
        finally:
            ctypes.WinDLL("kernel32").CloseHandle(wintypes.HANDLE(h))
        with m.exclusion_guard(held.site):      # and the tool cannot open it while this step holds it
            assert make(str(guard), 0xC0000000, 0, None, 4, 0, None) == INVALID
    else:
        with m.exclusion_guard(held.site):
            code, out = held.run(folder, capsys)
    assert code == 2 and "LOCK_CONTENDED" in out["message"] and held.place.read_bytes() == before
    assert held.run(folder, capsys)[0] == 0


@pytest.mark.parametrize("seq, names, revoked, by, why", [
    (2, ("reg1", "reg2", "list1"), (), "reg1", "not signed"), (2, ("reg1", "list2"), (), "list2", "not signed"), (1, ("reg1", "reg2", "list1"), (), "list1", "sequence"),
    (2, ("reg1",), (), "list1", "no usable trust_list"), (2, ("list1",), (), "list1", "no usable register"),
    (2, ("reg1", "reg2", "list1"), ("reg1",), "list1", "BAD_SIGNATURE")])
def test_a_list_that_would_harm_the_site_is_refused(held, capsys, seq, names, revoked, by, why):
    before = held.place.read_bytes()
    code, out = held.run(held.offer(held.trust(seq, *names, revoked=revoked), by), capsys)
    assert code == 2 and why in out["message"] and held.place.read_bytes() == before
