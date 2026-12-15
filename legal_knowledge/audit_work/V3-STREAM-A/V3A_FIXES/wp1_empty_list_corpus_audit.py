"""V3A-01 / V3A-06 corpus audit (prepared for a coordinated window; NOT run by the fixing agent).

For every PDF identity of a built bundle, the site's own image account (`mimamsa_importer.pdf_images.analyse`, the
fixed importer) is compared with the producer's declared list and with an independent Poppler census
(`pdfimages -list`). Population (the same selection as Codex's `images()` check, plus the non-empty lists so that the
fix's effect on currently served copies is measured too):
  EMPTY     served copies whose identity declares `embedded_images == []` (Codex counted 662);
  DECLARED  copies with a non-empty declared list (the WP-1 affected set; Codex counted 406 served).

Output (numbers, hashes and reason codes only - no text, no paths of the held corpus beyond the bundle-relative
`originals/<sha256>.pdf` convention): one JSON line per copy in <out>/copies.jsonl and a summary in <out>/summary.json:
  - declared count; site membership, rendered XObject/inline counts, repeated draws, masked draws, surfaces;
  - site reasons (REASON_CODES) and the importer codes `c16.image_issues` would add;
  - for DECLARED: whether the site's hashes equal the declared hashes (fact present and equal = still SITE_VERIFIED);
  - Poppler: rows by type (image/stencil/mask/smask), inline rows, exit code; agreement of rendered counts.
  - soft masks (owner decision B2, 2026-12-10; R2_B2_SOFTMASK.md): per copy, the distinct listed image objects by
    mask class (`check_class` code; SMASK_NOT_BOUND = soft mask without /Matte), draws with an image soft mask and
    draws under a graphics-state soft mask, and whether the copy's ONLY reasons are the B2 codes. With
    `--base-pdf-images <file>` (the pre-B2 module, e.g. `git show 305d045b:app/importer/mimamsa_importer/pdf_images.py`)
    a copy carrying a B2 reason is also analysed with the pre-B2 rule: `b2_newly_refused` is true when the pre-B2 site
    gave a fact equal to the declared list (SITE_VERIFIED before B2) and the B2 site gives none - the exact population
    whose served state B2 changes.
Read-only on the build tree. Each PDF is analysed in a worker process with a wall-clock limit.

usage:
  python -I wp1_empty_list_corpus_audit.py --plan  --build <BUILD> --repo <REPO>
  python -I wp1_empty_list_corpus_audit.py --run   --build <BUILD> --repo <REPO> --out <SCRATCH>/wp1-audit
         [--workers 4] [--timeout 300] [--population EMPTY|DECLARED|BOTH] [--no-poppler]
         [--base-pdf-images <SCRATCH>/pdf_images_305d045b.py]
<BUILD> is the build directory holding S5/ and S8/ (e.g. the corrected-r3 build); <REPO> the worktree with the fix.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import hashlib
import json
import pathlib
import subprocess
import sys
import time
from collections import Counter


def _jsonl(p: pathlib.Path):
    with p.open("rb") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def population(build: pathlib.Path, which: str):
    bundle = build / "S8" / "bundle"
    site = next((build / "S5" / "site" / "generations").iterdir())
    verdicts = json.loads((site / "c16" / "verdicts.json").read_bytes())
    served = {(c["doc_id"], c["sha256"]): c["served"] for c in verdicts["copies"]}
    out = []
    for x in _jsonl(bundle / "corpus-v2" / "identities.jsonl"):
        key = (x["doc_id"], x["source_copy"]["sha256"])
        if x["source_copy"]["detected_format"] != "PDF" or not isinstance(x["embedded_images"], list):
            continue
        kind = "EMPTY" if x["embedded_images"] == [] else "DECLARED"
        if which != "BOTH" and kind != which:
            continue
        if kind == "EMPTY" and not served.get(key):
            continue
        out.append({"doc_id": key[0], "sha256": key[1], "population": kind, "served": bool(served.get(key)),
                    "bytes": x["source_copy"]["bytes"], "declared": [i["image_sha256"] for i in x["embedded_images"]],
                    "path": str(bundle / "originals" / f"{key[1]}.pdf")})
    return out


B2_CODES = ("SMASK_NOT_BOUND", "GSTATE_SMASK_NOT_BOUND")


def _mask_classes(pdf_images, data: bytes, membership: list) -> dict:
    """Distinct listed image objects by `check_class` outcome (None = accepted), from the image dictionaries only."""
    out = Counter()
    try:
        doc = pdf_images.PdfDoc(data)
    except Exception:  # noqa: BLE001 - unreadable: the main analysis already reports it
        return {}
    for num in sorted(set(membership)):
        try:
            pdf_images.check_class(doc, doc.get(num))
            out["ACCEPTED"] += 1
        except pdf_images.Unsupported as exc:
            out[exc.code] += 1
        except Exception:  # noqa: BLE001
            out["IMAGE_DATA_INVALID"] += 1
    return dict(out)


def _base_module(path: str):
    import importlib.util
    spec = importlib.util.spec_from_file_location("pdf_images_pre_b2", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _work(args):
    repo, item, poppler, timeout, base_path = args
    sys.path[:0] = [str(pathlib.Path(repo) / "app" / "importer"), str(pathlib.Path(repo) / "app" / "contract")]
    from mimamsa_importer import c16, pdf_images
    p = pathlib.Path(item["path"])
    data = p.read_bytes()
    row = {k: item[k] for k in ("doc_id", "sha256", "population", "served", "bytes")}
    row["sha256_ok"] = hashlib.sha256(data).hexdigest() == item["sha256"]
    t0 = time.perf_counter()
    a = pdf_images.analyse(data, hashes=item["population"] == "DECLARED")
    row["site_seconds"] = round(time.perf_counter() - t0, 3)
    row["site"] = pdf_images.census_summary(a)
    ident = {"embedded_images": [{} for _ in item["declared"]]} if item["declared"] else {"embedded_images": []}
    row["importer_codes"] = c16.image_issues(ident, data)
    row["declared"] = len(item["declared"])
    if item["population"] == "DECLARED":
        row["site_hashes_equal_declared"] = a["hashes"] == item["declared"]
    # B2 soft-mask population
    b2 = sorted(set(a["reasons"]) & set(B2_CODES))
    row["b2"] = {"reasons": b2, "only_b2_reasons": bool(b2) and set(a["reasons"]) <= set(B2_CODES),
                 "image_classes": _mask_classes(pdf_images, data, a["membership"]),
                 "smask_draws": row["site"].get("smask_draws"), "gstate_smask_draws": row["site"].get("gstate_smask_draws")}
    if base_path and b2:
        pre = _base_module(base_path).analyse(data, hashes=True)
        row["b2"]["pre_b2_reasons"] = pre["reasons"]
        row["b2"]["pre_b2_hashes_equal_declared"] = pre["hashes"] is not None and pre["hashes"] == item["declared"]
        row["b2"]["b2_newly_refused"] = row["b2"]["pre_b2_hashes_equal_declared"] and a["hashes"] is None
    if poppler:
        try:
            pr = subprocess.run(["pdfimages", "-list", str(p)], capture_output=True, text=True, timeout=timeout)
            rows = [ln.split() for ln in pr.stdout.splitlines()[2:] if ln.strip()]
            row["poppler"] = {"rc": pr.returncode, "types": dict(Counter(r[2] for r in rows)),
                              "rendered": sum(r[2] in ("image", "stencil") for r in rows),
                              "inline": sum(r[2] in ("image", "stencil") and r[10] == "[inline]" for r in rows)}
        except subprocess.TimeoutExpired:
            row["poppler"] = {"rc": "TIMEOUT"}
    return row


def main() -> int:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--plan", action="store_true")
    g.add_argument("--run", action="store_true")
    ap.add_argument("--build", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--out")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--population", default="BOTH", choices=("EMPTY", "DECLARED", "BOTH"))
    ap.add_argument("--no-poppler", action="store_true")
    ap.add_argument("--base-pdf-images", help="pre-B2 pdf_images.py, for the exact b2_newly_refused count")
    a = ap.parse_args()
    items = population(pathlib.Path(a.build), a.population)
    sizes = Counter()
    for i in items:
        sizes[i["population"], "copies"] += 1
        sizes[i["population"], "bytes"] += i["bytes"]
    plan = {f"{k[0]}_{k[1]}": v for k, v in sorted(sizes.items())}
    plan["largest_bytes"] = max((i["bytes"] for i in items), default=0)
    if a.plan:
        print(json.dumps(plan, indent=1))
        return 0
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    summary = Counter()
    t0 = time.time()
    with (out / "copies.jsonl").open("w", encoding="utf-8") as f, cf.ProcessPoolExecutor(a.workers) as ex:
        futs = {ex.submit(_work, (a.repo, i, not a.no_poppler, a.timeout, a.base_pdf_images)): i for i in items}
        for fut in cf.as_completed(futs):
            i = futs[fut]
            try:
                row = fut.result(timeout=a.timeout)
            except Exception as exc:  # noqa: BLE001 - a crash is a result, recorded and counted
                row = {"doc_id": i["doc_id"], "sha256": i["sha256"], "population": i["population"], "error": type(exc).__name__}
            f.write(json.dumps(row, sort_keys=True) + "\n")
            pop = row["population"]
            summary[pop, "copies"] += 1
            if "error" in row:
                summary[pop, "worker_error"] += 1
                continue
            for c in row["importer_codes"]:
                summary[pop, c] += 1
            summary[pop, "refused_by_image_account" if row["importer_codes"] else "image_account_clean"] += 1
            if pop == "DECLARED":
                summary[pop, "site_hashes_equal_declared"] += bool(row["site_hashes_equal_declared"])
            b2 = row.get("b2") or {}
            for c in b2.get("reasons", []):
                summary[pop, "b2_copies_" + c] += 1
            summary[pop, "b2_copies_only_b2_reasons"] += bool(b2.get("only_b2_reasons"))
            summary[pop, "b2_copies_newly_refused"] += bool(b2.get("b2_newly_refused"))
            summary[pop, "b2_images_SMASK_NOT_BOUND"] += (b2.get("image_classes") or {}).get("SMASK_NOT_BOUND", 0)
            summary[pop, "b2_draws_image_smask"] += b2.get("smask_draws") or 0
            summary[pop, "b2_draws_gstate_smask"] += b2.get("gstate_smask_draws") or 0
            pp = row.get("poppler") or {}
            if isinstance(pp.get("rendered"), int):
                summary[pop, "poppler_rendered_equals_site_rendered"] += pp["rendered"] == row["site"]["rendered"]
                summary[pop, "poppler_finds_images"] += pp["rendered"] > 0
                summary[pop, "poppler_finds_inline"] += pp["inline"] > 0
    res = {"plan": plan, "counts": {f"{k[0]}:{k[1]}": v for k, v in sorted(summary.items())},
           "wall_seconds": round(time.time() - t0, 1), "workers": a.workers}
    (out / "summary.json").write_text(json.dumps(res, indent=1, sort_keys=True), encoding="utf-8")
    print(json.dumps(res, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
