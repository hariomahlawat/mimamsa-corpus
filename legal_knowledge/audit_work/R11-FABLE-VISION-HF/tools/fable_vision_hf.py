"""Preserve Fable's 18 Dec vision-transcription working archives (set a, set b = later superset) on the private HF dataset, additively.

    stage    rebuild a deterministic filtered archive from Fable's preserved zip; write INNER_MANIFEST.csv,
             HELD.csv and HF_STAGED_MANIFEST.csv (no network)
    --check  rebuild in memory and compare with the committed manifests (no network)
    upload   one additive HF commit, parent_commit pinned to the live head; refuses existing paths
    verify   re-download every staged path at the new commit into a fresh dir; SHA-256 + tree diff vs parent

Source archives: <DATA>/fable-preserved/<dir>/fable_vision_transcription_work.zip (SETS; sha256 as in Fable's
ARCHIVE.sha256). Select with FABLE_VISION_SET=a|b (default a). Records for set b go in the b/ subfolder.

Held back from sets a-e (recorded in HELD.csv; owner decision PD-HF-01): the owner-supplied typed Regulations for the
Army copy and the files that carry its wording. Set g releases exactly those held files, unchanged, to their own HF
folder after the owner approved PD-HF-01 on 18 Dec 2026 ("Upload the typed Regulations for the Army, Volume 1, and its
associated transcriptions to the existing private Hugging Face dataset, subject to confirmation that the documents are
unrestricted"). The originals stay in local custody.
"""
from __future__ import annotations

import csv
import hashlib
import io
import os
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SETS = {  # set -> (preserved archive dir, archive sha256, HF folder suffix, records subfolder)
    "a": ("vision-2026-12-18", "788224f21dcd92fcd81d1fe43c58756726f66e8d9434e3b1663c881cd6c372cf", "2026-12-18", ""),
    "b": ("vision-2026-12-18b", "4b4cdc50529b2af11c164d7169fc497d8920c02dbfac8de5dc91b5924b0651c4", "2026-12-18b", "b"),
    "g": ("vision-2026-12-18", "788224f21dcd92fcd81d1fe43c58756726f66e8d9434e3b1663c881cd6c372cf", "2026-12-18-regs-army-vol1", "g"),
    "e": ("vision-2026-12-18c", "d3e0afb1988ea6943f619ab67cdefd997a3c9c3d70246abeafb2d28a9b2b27de", "2026-12-18c", "e"),
    # set h: Astra's returned Batch 001 source review (owner-run ChatGPT), preserved unchanged (Fable request 18 Dec)
    "h": ("astra_b001_source_review", "04b14b14840d52c20a80ae3d049d6ea442524dfd8a49da15468171103ae0ba56", "", "astra-b001"),
    # set i: the owner's review of the 46 Army Rules reconciliation rows, preserved unchanged (Fable request 18 Dec)
    "i": ("army_rules_46_review", "a437f4fc08043b71551f905f001019ac13b6c09e3e2d78375e84ee2a2fa61ba1", "", "army-rules-46-review"),
}
ZIP_SETS = {"h", "i"}   # sets that preserve a returned ZIP unchanged, with a member manifest
SET = os.environ.get("FABLE_VISION_SET", "a")
_DIR, SRC_SHA, _SUFFIX, _SUB = SETS[SET]
OUT = HERE.parent / _SUB if _SUB else HERE.parent
REPO = HERE.parents[3]
HF_REPO = "hariomahlawat/mimamsa-corpus"
SRC = Path(f"E:/Mimamsa-Data/fable-preserved/{_DIR}/fable_vision_transcription_work.zip")
STAGE = Path(os.environ.get("FABLE_VISION_STAGE", "C:/Mimamsa-Scratch/fable-vision-hf-stage"))
PREFIX = f"derived/fable-vision-transcriptions/{_SUFFIX}/"
if SET == "h":
    SRC = Path("E:/Mimamsa-Data/verification/astra_b001_source_review/original/MIMAMSA_Astra_B001_Source_Review.zip")
    PREFIX = "verification/astra/batch_001_source_review/"
