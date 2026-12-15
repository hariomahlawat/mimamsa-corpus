"""V3-S1: import a development bundle into a NEW, private dev site for search measurement.

Reads the bundle only (never writes to it). Refuses to run if the site directory already exists with content.
Development trust only (the bundle's own dev trust list); the site is test data: never served to users, never
published, never uploaded. Runs at below-normal priority.

  python -I make_dev_site.py --bundle <DATA>/c16mkr1/build1/build/<build>/S8/bundle \
      --trust <DATA>/c16mkr1/build1/build/<build>/S8/dev-trust/trust_list.json --site <SCRATCH>/s1-site
"""
import argparse, ctypes, json, sys, time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / "app/contract"), str(REPO / "app/importer")]
from mimamsa_contract.restricted import load_register  # noqa: E402
from mimamsa_importer import configure_site, import_release  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--bundle", required=True)
ap.add_argument("--trust", required=True)
ap.add_argument("--site", required=True)
a = ap.parse_args()
if sys.platform == "win32":  # BELOW_NORMAL_PRIORITY_CLASS
    ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
site = Path(a.site)
if site.exists() and any(site.iterdir()):
    sys.exit("site directory is not empty; refusing (generations are never rewritten)")
site.mkdir(parents=True, exist_ok=True)
tl = json.loads(Path(a.trust).read_text(encoding="utf-8"))
keys = [k for k in tl["keys"] if k["holder"] == "DEVELOPMENT" and not k["revoked"]]
if len(keys) != 1:
    sys.exit("expected exactly one development key in the trust list")
configure_site(site, exclusion_channel="none")
t = time.time()
res = import_release(Path(a.bundle), site, trusted_public_key=bytes.fromhex(keys[0]["public_key_hex"]), mode="development",
                     register=load_register(REPO / "config/restricted_material.json"))
print(json.dumps({"release_id": res.release_id, "activated": res.activated, "refused": res.refused_reasons[:5],
                  "contract_errors": res.contract_errors, "unresolved": len(res.unresolved),
                  "seconds": round(time.time() - t, 1)}, indent=1))
