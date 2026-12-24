"""The native-library check, on this computer's own python.exe: it asks for its pythonXY.dll and for the Visual C++ runtime."""
import importlib.util
import shutil
import sys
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
