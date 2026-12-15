"""Write a kbuild fetch plan (mimamsa-kbuild-fetch-plan/1) for the real-corpus build. Deterministic; no network.

    python app/kbuild/specs/make_fetch_plan.py --name real-sample-290 --sample app/b1/sample/SAMPLE_MANIFEST.json \
        --out app/kbuild/specs/real-sample-290.fetch.json [--extra-doc-ids <file>]

The plan names exactly what S1 fetches: the canonical dataset's manifests (their sha256 pinned here), the selected
doc_ids (sorted), the research inputs, and the Cycle 15 v7 candidate package at its receipt revision with the sha256 of
every file taken from the receipt held in git. The plan's own sha256 is pinned in the build spec as the
`config_sha256` of the tool `mimamsa_kbuild.fetch_plan`, so the spec stays the one input of the build.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
HF_REPO = "hariomahlawat/mimamsa-corpus"
CANONICAL_REVISION = "3864faf3bb24edef4bfb18fa0916cc788eb68d79"
# data/manifest.csv and data/raw_manifest.csv at CANONICAL_REVISION (verified again at fetch against the pinned tree)
MANIFEST_SHA256 = {"data/manifest.csv": None, "data/raw_manifest.csv": None}
V7 = {
    "name": "cycle15-v7", "repo": HF_REPO, "revision": "217020dbd969e14c2373697f4094fa00557962a6",
    "branch_at_receipt": "cycle15-candidates", "namespace": "legal_knowledge/candidates/cycle15/v7",
    "receipt": {"git_ref": "origin/corpus/c14-collection-discovery-20261126", "git_commit": "ba1f4c16c3a2acae8d68b0ddc0859294e5091ec8",
                "path": "legal_knowledge/audit_work/C15-CORPUS-ENGINEERING/candidate-v7-hf-receipt.json",
                "sha256": "e9a18321bf8802572e047106ea90b17ceaed78398f6e7fc2254ea4cd34cf7c75"},
    "files": ["records.jsonl", "pages.jsonl.gz", "portable-manifest.json", "source-manifest.json"],
}
RESEARCH = [{"path": "legal_knowledge/reference_data/abbreviations/v1.0/army_abbreviations_versioned_union_v1.0.json", "as": "abbreviations"}]
_HEX = set("0123456789abcdef")


def parse_transport_arg(arg: str, default_revision: str) -> tuple[Path, str]:
    """`FILE` or `FILE@REVISION`: a successor generation's receipts archive may live at a later HF commit than the
    canonical pin. REVISION must be a full 40-hex commit id (no branch names: the plan pins, it does not follow)."""
    if "@" in arg:
        f, rev = arg.rsplit("@", 1)
        if len(rev) != 40 or not set(rev) <= _HEX:
            raise SystemExit(f"{arg}: the transport revision must be a full 40-hex commit id")
        return Path(f), rev
    return Path(arg), default_revision


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--sample", type=Path, help="a committed sample manifest listing doc_ids (documents[].doc_id)")
    ap.add_argument("--population", type=Path, help="a committed population dry run (kbuild_population_dry_run): its eligible_doc_ids")
    ap.add_argument("--doc-ids", type=Path, help="a committed file, one doc_id per line: the explicit selection")
    ap.add_argument("--revision", help="canonical revision (40-hex); default the B1 sample revision")
    ap.add_argument("--pin-record", type=Path, help="JSON object recorded verbatim in the plan as canonical.pin_record")
    ap.add_argument("--extra-doc-ids", type=Path, help="optional file, one doc_id per line, added to the selection")
    ap.add_argument("--manifest-sha256", nargs=2, action="append", metavar=("PATH", "SHA256"), default=[])
    ap.add_argument("--manifest-addition", nargs=2, action="append", metavar=("PATH", "SHA256"), default=[],
                    help="a data/manifest_additions/<name>_manifest.csv or _raw_manifest.csv the adapter reads (pinned)")
    ap.add_argument("--receipts-transport", action="append", default=[], metavar="FILE[@REVISION]",
                    help="a git-held HF_TRANSPORT_<batch>.json: the producer generation's receipts are read from its archive "
                         "at REVISION (a full 40-hex HF commit; default --revision) (receipts_transport; contract 2.1 unchanged)")
    ap.add_argument("--reconcile-inputs", action="store_true",
                    help="R2 G4: also fetch (never select or bundle) every input of the S2 public-inventory reconcile "
                         "(canonical.reconcile_inputs: data/manifest_additions/, data/meta/, data/text/ at --revision)")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    if sum(map(bool, (a.sample, a.population, a.doc_ids))) != 1:
        raise SystemExit("give exactly one of --sample, --population or --doc-ids")
    revision = a.revision or CANONICAL_REVISION
    if a.doc_ids:
        ids = {x.strip() for x in a.doc_ids.read_text(encoding="utf-8").splitlines() if x.strip()}
        basis_src = a.doc_ids
    elif a.sample:
        ids = {d["doc_id"] for d in json.loads(a.sample.read_text(encoding="utf-8"))["documents"]}
        basis_src = a.sample
    else:
        pop = json.loads(a.population.read_text(encoding="utf-8"))
        if pop.get("record_kind") != "kbuild_population_dry_run" or pop["revision"]["commit"] != revision:
            raise SystemExit("the population dry run was not computed at --revision")
        ids = set(pop["eligible_doc_ids"])
        basis_src = a.population
    if a.extra_doc_ids:
        ids |= {x.strip() for x in a.extra_doc_ids.read_text(encoding="utf-8").splitlines() if x.strip()}
    receipt = json.loads(subprocess.run(["git", "-C", str(REPO), "show", f"{V7['receipt']['git_commit']}:{V7['receipt']['path']}"],
                                        capture_output=True, check=True).stdout)
    if receipt["revision"] != V7["revision"] or receipt["namespace"] != V7["namespace"] or receipt.get("application_eligible") is not False:
        raise SystemExit("the v7 receipt does not match the pinned revision/namespace, or claims application eligibility")
    v7 = dict(V7, expected_sha256={f: receipt["sha256"][f"{V7['namespace']}/{f}"] for f in V7["files"]})
    man = dict(MANIFEST_SHA256)
    man.update({p: s for p, s in a.manifest_sha256})
    plan = {
        "record_kind": "kbuild_fetch_plan", "format": "mimamsa-kbuild-fetch-plan/1", "name": a.name,
        "canonical": {"repo": HF_REPO, "revision": revision, "layout": "HF_CANONICAL_V1",
                      "manifests": dict(sorted(man.items())), "doc_ids": sorted(ids), "research": RESEARCH,
                      "selection_basis": f"{'doc_ids' if (a.sample or a.doc_ids) else 'eligible_doc_ids'} of {basis_src.as_posix()}" + (f" plus {a.extra_doc_ids.as_posix()}" if a.extra_doc_ids else "")},
        "v7": [v7],
        "transfer": {"max_workers": 2, "max_bytes_per_second": 8388608, "min_free_disk_bytes": 10737418240, "retries": 4, "timeout_seconds": 120},
    }
    if a.reconcile_inputs:
        sys.path.insert(0, str(REPO / "app" / "kbuild"))
        from mimamsa_kbuild.real_corpus import RECONCILE_PREFIXES, RECONCILE_PURPOSE
        plan["canonical"]["reconcile_inputs"] = {"prefixes": list(RECONCILE_PREFIXES), "purpose": RECONCILE_PURPOSE}
    if a.pin_record:
        plan["canonical"]["pin_record"] = json.loads(a.pin_record.read_text(encoding="utf-8"))
    if a.manifest_addition:
        plan["canonical"]["manifest_additions"] = dict(sorted((p, s) for p, s in a.manifest_addition))
    if a.receipts_transport:
        plan["producer_generation_transport"] = []
        for arg in a.receipts_transport:
            f, t_rev = parse_transport_arg(arg, revision)
            t = json.loads(f.read_text(encoding="utf-8"))
            if t.get("record_kind") != "v3_streamA_hf_receipts_transport" or t.get("contract_unchanged") is not True:
                raise SystemExit(f"{f}: not a receipts transport manifest")
            plan["producer_generation_transport"].append({
                "corpus_generation_id": t["corpus_generation_id"], "hf_repo": HF_REPO, "hf_revision": t_rev,
                "archive_path": t["archive_path"], "archive_sha256": t["archive_sha256"],
                "receipt_list_path": t["receipt_list_path"], "receipt_list_sha256": t["receipt_list_sha256"],
                "receipt_count": t["receipt_count"], "transport_manifest": f.resolve().relative_to(REPO).as_posix()})
    a.out.write_bytes((json.dumps(plan, indent=1, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8"))
    print(a.out, len(ids))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
