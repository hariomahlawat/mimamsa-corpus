"""tools/repo/apply_protection.py: an execution whose read-back or effective rules do not verify must exit non-zero."""
import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "repo"))
import apply_protection as ap  # noqa: E402


def fake_gh(store, effective):
    def gh(path, *a, input_json=None, check=True):
        if path.endswith("/rulesets") and "--method" not in a:
            return [{"name": r["name"], "id": i} for i, r in store.items()]
        if "--method" in a:
            rid = int(path.rsplit("/", 1)[1]) if path.rsplit("/", 1)[1].isdigit() else 100 + len(store)
            store[rid] = copy.deepcopy(input_json)
            return {"id": rid}
        if "/rulesets/" in path:
            r = copy.deepcopy(store[int(path.rsplit("/", 1)[1])])
            return r
        if "/rules/" in path:
            return [{"type": t} for t in effective]
        raise AssertionError(path)
    return gh


def run(monkeypatch, store, effective, tamper=None):
    gh = fake_gh(store, effective)
    if tamper:
        inner = gh
        def gh(path, *a, **k):  # noqa: F811
            r = inner(path, *a, **k)
            return tamper(r) if "/rulesets/" in path and "--method" not in a and isinstance(r, dict) and "rules" in r else r
    monkeypatch.setattr(ap, "gh", gh)
    monkeypatch.setattr(sys, "argv", ["apply_protection.py", "--execute", "--plan-sha256", ap.digest()])
    ap.main()


def test_verified_execution_succeeds(monkeypatch, capsys):
    run(monkeypatch, {}, ["deletion", "non_fast_forward", "pull_request"])
    assert "VERIFICATION_FAILED" not in capsys.readouterr().out


def test_disabled_ruleset_on_read_back_exits_nonzero(monkeypatch, capsys):
    with pytest.raises(SystemExit) as e:
        run(monkeypatch, {}, ["deletion", "non_fast_forward", "pull_request"], tamper=lambda r: {**r, "enforcement": "disabled"})
    assert e.value.code == 1
    out = [json.loads(l) for l in capsys.readouterr().out.splitlines()]
    assert out[-1]["result"] == "VERIFICATION_FAILED" and all("read-back mismatch" in f for f in out[-1]["failures"])


def test_missing_effective_rules_exit_nonzero(monkeypatch, capsys):
    with pytest.raises(SystemExit) as e:
        run(monkeypatch, {}, ["deletion"])
    assert e.value.code == 1
    assert "lack" in capsys.readouterr().out