if SET == "i":
    SRC = Path("E:/Mimamsa-Data/verification/army_rules_46_review/original/MIMAMSA_Army_Rules_46_Review.zip")
    PREFIX = "verification/astra/batch_001_owner_review_army_rules_46/"
HELD = {
    "ocrx/src/regulations-army-1987-vol-1.pdf": "owner-supplied typed Regulations for the Army (local custody; not on HF)",
    "ocrx/prod/V/opcal_nd_r049.txt": "transcription of a Regulations for the Army page",
    "ocrx/prod/V/opcal_nd_r071.txt": "transcription of a Regulations for the Army page",
    "ocrx/prod/notes/opcal.md": "notes quoting Regulations for the Army wording",
}
FIXED_TIME = (2026, 12, 18, 0, 0, 0)
README = f"""# {PREFIX}

Working archive of the Fable session's development-time vision transcriptions (18 Dec 2026): OCR-comparison
transcriptions (ocrx), Army Rules 1954 Gazette examination (arq), grading by arm (grade_y) and the 2023
Entitlement Rules working copy (acq4, official copy from desw.gov.in retrieved 2026-12-16).

- Status: development research material. Not source authentication, not legal validation, not an AUTH-LEDGER
  transaction. Candidate transcriptions are PROPOSED until reviewed; they do not change any corpus text.
- work.zip is rebuilt deterministically from Fable's preserved archive (sha256 {SRC_SHA}) with
  {len(HELD)} files held back under local custody (listed in HELD.csv in GitHub). INNER_MANIFEST.csv lists every
  member with its SHA-256.
- Tool and records: GitHub legal_knowledge/audit_work/R11-FABLE-VISION-HF/.
""" + ("""- Set b is a later superset of set a (2026-12-18/, unchanged): adds the kd/hph judgment batches, Gazette page
  classifications, the Batch 001 builder and the 2008 Entitlement Rules working copy (desw.gov.in).
""" if SET == "b" else """- Archive c (set e) is a cumulative superset of 2026-12-18/ and 2026-12-18b/ (both unchanged): all 1,566 scanned
  judgment pages (k000-k194), 222 P&H first and last pages (h-prefix), their notes and batch lists, the P&H source PDFs
  and the batch builders.
""" if SET == "e" else "")
if SET == "g":
    README = f"""# {PREFIX}

The owner-supplied typed Regulations for the Army, 1987, Volume 1 (PDF, 154 pages) and the Fable session's
transcriptions and notes of its pages, released from local custody after owner decision PD-HF-01 (18 Dec 2026).

- Files are byte-for-byte the members held back from the 2026-12-18 archive (sha256 {SRC_SHA}), at their archive
  paths. The PDF has the same bytes as the owner's copy in local custody.
- Restriction check before upload: no classification marking on the document; the words "restricted", "secret" and
  "confidential" occur only in regulation text (e.g. "Annual Confidential Reports"); not in the restricted-material
  register. The owner designated the two typed DSR volumes authoritative (16 Dec 2026).
- Status: development research material. Not source authentication, not legal validation, not an AUTH-LEDGER
  transaction. Transcriptions are PROPOSED until reviewed and change no corpus text.
- Records: GitHub legal_knowledge/audit_work/R11-FABLE-VISION-HF/g/ (paths and hashes only; no wording).
"""

