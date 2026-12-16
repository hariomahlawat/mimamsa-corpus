"""Runs the V3-C2 suite (C2, K2, K1/E1, R3.6 ports, Q13/Q15/Q16 research store) under the legal-audit CI.

The suite lives in legal_knowledge/audit_work/V3-C2/tests; this file loads it by path so its `tests` package does not
collide with this one.
"""
import importlib.util
import sys
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1] / "legal_knowledge" / "audit_work" / "V3-C2"
if str(PKG) not in sys.path:
    sys.path.insert(0, str(PKG))

for _name in ("test_evidence_state", "test_quote_verifier", "test_candidates", "test_ports_parity", "test_verifier_port",
              "test_research_store", "test_treatment_export_gate", "test_manifest_schema"):
    _spec = importlib.util.spec_from_file_location(f"v3c2_{_name}", PKG / "tests" / f"{_name}.py")
    _mod = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_mod)
    for _k, _v in vars(_mod).items():
        if isinstance(_v, type) and issubclass(_v, unittest.TestCase) and _v is not unittest.TestCase:
            globals()[f"{_name}__{_k}"] = _v

if __name__ == "__main__":
    unittest.main()
