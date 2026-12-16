"""V3 integration item 7: the app-side MIML gate (C# MimlTextGate) and miml_store.may_read_text share one truth table.

This test checks the committed table against the Python decision function; the C# suite
(app/b1/tests/Mimamsa.Tests/V3ResearchIntegrationTests.cs) checks the same table against MimlTextGate.Decide.
No manual wording is involved anywhere.
"""
import importlib.util
import itertools
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / "app" / "b1" / "tests" / "Mimamsa.Tests" / "fixtures" / "v3_research" / "miml_access_matrix.v1.json"

if "miml_store" in sys.modules:
    S = sys.modules["miml_store"]
else:
    spec = importlib.util.spec_from_file_location("miml_store", ROOT / "tools" / "legal_audit" / "miml_store.py")
    S = importlib.util.module_from_spec(spec)
    sys.modules["miml_store"] = S
    spec.loader.exec_module(S)


class MimlAppAccessParity(unittest.TestCase):
    def setUp(self):
        self.doc = json.loads(TABLE.read_text(encoding="utf-8"))

    def test_table_is_complete_and_unique(self):
        keys = [(r["role"], r["purpose"], r["publication"]) for r in self.doc["rows"]]
        expected = set(itertools.product([r.value for r in S.Role], [p.value for p in S.Purpose], [m.value for m in S.Publication]))
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(set(keys), expected)

    def test_table_equals_may_read_text(self):
        for r in self.doc["rows"]:
            allowed, reason = S.may_read_text(S.Role(r["role"]), S.Purpose(r["purpose"]), S.Publication(r["publication"]))
            self.assertEqual((allowed, reason), (r["allowed"], r["reason"]), r)

    def test_locator_only_denies_display_and_model_context_for_every_role(self):
        for r in self.doc["rows"]:
            if r["publication"] == "LOCATOR_ONLY" and r["purpose"] in ("DISPLAY", "LOCAL_MODEL_CONTEXT"):
                self.assertFalse(r["allowed"], r)

    def test_exactly_two_roles(self):
        self.assertEqual(sorted(r.value for r in S.Role), ["ADMIN", "USER"])


if __name__ == "__main__":
    unittest.main()
