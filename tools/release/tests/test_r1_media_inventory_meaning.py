"""A package with search by meaning: its model files are disposed by the committed pin, and anything else beside them is a problem."""
import json
import os

import pytest

from test_r1_media_inventory_tempfile import h, inv, pkg  # noqa: F401  (pkg is a fixture)

UPSTREAM = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "upstream_licences")
MODEL = b"made-up model bytes"


def run(folder, tmp_path, monkeypatch, files):
    """Adds the files to the miniature package and runs the tool; gives its exit code and what it wrote."""
    for rel, data in files.items():
        path = os.path.join(folder, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(data)
    with open(os.path.join(folder, "SHA256SUMS"), "a", encoding="utf-8") as fh:
        fh.write("".join(f"{h(d)} *{r}\n" for r, d in files.items()))
    pin, out = tmp_path / "pin.json", tmp_path / "out"
    pin.write_text(json.dumps({"repo": "made/up", "revision": "r1", "files": {"onnx/model_int8.onnx": {"sha256": h(MODEL)}}}), encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["x", "--package", folder, "--nuget", str(tmp_path / "none"), "--out", str(out),
                                     "--upstream-licences", UPSTREAM, "--meaning-pin", str(pin)])
    with pytest.raises(SystemExit) as end:
        inv.main()
    return end.value.code, json.loads((out / "MEDIA_INVENTORY.json").read_text(encoding="utf-8")), (out / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")


GOOD = {"meaning/LICENSE": b"MIT", "meaning/NOTICE": b"n", "meaning/MODEL.json": b"{}", "meaning/bge-m3/onnx/model_int8.onnx": MODEL,
        "bin/web/library_fit.json": b"{}"}


def test_the_pinned_model_is_disposed_with_its_licence(pkg, tmp_path, monkeypatch):  # noqa: F811
    code, found, notices = run(pkg, tmp_path, monkeypatch, GOOD)
    assert (code, found["problems"]) == (0, [])
    row = next(r for r in found["rows"] if r["path"].endswith("model_int8.onnx"))
    assert row["origin"] == "made/up @r1" and row["licence"].startswith("MIT") and row["text_scannable"] is False
    assert "meaning/LICENSE" in notices


@pytest.mark.parametrize("extra", [{"meaning/bge-m3/onnx/model_int8.onnx": b"other bytes"}, {"meaning/bge-m3/extra.json": b"{}"},
                                   {"meaning/vectors.mvs": b"v"}, {"bin/web/other.json": b"{}"}])
def test_a_file_that_is_not_pinned_is_a_problem(pkg, tmp_path, monkeypatch, extra):  # noqa: F811
    code, found, _ = run(pkg, tmp_path, monkeypatch, {**GOOD, **extra})
    assert code == 1 and len(found["problems"]) == 1 and next(iter(extra)) in found["problems"][0]


def test_a_package_without_it_says_nothing_of_it(pkg, tmp_path, monkeypatch):  # noqa: F811
    code, _, notices = run(pkg, tmp_path, monkeypatch, {})
    assert code == 0 and "meaning" not in notices
