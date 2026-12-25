"""The native-library check, on this computer's own python.exe: it asks for its pythonXY.dll and for the Visual C++ runtime."""
import importlib.util
import shutil
import sys
import zipfile
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows programs")
spec = importlib.util.spec_from_file_location("bundle_dependencies", Path(__file__).resolve().parents[1] / "tools" / "release" / "bundle_dependencies.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def test_what_is_not_in_the_package_is_named(tmp_path):
    base = Path(sys.base_prefix)
    dll = f"python{sys.version_info.major}{sys.version_info.minor}.dll"
    shutil.copy(base / "python.exe", tmp_path)
    (tmp_path / "notes.dll").write_text("not a program")
    r = m.check(tmp_path)
    assert r["missing"][dll] == ["python.exe"] and "vcruntime140.dll" in r["missing"] and r["windows"] > 0 and "kernel32.dll" not in r["missing"]
    shutil.copy(base / dll, tmp_path)
    (tmp_path / "vc_redist.x64.exe").write_bytes(b"")
    r = m.check(tmp_path)
    assert not r["missing"] and r["carried"] == 1 and r["runtime"] >= 1


def test_programs_inside_archives_are_read_too(tmp_path):
    base = Path(sys.base_prefix)
    dll = f"python{sys.version_info.major}{sys.version_info.minor}.dll"
    (tmp_path / "vc_redist.x64.exe").write_bytes(b"")
    with zipfile.ZipFile(tmp_path / "python-embed.zip", "w") as z:
        z.write(base / "python.exe", "python.exe")
    r = m.check(tmp_path)
    assert r["missing"] == {dll: ["python-embed.zip!python.exe"]} and r["in_archives"] == 1
    with zipfile.ZipFile(tmp_path / "part.whl", "w") as z:      # what one archive brings serves the other: Setup unpacks both
        z.write(base / dll, "package/" + dll)
    r = m.check(tmp_path)
    assert not r["missing"] and r["carried"] == 1 and r["in_archives"] == 2
    (tmp_path / "damaged.whl").write_bytes(b"PK")
    with pytest.raises(zipfile.BadZipFile):
        m.check(tmp_path)


@pytest.mark.parametrize("name, state", [("vcruntime140.dll", "runtime"), ("vcruntime140_1.dll", "runtime"), ("msvcp140_atomic_wait.dll", "runtime"),
                                         ("msvcp120.dll", "missing"), ("vcruntime140d.dll", "missing"), ("msvcp140d.dll", "missing"), ("msvcrt.dll", "windows")])
def test_the_installer_covers_only_the_runtime_it_brings(tmp_path, monkeypatch, name, state):
    (tmp_path / "vc_redist.x64.exe").write_bytes(b"")
    (tmp_path / "a.dll").write_bytes(b"")
    monkeypatch.setattr(m, "imports", lambda b: {name})
    r = m.check(tmp_path)
    assert bool(r["missing"]) == (state == "missing") and (state == "missing" or r[state])
