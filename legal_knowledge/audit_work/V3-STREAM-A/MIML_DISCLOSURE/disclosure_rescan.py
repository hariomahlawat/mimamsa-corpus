"""MIML disclosure re-examination (owner directive 2026-12-08): public comparison set, provenance and hashes, and an
uncapped 12-word fingerprint scan of a repository revision. Prints and writes locations, hashes and counts only; no
manual or source wording leaves the private store or the scratch folder.

    python -I disclosure_rescan.py prepare --acquired-text DIR --request-log CSV --out-public DIR --manifest TSV
           [--held DIR ...]
    python -I disclosure_rescan.py scan --repo DIR --tools DIR --out-findings JSONL --out-summary JSON

prepare
  * acquired Supreme Court texts (third-party open-data reproductions of SCR pages, owner-approved class): the
    reporter's headnote is NOT public court wording, so only the text from the first "<CIVIL|CRIMINAL> APPELLATE
    JURISDICTION" / "ORIGINAL JURISDICTION" line (else "The Judgment of the Court was delivered by") is kept. A file with
    no marker is excluded, never guessed.
  * --held DIR (repeatable): held public corpus folders, hashed in place (read only).
  * the manifest lists every input: class, path (placeholder-rooted), sha256, bytes, and provenance.
scan
  * the C4 leak guard's own fingerprint check (`miml_leak_guard.fingerprint_findings`) over every tracked file, with no
    per-file cap; the fingerprint file is the one `miml_leak_guard.py build` wrote in the private store.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import sys
from pathlib import Path

MARKER = re.compile(r"^\s*((CIVIL|CRIMINAL) APPELLATE|ORIGINAL) JURISDICTION")
FALLBACK = re.compile(r"The Judgment of the Court was delivered by")


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def placeholder(p: Path, roots: dict[str, Path]) -> str:
    for name, r in roots.items():
        try:
            return f"<{name}>/" + p.resolve().relative_to(r.resolve()).as_posix()
        except ValueError:
            continue
    return p.name


def prepare(a) -> int:
    out = Path(a.out_public)
    out.mkdir(parents=True, exist_ok=True)
    log = {}
    with open(a.request_log, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r.get("sha256") and r.get("mode") not in ("robots", "index"):
                log[r["sha256"]] = r
    roots = {"ACQ": Path(a.acquired_text).parent, "PUBLIC_SET": out, **{f"HELD{i}": Path(h).parent for i, h in enumerate(a.held)}}
    rows, excluded = [], []
    for p in sorted(Path(a.acquired_text).glob("*.txt")):
        raw = p.read_bytes()
        lines = raw.decode("utf-8", errors="replace").splitlines(keepends=True)
        cut = next((i for i, l in enumerate(lines) if MARKER.search(l)), None)
        how = "jurisdiction_line"
        if cut is None:
            cut, how = next((i for i, l in enumerate(lines) if FALLBACK.search(l)), None), "delivered_by_line"
        pdf_sha = p.stem
        if cut is None:
            excluded.append({"source": p.name, "reason": "no court-text marker; excluded, not guessed"})
            continue
        body = "".join(lines[cut:]).encode("utf-8")
        dst = out / "acquired_bodies" / f"{pdf_sha}.body.txt"
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(body)
        lg = log.get(pdf_sha, {})
        rows.append({"class": "JUDGMENT_SC_SCR_REPRODUCTION_BODY", "path": placeholder(dst, roots), "sha256": sha(body), "bytes": len(body),
                     "provenance": json.dumps({"source_pdf_sha256": pdf_sha, "pdf_in_request_log": bool(lg), "url": lg.get("url"),
                                               "retrieved_utc": lg.get("utc_time"), "text_tool": "pdftotext (research side)",
                                               "text_sha256": sha(raw), "cut": how, "cut_line": cut + 1,
                                               "headnote_lines_excluded": cut}, sort_keys=True)})
    for spec in a.held_pdf:
        # held primary-source PDF whose own text layer is public wording (e.g. the 1954 Gazette facsimile of the Army
        # Rules with its appendix forms; scanned, with an OCR text layer). Only the existing layer is read: no new OCR.
        path, cls, prov = spec.split("|", 2)
        import pymupdf  # noqa: E402  (research-side runtime; never used by the importer)
        b = Path(path).read_bytes()
        doc = pymupdf.open(stream=b, filetype="pdf")
        pages = [f"\f[page {k}]\n" + pg.get_text() for k, pg in enumerate(doc, 1)]
        text = "".join(pages).encode("utf-8")
        dst = out / "held_pdf_text" / f"{sha(b)}.txt"
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(text)
        empty = sum(1 for p in pages if len(p.split()) <= 3)
        rows.append({"class": cls, "path": placeholder(dst, roots), "sha256": sha(text), "bytes": len(text),
                     "provenance": json.dumps({"source_pdf_sha256": sha(b), "pages": len(pages), "pages_without_text_layer": empty,
                                               "text": "existing PDF text layer via PyMuPDF get_text (no new OCR)",
                                               **json.loads(prov)}, sort_keys=True)})
    # Restricted material is NOT public wording (correction 2026-12-09): any held file matching the committed
    # restricted-material register (by sha256, corpus path or doc_id) is excluded from the public set and is not named in
    # the manifest; only a count is recorded. Public held files are copied to <out>/held_filtered/<dir>/ and the index
    # builders must be pointed at those copies, never at the raw held folders.
    reg = None
    if a.held:
        if not a.restricted_register:
            raise SystemExit("--held needs --restricted-register (restricted material must be excluded from the public set)")
        sys.path.insert(0, str(Path(a.restricted_register).resolve().parents[1] / "app" / "contract"))
        from mimamsa_contract.restricted import register_from_bytes  # noqa: E402
        reg = register_from_bytes(Path(a.restricted_register).read_bytes())
    restricted_excluded = 0
    for i, h in enumerate(a.held):
        hdir = Path(h)
        for p in sorted(hdir.rglob("*")):
            if p.is_file():
                b = p.read_bytes()
                rel = p.relative_to(hdir)
                doc_id = rel.parts[0] if len(rel.parts) > 1 else p.stem
                corpus_path = f"data/{hdir.name}/{rel.as_posix()}"
                if (reg.match(sha256=sha(b)) or reg.match(doc_id=doc_id) or reg.match(path=corpus_path)
                        or reg.match(doc_id=doc_id.split("#")[0])):
                    restricted_excluded += 1
                    continue
                dst = out / "held_filtered" / hdir.name / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(b)
                rows.append({"class": f"HELD_CORPUS_{hdir.name.upper()}", "path": placeholder(dst, roots), "sha256": sha(b), "bytes": len(b),
                             "provenance": json.dumps({"hf_repo": "hariomahlawat/mimamsa-corpus", "hf_revision": a.held_revision,
                                                       "corpus_path": corpus_path}, sort_keys=True)})
    if a.held:
        excluded.append({"source": "held corpus", "reason": "restricted-material register match; excluded, not named",
                         "count": restricted_excluded,
                         "register_sha256": sha(Path(a.restricted_register).read_bytes())})
    if reg is not None:
        bad = [r["class"] for r in rows if reg.match(sha256=r["sha256"])]
        if bad:
            raise SystemExit(f"restricted material in the public set ({len(bad)} rows); refusing to write the manifest")
    Path(a.manifest).parent.mkdir(parents=True, exist_ok=True)
    with open(a.manifest, "w", encoding="utf-8", newline="\n") as f:
        w = csv.DictWriter(f, fieldnames=["class", "path", "sha256", "bytes", "provenance"], delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    by = {}
    for r in rows:
        by[r["class"]] = by.get(r["class"], 0) + 1
    print(json.dumps({"inputs": len(rows), "by_class": by, "excluded": excluded}, sort_keys=True))
    return 0


def scan(a) -> int:
    sys.path.insert(0, str(Path(a.tools)))
    import miml_leak_guard as G   # noqa: E402
    import miml_store as S        # noqa: E402
    root = Path(os.environ[S.STORE_ENV])
    fp_path = root / "fingerprints.json"
    fps, key, n = G.load_fingerprints(fp_path)
    repo = Path(a.repo)
    findings, files = [], 0
    for p in G.tracked_files(repo):
        if not p.is_file() or p.stat().st_size > G.MAX_SCAN_BYTES:
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        files += 1
        rel = p.relative_to(repo).as_posix()
        for f in G.fingerprint_findings(rel, text, fps, key, n, limit=10 ** 9):
            findings.append({"path": f.path, "line": f.line, "detail": f.detail})
    with open(a.out_findings, "w", encoding="utf-8", newline="\n") as f:
        for x in findings:
            f.write(json.dumps(x, sort_keys=True) + "\n")
    per = {}
    for x in findings:
        per[x["path"]] = per.get(x["path"], 0) + 1
    summary = {"record_kind": "v3_streamA_miml_fingerprint_rescan", "repo_head": a.repo_head, "files_scanned": files,
               "findings": len(findings), "files_with_findings": len(per), "n": n, "fingerprints": len(fps),
               "fingerprints_file_sha256": sha(fp_path.read_bytes()), "per_file": dict(sorted(per.items()))}
    Path(a.out_summary).write_text(json.dumps(summary, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: summary[k] for k in ("files_scanned", "findings", "files_with_findings", "fingerprints")}))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--acquired-text", required=True)
    p.add_argument("--request-log", required=True)
    p.add_argument("--out-public", required=True)
    p.add_argument("--manifest", required=True)
    p.add_argument("--held", action="append", default=[])
    p.add_argument("--held-pdf", action="append", default=[], help="PATH|CLASS|provenance JSON (repeatable)")
    p.add_argument("--held-revision", default="f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9")
    p.add_argument("--restricted-register", help="<REPO>/config/restricted_material.json (required with --held)")
    s = sub.add_parser("scan")
    s.add_argument("--repo", required=True)
    s.add_argument("--repo-head", required=True)
    s.add_argument("--tools", required=True)
    s.add_argument("--out-findings", required=True)
    s.add_argument("--out-summary", required=True)
    a = ap.parse_args()
    return prepare(a) if a.cmd == "prepare" else scan(a)


if __name__ == "__main__":
    raise SystemExit(main())