if SET == "h":
    README = f"""# {PREFIX}

Astra's returned review of Verification Batch 001 (Astra: OpenAI ChatGPT run by the owner in the owner's own
environment), preserved byte for byte as received: {SRC.name} (sha256 {SRC_SHA}).

- Contents (INNER_MANIFEST.csv lists every member with its SHA-256): 174 page-image crops of the Entitlement Rules
  2008 and 2023, the typed Army Rules 1954 copy and the S.R.O. 484 of 1954 Gazette, all public sources already held in
  this dataset; stage1.jsonl (138 findings, all UNRESOLVED), mapping.csv, pairs.csv, index.html, SHA256SUMS.txt.
- Check before upload: no Manual of Military Law wording, no classification marking ("secret" occurs only in
  "Secretary"), no restricted-register document.
- Status: an AI reviewer's findings. Not source authentication, not legal validation, not human review, not an
  AUTH-LEDGER transaction; no corpus text is changed by it. Reconciliation: GitHub
  legal_knowledge/audit_work/V3-FABLE/M_manual/r11/records/ARMY_RULES_ASTRA_B001_RECONCILIATION_2026-12-18.md.
- Records: GitHub legal_knowledge/audit_work/R11-FABLE-VISION-HF/astra-b001/.
"""
if SET == "i":
    README = f"""# {PREFIX}

The owner's review of the 46 Army Rules 1954 rows reconciled from Astra Batch 001 (typed copy against the S.R.O. 484
of 1954 Gazette), preserved byte for byte as received: {SRC.name} (sha256 {SRC_SHA}).

- Contents (INNER_MANIFEST.csv lists every member with its SHA-256): 46 page-image crops of the typed Army Rules 1954
  copy and the 1954 Gazette (public sources held in this dataset); decisions.jsonl and decisions.csv (one owner
  decision per row, with links to public official sources); index.html (no scripts).
- Check before upload: no Manual of Military Law wording, no classification marking, no restricted-register document.
- Status: the owner's review decisions on display treatment. Not source authentication, not legal validation by a
  Legal Reviewer, not an AUTH-LEDGER transaction; no corpus text is changed by it. Reconciliation: GitHub
  legal_knowledge/audit_work/V3-FABLE/M_manual/r11/records/ (Fable, commit 8986d10b).
- Records: GitHub legal_knowledge/audit_work/R11-FABLE-VISION-HF/army-rules-46-review/.
"""


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def csv_text(rows, fields) -> str:
    s = io.StringIO()
    w = csv.DictWriter(s, fieldnames=fields, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return s.getvalue()


def read_csv(p: Path):
    return list(csv.DictReader(p.open(encoding="utf-8")))


def build():
    raw = SRC.read_bytes()
    if sha(raw) != SRC_SHA:
        sys.exit(f"source archive sha mismatch: {SRC}")
    OUT.mkdir(parents=True, exist_ok=True)
    zin = zipfile.ZipFile(io.BytesIO(raw))
    if SET in ZIP_SETS:  # the returned ZIP unchanged, with a member manifest
        inner = [{"path": i.filename, "bytes": i.file_size, "sha256": sha(zin.read(i.filename))}
                 for i in sorted(zin.infolist(), key=lambda i: i.filename) if not i.filename.endswith("/")]
        inner_csv = csv_text(inner, ["path", "bytes", "sha256"]).encode()
        files = {PREFIX + SRC.name: raw, PREFIX + "INNER_MANIFEST.csv": inner_csv, PREFIX + "README.md": README.encode()}
        files[PREFIX + "SHA256SUMS"] = "".join(f"{sha(b)}  {p[len(PREFIX):]}\n" for p, b in sorted(files.items())).encode()
        return files, inner_csv, []
    members = sorted(n for n in zin.namelist() if not n.endswith("/"))
    missing = sorted(set(HELD) - set(members))
    if missing:
        sys.exit(f"held paths not in archive: {missing}")
    if SET == "g":  # release exactly the held members, unchanged
        files = {PREFIX + n: zin.read(n) for n in sorted(HELD)}
        inner = [{"path": n, "bytes": len(zin.read(n)), "sha256": sha(zin.read(n))} for n in sorted(HELD)]
        inner_csv = csv_text(inner, ["path", "bytes", "sha256"]).encode()
        files[PREFIX + "INNER_MANIFEST.csv"] = inner_csv
        files[PREFIX + "README.md"] = README.encode()
        files[PREFIX + "SHA256SUMS"] = "".join(f"{sha(b)}  {p[len(PREFIX):]}\n" for p, b in sorted(files.items())).encode()
        return files, inner_csv, []
    buf = io.BytesIO()
    inner, held = [], []
    with zipfile.ZipFile(buf, "w") as zout:
        for n in members:
            b = zin.read(n)
            if n in HELD:
                held.append({"path": n, "bytes": len(b), "sha256": sha(b), "reason": HELD[n]})
                continue
            zi = zipfile.ZipInfo(n, FIXED_TIME)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            zout.writestr(zi, b, compresslevel=6)
            inner.append({"path": n, "bytes": len(b), "sha256": sha(b)})
    inner_csv = csv_text(inner, ["path", "bytes", "sha256"]).encode()
    files = {PREFIX + "work.zip": buf.getvalue(), PREFIX + "INNER_MANIFEST.csv": inner_csv,
             PREFIX + "README.md": README.encode()}
    sums = "".join(f"{sha(b)}  {p[len(PREFIX):]}\n" for p, b in sorted(files.items())).encode()
    files[PREFIX + "SHA256SUMS"] = sums
    return files, inner_csv, held


def stage():
    files, inner_csv, held = build()
    rows = []
    for p, b in sorted(files.items()):
        f = STAGE / p
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b)
        rows.append({"hf_path": p, "bytes": len(b), "sha256": sha(b)})
    (OUT / "INNER_MANIFEST.csv").write_bytes(inner_csv)
    if held:   # set g holds nothing back: no header-only CSV (audit CSVs must carry data rows)
        (OUT / "HELD.csv").write_text(csv_text(held, ["path", "bytes", "sha256", "reason"]), encoding="utf-8")
    (OUT / "HF_STAGED_MANIFEST.csv").write_text(csv_text(rows, ["hf_path", "bytes", "sha256"]), encoding="utf-8")
    print("staged", len(rows), "members", inner_csv.count(b"\n") - 1, "held", len(held))


