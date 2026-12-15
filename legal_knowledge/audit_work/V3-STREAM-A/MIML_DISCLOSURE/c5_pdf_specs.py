"""--held-pdf specs for disclosure_rescan.py from the C5 source copy register: every C5 copy present in local custody
(build CAS), split by evidence class. Prints one spec per line (PATH|CLASS|provenance JSON).

    python -I c5_pdf_specs.py <C5 source_copy_register.csv> {documented|undocumented} <CAS_DIR> [<CAS_DIR> ...]
"""
import csv
import json
import sys
from pathlib import Path

reg, want, cas = Path(sys.argv[1]), sys.argv[2], [Path(c) for c in sys.argv[3:]]
for r in csv.DictReader(open(reg, encoding="utf-8")):
    sha = r.get("sha256") or ""
    local = next((c / sha[:2] / sha for c in cas if len(sha) == 64 and (c / sha[:2] / sha).is_file()), None)
    if local is None:
        continue
    documented = r["copy_evidence_class"] == "DOCUMENTED_PRIMARY_COPY"
    if documented != (want == "documented"):
        continue
    cls = "C5_" + ("DOCUMENTED_PRIMARY" if documented else "PROVENANCE_UNDOCUMENTED") + "_" + (r["c4_effective_source_class"] or "UNCLASSIFIED")
    prov = {"c5_copy_id": r["copy_id"], "c5_source_id": r["source_id"], "copy_evidence_class": r["copy_evidence_class"],
            "c4_effective_source_class": r["c4_effective_source_class"] or None, "text_layer_class": r["text_layer_class"],
            "register": "SOURCE-LIBRARY-C5/registers/source_copy_register.csv"}
    print(f"{local}|{cls}|{json.dumps(prov, sort_keys=True)}")
