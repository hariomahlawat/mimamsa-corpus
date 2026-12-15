"""PinnedRepo.list_prefix: transient listing errors are retried with backoff; an absent folder is an empty listing;
refusal only after the bounded retries (same policy as the path listing)."""
from __future__ import annotations

import types

import huggingface_hub
import pytest

from mimamsa_kbuild import hf_fetch
from mimamsa_kbuild.errors import BuildRefused

REV = "7" * 40


class HTTPStatusError(Exception):
    pass


class RemoteEntryNotFoundError(Exception):
    pass


def _entry(path):
    return types.SimpleNamespace(path=path, size=3, blob_id="b" * 40, lfs=None)


def _repo(tmp_path, monkeypatch, outcomes, retries=2):
    calls = []

    class FakeApi:
        def list_repo_tree(self, repo, **kw):
            calls.append(kw["path_in_repo"])
            o = outcomes[min(len(calls) - 1, len(outcomes) - 1)]
            if isinstance(o, Exception):
                raise o
            return iter([_entry(p) for p in o])

    monkeypatch.setattr(huggingface_hub, "HfApi", FakeApi)
    monkeypatch.setattr(hf_fetch, "_install_hub_client", lambda timeout: None)
    monkeypatch.setattr(hf_fetch.time, "sleep", lambda s: None)
    r = hf_fetch.PinnedRepo("o/n", REV, tmp_path, transfer=hf_fetch.Transfer(retries=retries))
    return r, calls


def test_transient_errors_are_retried_then_listed(tmp_path, monkeypatch):
    r, calls = _repo(tmp_path, monkeypatch, [HTTPStatusError("503"), HTTPStatusError("429"), ["g/x/a.txt"]])
    assert r.list_prefix("g/x") == ["g/x/a.txt"]
    assert len(calls) == 3 and r.stats.retries == 2


def test_absent_folder_is_an_empty_listing_without_retry(tmp_path, monkeypatch):
    r, calls = _repo(tmp_path, monkeypatch, [RemoteEntryNotFoundError("404")])
    assert r.list_prefix("g/x") == [] and len(calls) == 1 and r.stats.retries == 0


def _raw404(code):
    e = HTTPStatusError("404")
    e.response = types.SimpleNamespace(status_code=404, headers={"X-Error-Code": code})
    return e


def test_raw_404_entry_not_found_is_an_empty_listing(tmp_path, monkeypatch):
    # under the installed httpx2 client the hub raises the raw HTTPStatusError, not RemoteEntryNotFoundError
    r, calls = _repo(tmp_path, monkeypatch, [_raw404("EntryNotFound")])
    assert r.list_prefix("g/x") == [] and len(calls) == 1


@pytest.mark.parametrize("code", ["RevisionNotFound", "RepoNotFound", None])
def test_raw_404_for_a_missing_revision_or_repo_is_refused(tmp_path, monkeypatch, code):
    r, calls = _repo(tmp_path, monkeypatch, [_raw404(code)], retries=1)
    with pytest.raises(BuildRefused):
        r.list_prefix("g/x")


def test_refuses_after_bounded_retries(tmp_path, monkeypatch):
    r, calls = _repo(tmp_path, monkeypatch, [HTTPStatusError("503")], retries=2)
    with pytest.raises(BuildRefused) as e:
        r.list_prefix("g/x")
    assert "BUILD_FETCH_FAILED" in str(e.value.__dict__) + str(e.value) and len(calls) == 3


def test_a_failed_attempt_leaves_no_partial_entries(tmp_path, monkeypatch):
    class Partial:
        def __init__(self):
            self.n = 0

    state = Partial()

    class FakeApi:
        def list_repo_tree(self, repo, **kw):
            state.n += 1
            if state.n == 1:
                def gen():
                    yield _entry("g/x/partial.txt")
                    raise HTTPStatusError("reset")
                return gen()
            return iter([_entry("g/x/a.txt")])

    monkeypatch.setattr(huggingface_hub, "HfApi", FakeApi)
    monkeypatch.setattr(hf_fetch, "_install_hub_client", lambda timeout: None)
    monkeypatch.setattr(hf_fetch.time, "sleep", lambda s: None)
    r = hf_fetch.PinnedRepo("o/n", REV, tmp_path, transfer=hf_fetch.Transfer(retries=2))
    assert r.list_prefix("g/x") == ["g/x/a.txt"]
