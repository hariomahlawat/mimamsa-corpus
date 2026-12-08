"""V3 Stream A D-3: validate every record of a staged generation against the c16 JSON Schemas (contract 2.1), directly.

GENERATION.json (CORPUS_GENERATION_MANIFEST_SCHEMA), every identity, admission and other exchange record (by its
record_kind), and every receipt artefact (GATE_RECEIPT_ARTEFACT_SCHEMA plus its payload semantics). Reports counts and
the first errors; also prints the GENERATION.json extraction-runtime entries.

    python -I d3_schema_check.py --repo <REPO or export> --stage <stage> --out <json>
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    for k in ("repo", "stage", "out"):
        ap.add_argument(f"--{k}", required=True)
    a = ap.parse_args(argv)
    sys.path[:0] = [str(Path(a.repo) / "app/contract")]
    from mimamsa_contract.c16 import receipts
    from mimamsa_contract.c16.schemas import schema_errors
    st = Path(a.stage)
    c, errs = collections.Counter(), []
    man = json.loads((st / "exchange/GENERATION.json").read_bytes())
    for e in schema_errors(man):
        errs.append(f"GENERATION.json: {e}")
    c["corpus_generation_manifest"] += 1
    for p in sorted((st / "exchange").glob("*.jsonl")):
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            r = json.loads(line)
            for e in schema_errors(r):
                errs.append(f"{p.name}:{n}: {e}")
            c[r["record_kind"]] += 1
    for p in sorted((st / "registers/receipts").glob("*.json")):
        r = json.loads(p.read_bytes())
        for i in receipts.artefact_issues(r):
            errs.append(f"{p.name}: {i}")
        c["gate_receipt_artefact"] += 1
    runtime = [t for t in man["pinned_inputs"]["tools"] if t["name"] in ("PyMuPDF", "MuPDF")]
    out = {"record_kind": "v3_streamA_d3_schema_check", "corpus_generation_id": man["corpus_generation_id"],
           "records_checked": dict(sorted(c.items())), "errors": len(errs), "error_examples": errs[:20],
           "extraction_runtime_tools": runtime, "valid": not errs}
    Path(a.out).write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, indent=1))
    return 0 if not errs else 1


if __name__ == "__main__":
    raise SystemExit(main())
