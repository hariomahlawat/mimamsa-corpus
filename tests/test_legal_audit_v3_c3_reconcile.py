"""CI entry point for the V3A-09 C3 reconciliation tests (offline). The tests live beside the tool in
legal_knowledge/audit_work/V3-C3/RECONCILE/."""
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "legal_knowledge/audit_work/V3-C3/RECONCILE"
sys.path.insert(0, str(TOOLS))
from test_c3_reconcile import *  # noqa: E402,F401,F403