def check() -> int:
    files, inner_csv, held = build()
    staged = {r["hf_path"]: r for r in read_csv(OUT / "HF_STAGED_MANIFEST.csv")}
    ok = staged.keys() == files.keys() and all(staged[p]["sha256"] == sha(b) for p, b in files.items())
    ok &= (OUT / "INNER_MANIFEST.csv").read_bytes().replace(b"\r\n", b"\n") == inner_csv  # git may check out CRLF
    ok &= (len(read_csv(OUT / "HELD.csv")) == len(held)) if held else not (OUT / "HELD.csv").exists()
    print(("OK  " if ok else "DIFF"), "staged files rebuild byte for byte")
    bad = not ok
    if (OUT / "HF_VERIFICATION.csv").exists():
        ver = {r["hf_path"]: r for r in read_csv(OUT / "HF_VERIFICATION.csv")}
        v = all(ver.get(p, {}).get("downloaded_sha256") == r["sha256"] and ver[p]["result"] == "MATCH"
                for p, r in staged.items()) and ver["<tree-diff vs parent>"]["result"] == "ONLY_STAGED_PATHS_ADDED_NONE_REMOVED"
        print(("OK  " if v else "FAIL"), "HF_VERIFICATION.csv vs staged manifest")
        bad |= not v
    return int(bad)


