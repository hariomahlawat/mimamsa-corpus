import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("embedding_batches", Path(__file__).resolve().parents[1] / "tools" / "meaning" / "embedding_batches.py")
eb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(eb)
M = "a" * 64


def vectors(path, texts):
    body = b"MIMVEC01" + (2).to_bytes(4, "little") + len(texts).to_bytes(4, "little") + bytes(4)
    body += b"".join(eb.key(M, 256, t) + bytes([i % 256] * 8) for i, t in enumerate(texts))
    path.write_bytes(body + hashlib.sha256(body).digest())


def test_groups_follow_the_builds_order():
    first = ["ccc", "a", "bb", "a", "dd"]
    g = eb.groups([first, first + ["zz", "y"]], M, 256, batch=2)
    # by length, equal lengths in index order, each text once; then only what the second library adds
    assert [[t for _, t in x] for x in g] == [["a", "bb"], ["dd", "ccc"], ["y", "zz"]]


def test_texts_added_alone_are_groups_of_one():
    g = eb.groups([["a", "bb"]], M, 256, batch=2, alone=[["bb", "zzz", "y", "zzz"]])
    assert [[t for _, t in x] for x in g] == [["a", "bb"], ["y"], ["zzz"]]


def test_length_is_counted_as_dotnet_counts_it():
    assert eb.utf16("a\U0001F600") == 3


def test_record_drops_foreign_groups_and_lists_other_texts():
    g = eb.groups([["a", "bb", "ccc", "dddd"]], M, 256, batch=2)
    r = eb.record(g, ["a"], M, 256, {"bb": {"doc-1"}}, {"doc-1"}, {"doc-1": "page read again"})
    assert len(r["batches"]) == 1 and list(r["others"].values()) == [{"doc": "doc-1", "why": "page read again", "text": "bb"}]
    with pytest.raises(SystemExit):
        eb.record(g, ["a", "never listed"], M, 256)


@pytest.mark.parametrize("docs, held, allow", [
    ({}, {"doc-1"}, {"doc-1": "x"}),                                    # its document is not known
    ({"bb": {"doc-1"}}, {"doc-1"}, {}),                                 # not allowed by name
    ({"bb": {"doc-2"}}, {"doc-1"}, {"doc-2": "x"}),                     # allowed, but the document is gone
    ({"bb": {"doc-1", "doc-2"}}, {"doc-1"}, {"doc-1": "x"}),            # stood in a second document that is gone
])
def test_withdrawn_text_never_travels(docs, held, allow):
    with pytest.raises(SystemExit) as e:
        eb.record(eb.groups([["a", "bb"]], M, 256), ["a"], M, 256, docs, held, allow)
    assert "bb" not in str(e.value).split()


def run_args(tmp_path, own, allow=True):
    """A library of `own` texts whose earlier build held one more, embedded among them."""
    texts = [f"text {i:02d}" for i in range(own)]
    for name, t in (("one", texts[:3] + ["earlier"] + texts[3:]), ("site", texts)):
        (tmp_path / name).write_text("\n".join(json.dumps({"t": x, "doc": "doc-1"}) for x in t), encoding="utf-8")
    vectors(tmp_path / "v", texts + ["earlier"])
    return texts, ["--listing", str(tmp_path / "one"), "--site", str(tmp_path / "site"), "--vectors", str(tmp_path / "v"),
                   "--model-sha256", M, "--out", str(tmp_path / "b.json"), "--pack-out", str(tmp_path / "p")] \
        + (["--allow", "doc-1=page read again"] if allow else [])


def nothing_written(tmp_path):
    return not (tmp_path / "b.json").exists() and not (tmp_path / "p").exists()


def test_run_writes_the_record_and_the_sites_own_vectors(tmp_path, capsys):
    texts, args = run_args(tmp_path, 20, allow=False)
    with pytest.raises(SystemExit):
        eb.main(args)
    assert nothing_written(tmp_path)
    args += ["--allow", "doc-1=page read again"]
    assert eb.main(args) == 0
    assert "2 groups, 20 texts of the site, 1 other texts of 1 documents" in capsys.readouterr().out
    _, dim, rows = eb.read_vectors(tmp_path / "p")
    assert dim == 2 and rows.keys() == {eb.key(M, 256, t) for t in texts}
    raw = bytearray((tmp_path / "v").read_bytes())
    raw[30] ^= 1
    (tmp_path / "v").write_bytes(raw)
    with pytest.raises(SystemExit):
        eb.main(args)


def test_a_record_the_site_would_refuse_is_not_written(tmp_path):
    _, args = run_args(tmp_path, 19)   # 1 other text for 19: the site allows one for each 20
    with pytest.raises(SystemExit, match="a site would refuse"):
        eb.main(args)
    assert nothing_written(tmp_path)


def test_the_limit_is_the_programs_own():
    cs = (Path(__file__).resolve().parents[1] / "app/b1/src/Mimamsa.Core/ComponentVerification/EmbeddingBatches.cs").read_text(encoding="utf-8")
    assert f"OthersOneIn = {eb.OTHERS_ONE_IN};" in cs and "others.Count > site.Count / OthersOneIn" in cs
