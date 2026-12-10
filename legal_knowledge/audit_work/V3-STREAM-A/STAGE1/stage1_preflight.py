"""Stage 1 preflight (WINDOW_PLAN_STAGED_2026-12-10 gate 5): read-only checks before the replacement build starts.

    <PY> -I legal_knowledge/audit_work/V3-STREAM-A/STAGE1/stage1_preflight.py --repo <REPO> --build-root <BUILD>
         --scratch <SCRATCH> --dev-key <dev key file> [--expect-head <40-hex>] [--no-hf] [--out <file.json>]

Checks (each PASS/FAIL; exit 0 only when every check passes):
- free RAM >= 6 GiB;
- the build root is on C:; C: free minus the planned peak (build tree 17 GiB + cache growth 1 GiB + audit 1 GiB)
  >= 5 GiB; E: free minus 0.2 GiB of logs >= 10 GiB;
- no other heavy process: no python/dotnet/pdfimages/tesseract/codex process (other than this one) above 300 MB
  resident, and no process at all above 2 GiB resident apart from the OS memory manager;
- the worktree is clean and HEAD is the expected commit; the spec pins the fetch plan by sha256;
- MIMAMSA_MIML_STORE is set (value never printed) and MIMAMSA_MIML_PIN is NOT set (no pin override);
- the development key file exists (it is not read);
- HF (read-only, through the build's own S1 client, no token handled here): `main` is f8a46dfa, `stream-a-mkr2` is
  0be2b74d, and GENERATION.json of the shipping generation at 0be2b74d hashes to its pin.
Prints JSON with counts and PASS/FAIL only: no token, no private path, no store contents.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

GiB = 1 << 30
SPEC = "app/kbuild/specs/mkr2e-0be2b74d.spec.json"
PLAN = "app/kbuild/specs/mkr2d-0be2b74d.fetch.json"
HF_REPO = "hariomahlawat/mimamsa-corpus"
HF_MAIN = "f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9"
HF_MKR2 = "0be2b74d4dfaa6157e8109f9310854e63c035770"
GEN_PATH = "legal_knowledge/producer_generations/CG-20261209-streama-c14-ae63b116/GENERATION.json"
GEN_SHA = "9fea65d72228baf17513c3edf5a345de16fdcd5ec4d9a6f8aea880a5931dc231"
PLANNED_C_PEAK = 19 * GiB
HEAVY = ("python", "dotnet", "pdfimages", "tesseract", "codex")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--build-root", type=Path, required=True)
    ap.add_argument("--scratch", type=Path, required=True)
    ap.add_argument("--dev-key", type=Path, required=True)
    ap.add_argument("--expect-head")
    ap.add_argument("--no-hf", action="store_true")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    import psutil
    checks: dict[str, dict] = {}

    def check(name, ok, **info):
        checks[name] = {"result": "PASS" if ok else "FAIL", **info}

    vm = psutil.virtual_memory()
    check("ram_free_6GiB", vm.available >= 6 * GiB, free_gib=round(vm.available / GiB, 2), total_gib=round(vm.total / GiB, 2))
    build_drive = a.build_root.resolve().drive.upper()
    check("build_root_on_C", build_drive == "C:", drive=build_drive)
    c_free, e_free = psutil.disk_usage("C:\\").free, psutil.disk_usage("E:\\").free
    check("C_floor_after_peak", c_free - PLANNED_C_PEAK >= 5 * GiB, free_gib=round(c_free / GiB, 1), planned_peak_gib=PLANNED_C_PEAK // GiB)
    check("E_floor_after_logs", e_free - GiB // 5 >= 10 * GiB, free_gib=round(e_free / GiB, 1))
    check("scratch_on_C", a.scratch.resolve().drive.upper() == "C:", drive=a.scratch.resolve().drive.upper())

    me = os.getpid()
    heavy, huge = [], []
    for p in psutil.process_iter(["pid", "name", "memory_info"]):
        try:
            if p.info["pid"] == me or p.info["memory_info"] is None:
                continue
            rss, name = p.info["memory_info"].rss, (p.info["name"] or "").lower()
            if any(h in name for h in HEAVY) and rss > 300 * (1 << 20):
                heavy.append({"name": name, "rss_mb": rss >> 20})
            if rss > 2 * GiB and name not in ("memory compression", "system", "vmmem"):
                huge.append({"name": name, "rss_mb": rss >> 20})
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    check("no_heavy_process", not heavy and not huge, heavy=heavy, over_2GiB=huge)

    git = lambda *x: subprocess.run(["git", "-C", str(a.repo), *x], capture_output=True, text=True).stdout.strip()  # noqa: E731
    head, dirty = git("rev-parse", "HEAD"), git("status", "--porcelain")
    check("worktree_clean", dirty == "", changed_entries=len(dirty.splitlines()) if dirty else 0)
    check("head_expected", a.expect_head is None or head == a.expect_head, head=head)
    spec = json.loads((a.repo / SPEC).read_text(encoding="utf-8"))
    pin = next(t["config_sha256"] for t in spec["inputs"]["tools"] if t["name"] == "mimamsa_kbuild.fetch_plan")
    plan_sha = hashlib.sha256((a.repo / PLAN).read_bytes()).hexdigest()
    check("spec_pins_plan", pin == plan_sha, plan_sha256=plan_sha, release_id=spec["release"]["release_id"])

    check("miml_store_env_set", bool(os.environ.get("MIMAMSA_MIML_STORE")))
    check("miml_pin_override_absent", not os.environ.get("MIMAMSA_MIML_PIN"))
    check("dev_key_present", a.dev_key.is_file())

    if not a.no_hf:
        for sub in ("app/kbuild", "app/contract", "app/importer"):
            sys.path.insert(0, str(a.repo / sub))
        try:
            from huggingface_hub import HfApi
            from mimamsa_kbuild import hf_fetch
            hf_fetch._install_hub_client(60)
            api = HfApi()
            heads = {b.name: b.target_commit for b in api.list_repo_refs(HF_REPO, repo_type="dataset").branches}
            check("hf_main_unchanged", heads.get("main") == HF_MAIN, main=heads.get("main"))
            check("hf_stream_a_mkr2_head", heads.get("stream-a-mkr2") == HF_MKR2, head=heads.get("stream-a-mkr2"))
            from huggingface_hub import hf_hub_url
            from huggingface_hub.utils import build_hf_headers
            h = hashlib.sha256()
            with hf_fetch._default_client(60).stream("GET", hf_hub_url(HF_REPO, GEN_PATH, revision=HF_MKR2, repo_type="dataset"),
                                                     headers=build_hf_headers()) as r:
                status = r.status_code
                for b in r.iter_bytes():
                    h.update(b)
            check("hf_generation_pin", status == 200 and h.hexdigest() == GEN_SHA, status=status)
        except Exception as exc:   # network or auth failure: fail closed, no message body (may echo headers)
            check("hf_reachable", False, error=type(exc).__name__)

    ok = all(c["result"] == "PASS" for c in checks.values())
    out = {"record_kind": "v3_stage1_preflight", "result": "PASS" if ok else "FAIL", "checks": checks}
    text = json.dumps(out, indent=1, sort_keys=True)
    print(text)
    if a.out:
        a.out.write_text(text + "\n", encoding="utf-8")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
