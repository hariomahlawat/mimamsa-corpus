"""FIXTURE-ONLY MIML arrangement for the journey drivers' OWN development releases (C16 S3-C restore journey, CP-1 slice).

Since the V3A-05 release gate, every kbuild build binds a pin-verified MIML index at S0 and reconciles its public
comparison inventory at S2. The drivers build small CP-1 fixture-mirror releases in process; a fixture mirror is not
a content-addressed corpus cache, so neither the real private store nor C4's committed reconcile tool can serve them
(S0 MIML_NO_STORE without a store; S2 CORPUS_TREE_MISSING with the real one). This module gives those builds exactly
the arrangement the kbuild build tests use (app/kbuild/tests/conftest.py):

- a SYNTHETIC private store of invented words (tests/miml_synthetic.py, the conftest seed), created under the run's
  own work folder, never the real store, with its own pin;
- the development-only reconcile and eligibility TEST STUBS (app/kbuild/tests/miml_reconcile_stub.py,
  miml_eligibility_stub.py).

Containment (fail closed, enforced by kbuild itself, not by this module): kbuild accepts the stub overrides only for a
DEVELOPMENT-signed CP-1 fixture-mirror build and refuses them, and the pin override, for any build with a real pinned
corpus source (BUILD_MIML_OVERRIDE_REAL_SOURCE). This module additionally refuses to start when any override is
already set in the environment (unknown origin), and restores the environment afterwards, so the arrangement cannot
leak into a later real-release step of the same process.

Results produced under this arrangement are FIXTURE evidence only: they say nothing about the MIML disclosure gate on
a real release and must not be reported as real-release assurance.
"""
from __future__ import annotations

import contextlib
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
STUBS = REPO / "app" / "kbuild" / "tests"
OVERRIDES = ("MIMAMSA_MIML_PIN", "MIMAMSA_MIML_RECONCILE_TOOL", "MIMAMSA_MIML_ELIGIBILITY_MODULE",
             "MIMAMSA_TEST_RECONCILE_FIXTURE", "MIMAMSA_TEST_ELIGIBILITY_BASIS")
KEYS = ("MIMAMSA_MIML_STORE",) + OVERRIDES
LABEL = ("FIXTURE: release builds used a synthetic MIML store (tests/miml_synthetic) and the development-only "
         "reconcile/eligibility test stubs, which kbuild accepts only for CP-1 fixture-mirror builds; not evidence of the "
         "MIML disclosure gate on any real release")


class FixtureMimlRefused(RuntimeError):
    pass


@contextlib.contextmanager
def fixture_miml(work: Path):
    """Set the FIXTURE arrangement for the duration of the block; yields a record for the run's evidence."""
    preset = [k for k in OVERRIDES if os.environ.get(k)]
    if preset:
        raise FixtureMimlRefused(f"MIML override variables already set ({', '.join(preset)}); refusing to run with an "
                                 "arrangement of unknown origin")
    tests = str(REPO / "tests")
    if tests not in sys.path:
        sys.path.insert(0, tests)
    import miml_synthetic as M
    base = Path(work) / "miml-synthetic"
    base.mkdir(parents=True, exist_ok=False)
    syn = M.make_store(base, M.uniq_words(41, 240, prefix=M.CANARY_PREFIX))
    before = {k: os.environ.get(k) for k in KEYS}
    os.environ["MIMAMSA_MIML_STORE"] = str(syn["root"])
    os.environ["MIMAMSA_MIML_PIN"] = str(syn["pin"])
    os.environ["MIMAMSA_MIML_RECONCILE_TOOL"] = str(STUBS / "miml_reconcile_stub.py")
    os.environ["MIMAMSA_MIML_ELIGIBILITY_MODULE"] = str(STUBS / "miml_eligibility_stub.py")
    try:
        yield {"miml_arrangement": LABEL}
    finally:
        for k, v in before.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def refuse_fixture_overrides(context: str) -> None:
    """For real-release drivers: refuse when any FIXTURE override is present in the environment."""
    preset = [k for k in OVERRIDES if os.environ.get(k)]
    if preset:
        raise FixtureMimlRefused(f"{context}: MIML fixture override variables are set ({', '.join(preset)}); a real-release "
                                 "journey never runs with them")