def upload():
    from huggingface_hub import CommitOperationAdd, HfApi
    sys.path.insert(0, str(REPO / "scripts"))
    from hf_protect import assert_additive
    if (OUT / "HF_COMMITS.csv").exists():
        sys.exit("commit already recorded")
    rows = read_csv(OUT / "HF_STAGED_MANIFEST.csv")
    local = [(STAGE / r["hf_path"], r["hf_path"]) for r in rows]
    for (lp, _), r in zip(local, rows):
        if sha(lp.read_bytes()) != r["sha256"]:
            sys.exit(f"staged file changed: {lp}")
    a = HfApi()
    head = a.dataset_info(HF_REPO).sha
    existing = set(a.list_repo_files(HF_REPO, repo_type="dataset", revision=head))
    clash = [r["hf_path"] for r in rows if r["hf_path"] in existing]
    if clash:
        sys.exit(f"refusing: {len(clash)} target paths exist at {head}: {clash[:5]}")
    assert_additive(a, HF_REPO, local, revision=head)
    ops = [CommitOperationAdd(path_in_repo=rp, path_or_fileobj=str(lp)) for lp, rp in local]
    msg = f"R1.1: preserve Fable vision-transcription working archive ({_SUFFIX})"
    desc = (f"Additive only: new path {PREFIX}; nothing overwritten or deleted. {len(HELD)} files held back under local "
            "custody (set g releases them: owner decision PD-HF-01). Records: GitHub legal_knowledge/audit_work/R11-FABLE-VISION-HF/.")
    if SET == "h":
        msg = "R1.1: preserve Astra's Batch 001 source review unchanged"
        desc = (f"Additive only: new path {PREFIX}; nothing overwritten or deleted. AI review findings, not authentication "
                "or legal validation. Records: GitHub legal_knowledge/audit_work/R11-FABLE-VISION-HF/astra-b001/.")
    if SET == "i":
        msg = "R1.1: preserve the owner's 46-row Army Rules review unchanged"
        desc = (f"Additive only: new path {PREFIX}; nothing overwritten or deleted. Owner display-treatment decisions, not "
                "authentication or legal validation. Records: GitHub legal_knowledge/audit_work/R11-FABLE-VISION-HF/army-rules-46-review/.")
    info = a.create_commit(HF_REPO, operations=ops, commit_message=msg, commit_description=desc,
                           repo_type="dataset", parent_commit=head)
    rec = [{"label": f"R11-FABLE-VISION-HF-{SET}", "hf_commit": info.oid, "parent_commit": head, "files_added": len(ops),
            "bytes_added": sum(int(r["bytes"]) for r in rows), "message": msg}]
    (OUT / "HF_COMMITS.csv").write_text(csv_text(rec, list(rec[0].keys())), encoding="utf-8")
    print(info.oid, "parent", head)


def verify():
    from huggingface_hub import HfApi, hf_hub_download
    c = read_csv(OUT / "HF_COMMITS.csv")[0]
    rows = read_csv(OUT / "HF_STAGED_MANIFEST.csv")
    a = HfApi()
    tmp = Path(tempfile.mkdtemp(prefix="verify_fvh_", dir=str(STAGE.parent)))
    res = []
    for r in rows:
        f = Path(hf_hub_download(HF_REPO, r["hf_path"], repo_type="dataset", revision=c["hf_commit"], local_dir=str(tmp)))
        got = sha(f.read_bytes())
        res.append({"hf_commit": c["hf_commit"], "hf_path": r["hf_path"], "expected_sha256": r["sha256"],
                    "downloaded_sha256": got, "bytes": f.stat().st_size,
                    "result": "MATCH" if got == r["sha256"] and f.stat().st_size == int(r["bytes"]) else "MISMATCH"})
    now = set(a.list_repo_files(HF_REPO, repo_type="dataset", revision=c["hf_commit"]))
    before = set(a.list_repo_files(HF_REPO, repo_type="dataset", revision=c["parent_commit"]))
    added, removed = now - before, before - now
    staged = {r["hf_path"] for r in rows}
    res.append({"hf_commit": c["hf_commit"], "hf_path": "<tree-diff vs parent>", "expected_sha256": "",
                "downloaded_sha256": "", "bytes": len(added),
                "result": "ONLY_STAGED_PATHS_ADDED_NONE_REMOVED" if added == staged and not removed
                else f"UNEXPECTED added={len(added)} removed={len(removed)}"})
    (OUT / "HF_VERIFICATION.csv").write_text(csv_text(res, list(res[0].keys())), encoding="utf-8")
    bad = [r for r in res if r["result"] not in ("MATCH", "ONLY_STAGED_PATHS_ADDED_NONE_REMOVED")]
    print("verified", len(res), "problems", len(bad), "tmp", tmp)
    return 1 if bad else 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "--check"
    if cmd == "--check":
        sys.exit(check())
    sys.exit({"stage": stage, "upload": upload, "verify": verify}[cmd]())
