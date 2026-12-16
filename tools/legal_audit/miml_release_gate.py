#!/usr/bin/env python3
"""MIML release gate (V3A-05): the strict manual-disclosure check every release/bundle path must pass.

Runs BOTH private detectors over a tree (a release bundle, an export, a log folder), after verifying each against
its private manifest and the committed pin (``miml_index_pin.verify``):

* the 9-word disclosure index: a run of ``fail_at`` (40) words or more FAILS; shorter runs are reported under
  ``diagnostic`` only;
* the 12-word residue fingerprints: ANY residue fingerprint FAILS (the owner decision of 2026-12-08: the 40-word
  gate is not a substitute for the 12-word residue);
* the structural and manual file-hash checks of the leak guard.

Archive members and SQLite text values are scanned (``miml_surfaces``). R2-P4 (owner decision 2026-12-10): every PDF
(tree file, archive member, or file embedded in / attached to a PDF) has its text layer, annotation and form text,
metadata and embedded files extracted with the accepted MuPDF runtime (``ACCEPTED_MUPDF``) in worker processes with a
per-file wall-clock and memory limit, and scanned with exactly the same checks and thresholds as text units (unit ids
``<path>#p<N>``, ``<path>#p<N>!annot``, ``<path>#meta``, ``<path>!embedded[<i>]``). A PDF that cannot be extracted
(unopenable, password-encrypted, repaired, page error, timeout, memory limit, other runtime) is a recorded failure
that makes the gate UNVERIFIED; there is no exemption list. Pages without a text layer are counted, not OCRed. Other
binary units are counted under ``unscanned`` (and ``binary_types``) by extension. No allow-region, no diagnostic
mode: the gate is PASS or it raises. Spec: legal_knowledge/audit_work/V3-STREAM-A/V3A_FIXES/R2_P4_GATE_PDF_SCAN.md.

Gate 3 (R2 pre-check diagnosis, 2026-12-10): lone UTF-16 surrogates in extracted PDF text (PyMuPDF surrogate-escapes
bytes MuPDF emits that are not valid UTF-8, e.g. ``C0 80`` for a NUL inside a UTF-16 metadata string) are replaced by
U+FFFD before scanning (the ``errors="replace"`` convention of text units); the tokenisers treat both as word
separators, so findings equal those of the raw text. Counted in ``pdf.lone_surrogates_replaced`` with the affected
units in ``pdf.lone_surrogate_units``. Any other exception inside the scan is a fail-closed refusal (UNVERIFIED, or
FAIL when findings exist) with ``internal_error`` {type, phase, file} recorded, never an uncaught crash.

Gate 4 (owner approval 2026-12-10): a unit with malformed characters -- a PDF stream containing lone surrogates or
U+FFFD, or a text unit that is not valid UTF-8 or contains U+FFFD -- is scanned in TWO representations, malformed
characters replaced by U+FFFD (exactly gate 3) and malformed characters (lone surrogates, invalid UTF-8 bytes, U+FFFD)
deleted (a word split by one is rejoined); every check (12-word residue, 9-word
index, structural, manual file hash) runs on both and the findings are the union, de-duplicated on (path, line,
check, detail), each recording ``representations``. Public-source subtraction is unchanged: it is built into both
private artifacts per token window, so a window is a finding in either form only if it is a manual window that is
in no public text. Units without malformed characters are scanned once, exactly as gate 3. Counters: ``malformed_text``.
Spec: legal_knowledge/audit_work/V3-STREAM-A/V3A_FIXES/R2_PRECHECK_DIAGNOSIS.md.

Gate 5 (Codex review C2, C3; 2026-12-10). C2, required coverage: the report carries a ``coverage`` block (files
discovered, units scanned, PDF units classified and extracted, required surfaces not scanned with a reason each,
non-text binaries accounted by type, informational gaps). REQUIRED surfaces are the scan root itself, every file,
every container (ZIP, TAR, gzip, bzip2, xz) and SQLite database with all its members/tables, every PDF, and every
text unit. A missing, non-directory or empty scan root, an unreadable file, a container or database that is damaged,
truncated, encrypted, over-size or beyond the traversal limit, a non-container text file over the size limit, or a PDF
extraction failure is a required gap and makes the gate UNVERIFIED (FAIL still takes precedence); it is never only
counted under ``unscanned``. Binary non-container, non-PDF units (images, fonts, weights) are not text surfaces: they
are hash-checked and accounted by type as before. C3, finding-level union: the 9-word result of each representation
of a twice-scanned unit is kept as its own finding; identical results (same path, run length and run hashes) are
merged with both representations, distinct ones stay separate, each tagged with the form that produced it.
Spec: legal_knowledge/audit_work/V3-STREAM-A/V3A_FIXES/R2_GATE5_COVERAGE_AND_UNION.md.

    python -I miml_release_gate.py --tree DIR [--root STORE] [--pin FILE] [--out REPORT.json]
                                   [--pdf-workers N] [--pdf-timeout S] [--pdf-worker-mem-mib M]

Exit 0 PASS, 1 FAIL (findings; takes precedence), 2 UNVERIFIED (store, index, manifest, pin or coverage missing or
wrong; any PDF extraction failure; or any other required surface not fully scanned). The report holds paths, unit ids, counts, run lengths and hashes only; never words.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import miml_disclosure_check as D  # noqa: E402
import miml_index_pin as P  # noqa: E402
import miml_leak_guard as G  # noqa: E402
import miml_store  # noqa: E402
import miml_surfaces  # noqa: E402

# R2-P4: PDF text layers; 3: lone surrogates, internal errors refuse; 4: two forms; 5 (Codex C2, C3): required-surface
# coverage refuses (missing root, damaged/truncated/encrypted/too-deep containers), finding-level 9-gram union
GATE_VERSION = "miml-release-gate-5"
# Gate-level required-gap reasons (in addition to miml_surfaces.REQUIRED_GAPS); every one refuses (UNVERIFIED).
GATE_REQUIRED_GAPS = frozenset({
    "missing_root", "root_not_a_directory", "empty_root",   # the scan root itself
    "unreadable_file",                                       # a file that could not be read (also NOT_SCANNED_UNREADABLE)
    "too_large_text_file",                                   # non-container, non-PDF text over MAX_MEMBER_BYTES
    "pdf_extraction_failed",                                 # every pdf.failures entry, mirrored with its reason code
})
REQUIRED_GAPS = miml_surfaces.REQUIRED_GAPS | GATE_REQUIRED_GAPS
_LONE_SURROGATE = re.compile("[\ud800-\udfff]")
_MALFORMED = re.compile("[\ud800-\udfff\ufffd]")   # gate 4: lone surrogates and U+FFFD


def _replaced(text: str) -> str:
    """Gate 3 representation: each lone surrogate becomes U+FFFD (a word separator, like errors="replace")."""
    return _LONE_SURROGATE.sub("\ufffd", text)


def _deleted(text: str) -> str:
    """Gate 4 second representation: lone surrogates and U+FFFD removed, so a word split by one is rejoined. Only the
    malformed character is removed; adjacent genuine whitespace stays, so two separate words never join."""
    return _MALFORMED.sub("", text)




class GateRefused(Exception):
    def __init__(self, code: str, message: str, report: dict):
        super().__init__(f"{code}: {message}")
        self.code, self.message, self.report = code, message, report


# ===================================================================== R2-P4: PDF text layers
# MuPDF runtime accepted for extraction: the producer-side pin (app/kbuild/mimamsa_kbuild/pdf_completeness.py
# ACCEPTED_MUPDF; a test asserts the two are equal). Another runtime: every PDF is a RUNTIME_NOT_ACCEPTED failure.
ACCEPTED_MUPDF = frozenset({("1.26.6", "1.26.11")})
PDF_WORKERS, PDF_TIMEOUT_S, PDF_WORKER_MEM_MIB = 2, 300.0, 1024
JOB_MEM_MIB, PARENT_RESERVE_MIB, MAX_PDF_WORKERS = 4096, 1024, 16
MAX_PDF_NESTING = 3                 # PDF inside PDF inside PDF ...: deeper is NESTING_TOO_DEEP
PDF_HEADER_WINDOW = 1024            # readers accept %PDF- anywhere in the first 1,024 bytes
LENIENT_NOT_OPENABLE = ("OPEN_FAILED", "NO_PAGES", "REPAIRED_XREF")
_POLL_S = 0.2


def pdf_kind(name: str, data: bytes) -> str | None:
    """'pdf', 'lenient' (non-binary text with a later %PDF- header; its bytes are scanned as text anyway) or None."""
    if name.split("!")[-1].lower().endswith(".pdf") or data[:PDF_HEADER_WINDOW].lstrip(b" \t\r\n\x0c").startswith(b"%PDF-"):
        return "pdf"
    if b"%PDF-" in data[:PDF_HEADER_WINDOW]:
        return "pdf" if miml_surfaces.is_binary(data) else "lenient"
    return None


def _fitz():
    try:
        import pymupdf as fitz  # producer-side tool; the importer never uses PyMuPDF (AGPL)
    except ImportError:
        try:
            import fitz  # type: ignore
        except ImportError:
            return None
    return fitz


def mupdf_runtime() -> tuple[list | None, str | None]:
    """([VersionBind, VersionFitz], None) for the accepted runtime, else (runtime or None, failure code)."""
    fitz = _fitz()
    if fitz is None:
        return None, "MUPDF_NOT_AVAILABLE"
    rt = (getattr(fitz, "VersionBind", None), getattr(fitz, "VersionFitz", None))
    return list(rt), (None if rt in ACCEPTED_MUPDF else "RUNTIME_NOT_ACCEPTED")


class _PdfFail(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _clean(t: str) -> str:
    return unicodedata.normalize("NFKC", t).replace("\x00", " ")


def extract_pdf(data: bytes, max_embedded: int = miml_surfaces.MAX_MEMBER_BYTES) -> dict:
    """Text of one PDF (runs in a worker process). Segments are (unit suffix, stream, text); embedded files are
    (unit suffix, bytes). Raises _PdfFail with a reason code; never returns partial text silently."""
    fitz = _fitz()
    if fitz is None:
        raise _PdfFail("MUPDF_NOT_AVAILABLE")
    if (getattr(fitz, "VersionBind", None), getattr(fitz, "VersionFitz", None)) not in ACCEPTED_MUPDF:
        raise _PdfFail("RUNTIME_NOT_ACCEPTED")
    try:
        fitz.TOOLS.mupdf_display_errors(False)
        fitz.TOOLS.mupdf_display_warnings(False)
    except Exception:  # noqa: BLE001 - display switches are cosmetic
        pass
    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception:  # noqa: BLE001
        raise _PdfFail("OPEN_FAILED") from None
    try:
        if doc.needs_pass:
            raise _PdfFail("ENCRYPTED_NEEDS_PASSWORD")
        if doc.is_repaired:
            raise _PdfFail("REPAIRED_XREF")
        if doc.page_count < 1:
            raise _PdfFail("NO_PAGES")
        out = {"pages": doc.page_count, "segments": [], "embedded": [], "no_text_pages": 0, "no_text_pages_with_images": 0,
               "encrypted_open_without_password": bool((doc.metadata or {}).get("encryption"))}
        # MediaBox clipping OFF and an infinite clip: get_text otherwise drops text placed outside the page (a
        # PyMuPDF default); ligatures are expanded (no TEXT_PRESERVE_LIGATURES)
        flags, everywhere = fitz.TEXT_PRESERVE_WHITESPACE, fitz.INFINITE_RECT()
        for i in range(doc.page_count):
            n = i + 1
            try:
                page = doc.load_page(i)
                for x in page.get_contents():
                    if doc.xref_stream(x) is None:
                        raise _PdfFail("PAGE_CONTENT_UNREADABLE")
                text = _clean(page.get_text("text", flags=flags, clip=everywhere))
                images = bool(page.get_images())
            except _PdfFail:
                raise
            except Exception:  # noqa: BLE001
                raise _PdfFail("PAGE_LOAD_ERROR") from None
            if text.strip():
                out["segments"].append((f"#p{n}", "text", text))
            else:
                out["no_text_pages"] += 1
                out["no_text_pages_with_images"] += images
            parts: list[str] = []
            try:
                for j, a in enumerate(page.annots() or ()):
                    info = a.info or {}
                    parts += [info.get(k) or "" for k in ("title", "subject", "content")]
                    if a.type[0] == fitz.PDF_ANNOT_FILE_ATTACHMENT:
                        fi = a.file_info or {}
                        if max(fi.get("size") or 0, fi.get("length") or 0) > max_embedded:
                            raise _PdfFail("EMBEDDED_TOO_LARGE")
                        parts.append(fi.get("description") or "")
                        out["embedded"].append((f"#p{n}!attachment[{j}]", a.get_file()))
                for w in page.widgets() or ():
                    parts += [str(w.field_value or ""), w.field_label or "", " ".join(str(c) for c in (w.choice_values or []))]
            except _PdfFail:
                raise
            except Exception:  # noqa: BLE001
                raise _PdfFail("ANNOTATION_EXTRACT_ERROR") from None
            at = _clean("\n".join(x for x in parts if x))
            if at.strip():
                out["segments"].append((f"#p{n}!annot", "annot", at))
        meta: list[str] = []
        try:
            meta += [str(v) for k, v in sorted((doc.metadata or {}).items()) if v and k not in ("format", "encryption")]
            meta.append(doc.get_xml_metadata() or "")
            meta += [str(t[1]) for t in doc.get_toc(simple=True)]
            for k in range(doc.embfile_count()):
                info = doc.embfile_info(k)
                if max(info.get("size") or 0, info.get("length") or 0) > max_embedded:
                    raise _PdfFail("EMBEDDED_TOO_LARGE")
                meta.append(info.get("description") or "")
                out["embedded"].append((f"!embedded[{k}]", doc.embfile_get(k)))
        except _PdfFail:
            raise
        except Exception:  # noqa: BLE001
            raise _PdfFail("EMBEDDED_EXTRACT_ERROR") from None
        mt = _clean("\n".join(x for x in meta if x))
        if mt.strip():
            out["segments"].append(("#meta", "meta", mt))
        if doc.is_repaired:                                   # repair can be triggered lazily by a page load
            raise _PdfFail("REPAIRED_XREF")
        return out
    finally:
        doc.close()


def _peak_rss() -> int | None:
    try:
        import psutil
        mi = psutil.Process().memory_info()
        return int(getattr(mi, "peak_wset", 0) or mi.rss)
    except Exception:  # noqa: BLE001
        return None


def _pdf_worker(conn) -> None:
    """Worker process loop: (job id, path or None, bytes or None) -> (job id, result or {"failure": code})."""
    while True:
        try:
            msg = conn.recv()
        except (EOFError, OSError):
            return
        if msg is None:
            return
        jid, path, data = msg
        sha = None
        try:
            if data is None:
                data = Path(path).read_bytes()
            sha = hashlib.sha256(data).hexdigest()
            res = extract_pdf(data)
        except _PdfFail as exc:
            res = {"failure": exc.code}
        except MemoryError:
            res = {"failure": "MEMORY_LIMIT"}
        except OSError:
            res = {"failure": "UNREADABLE"}
        except Exception:  # noqa: BLE001
            res = {"failure": "EXTRACT_ERROR"}
        res["sha256"], res["peak_rss"] = sha, _peak_rss()
        data = None
        conn.send((jid, res))


class _PdfPool:
    """Spawned worker processes; one job per worker at a time, each with a wall-clock limit and a sampled RSS limit.
    A worker over a limit is killed and replaced; its job becomes a failure (TIMEOUT / MEMORY_LIMIT / WORKER_CRASHED)."""

    def __init__(self, workers: int, timeout_s: float, mem_mib: int, on_done):
        import collections
        import multiprocessing
        import psutil  # pinned in requirements.txt; its absence is RESOURCE_GUARD_UNAVAILABLE (caller)
        self.psutil, self.ctx = psutil, multiprocessing.get_context("spawn")
        self.slots: list[dict | None] = [None] * workers
        self.pending = collections.deque()
        self.timeout_s, self.limit, self.on_done = timeout_s, mem_mib * 1024 * 1024, on_done
        self.stats = {"jobs": 0, "max_job_s": 0.0, "sum_job_s": 0.0, "peak_worker_rss_bytes": 0, "workers_started": 0}
        self._next = 0

    def _spawn(self) -> dict:
        a, b = self.ctx.Pipe(duplex=True)
        proc = self.ctx.Process(target=_pdf_worker, args=(b,), daemon=True)
        proc.start()
        b.close()
        self.stats["workers_started"] += 1
        return {"proc": proc, "conn": a, "ps": self.psutil.Process(proc.pid), "job": None, "t0": 0.0}

    def add(self, job: dict) -> None:
        self.pending.append(job)

    def submit(self, job: dict) -> None:
        self.add(job)
        while len(self.pending) > 2 * len(self.slots):
            self.pump()

    def _kill(self, i: int) -> None:
        s = self.slots[i]
        self.slots[i] = None
        try:
            s["proc"].kill()
            s["proc"].join(10)
        finally:
            s["conn"].close()

    def _finish(self, s: dict, res: dict) -> None:
        job, dt = s["job"], time.monotonic() - s["t0"]
        s["job"] = None
        self.stats["jobs"] += 1
        self.stats["max_job_s"] = max(self.stats["max_job_s"], dt)
        self.stats["sum_job_s"] += dt
        if res.get("peak_rss"):
            self.stats["peak_worker_rss_bytes"] = max(self.stats["peak_worker_rss_bytes"], res["peak_rss"])
        self.on_done(job, res)

    def _dispatch(self) -> None:
        for i in range(len(self.slots)):
            if not self.pending:
                return
            s = self.slots[i]
            if s is not None and s["job"] is not None:
                continue
            if s is None or not s["proc"].is_alive():
                if s is not None:
                    self._kill(i)
                s = self.slots[i] = self._spawn()
            job = self.pending.popleft()
            self._next += 1
            s["job"], s["t0"] = job, time.monotonic()
            try:
                s["conn"].send((self._next, job["path"], job["data"]))
            except (OSError, ValueError):
                self._kill(i)
                self._finish(s, {"failure": "WORKER_CRASHED"})

    def busy(self) -> bool:
        return bool(self.pending) or any(s is not None and s["job"] is not None for s in self.slots)

    def pump(self) -> None:
        from multiprocessing.connection import wait
        self._dispatch()
        busy = [i for i, s in enumerate(self.slots) if s is not None and s["job"] is not None]
        if not busy:
            return
        ready = wait([self.slots[i]["conn"] for i in busy], timeout=_POLL_S)
        for i in busy:
            s = self.slots[i]
            if s["conn"] in ready:
                try:
                    _, res = s["conn"].recv()
                except (EOFError, OSError):
                    self._kill(i)
                    res = {"failure": "WORKER_CRASHED"}
                self._finish(s, res)
        now = time.monotonic()
        for i in busy:
            s = self.slots[i]
            if s is None or s["job"] is None:
                continue
            if now - s["t0"] > self.timeout_s:
                self._kill(i)
                self._finish(s, {"failure": "TIMEOUT"})
                continue
            try:
                rss = s["ps"].memory_info().rss
            except self.psutil.Error:
                continue                                   # exited: the pipe reports it on the next pump
            self.stats["peak_worker_rss_bytes"] = max(self.stats["peak_worker_rss_bytes"], rss)
            if rss > self.limit:
                self._kill(i)
                self._finish(s, {"failure": "MEMORY_LIMIT"})

    def drain(self) -> None:
        while self.busy():
            self.pump()

    def close(self) -> None:
        for i, s in enumerate(self.slots):
            if s is None:
                continue
            try:
                s["conn"].send(None)
                s["proc"].join(10)
            except (OSError, ValueError):
                pass
            if s["proc"].is_alive():
                self._kill(i)
            else:
                s["conn"].close()
            self.slots[i] = None


class _Scanner:
    """Walks the release tree; text units as before, PDF units through the worker pool (R2-P4)."""

    def __init__(self, *, grams, key9, fps, key12, n12, manual_hashes, workers, timeout_s, mem_mib):
        self.grams, self.key9, self.fps, self.key12, self.n12 = grams, key9, fps, key12, n12
        self.manual_hashes = manual_hashes
        self.workers, self.timeout_s, self.mem_mib = workers, timeout_s, mem_mib
        self.findings: list[dict] = []
        self.runs: list[dict] = []
        self.units = 0
        self.unscanned: dict = {}
        self.coverage: list[dict] = []        # gate 5: {"unit", "reason"} for every surface not fully scanned
        self.pool: _PdfPool | None = None
        self.runtime, self.runtime_error, self.runtime_checked = None, None, False
        self.in_callback = False
        self.pdf_sha: dict[str, str] = {}
        self.pdf_fp: dict[str, set] = {}
        self.failures: list[dict] = []
        self.c = dict.fromkeys(("units", "lenient_candidates", "lenient_not_openable", "extracted", "pages",
                                "page_units_with_text", "no_text_layer_pages", "no_text_layer_pages_with_images",
                                "no_text_layer_files", "annotation_units", "meta_units", "embedded_files",
                                "encrypted_open_without_password", "lone_surrogates_replaced"), 0)
        self.surrogate_units: dict[str, int] = {}
        # gate 4: units with malformed characters are scanned in two representations (owner approval 2026-12-10)
        self.malformed = dict.fromkeys(("units_scanned_twice", "text_units_malformed", "pdf_streams_malformed",
                                        "findings_in_both", "findings_only_in_replaced", "findings_only_in_deleted"), 0)

    # ------------------------------------------------------------- gate 4: two representations, union of findings
    def _union(self, replaced: list[dict], deleted: list[dict]) -> list[dict]:
        """Findings of the U+FFFD-replaced and the malformed-deleted representation of ONE unit. A finding is the same
        when (path, line, check, detail) are equal (same fingerprint id / same count); it is then reported once with
        both representations. Nothing found in either representation is dropped."""
        out: dict[tuple, dict] = {}
        for rep, fs in (("replaced", replaced), ("deleted", deleted)):
            for f in fs:
                k = (f["path"], f["line"], f["check"], f["detail"])
                if k in out:
                    if rep not in out[k]["representations"]:
                        out[k]["representations"].append(rep)
                else:
                    out[k] = {**f, "representations": [rep]}
        for f in out.values():
            reps = f["representations"]
            reps.sort()
            self.malformed["findings_in_both" if len(reps) == 2 else "findings_only_in_" + reps[0]] += 1
        return list(out.values())

    @staticmethod
    def _best_run(rs: dict) -> dict | None:
        """The 9-gram result of a twice-scanned unit. For the diagnostic class counts the unit counts once, with the
        representation that has the longer longest run (replaced on a tie). Gate 5 (Codex C3): the result of EACH
        representation is kept in ``by_representation`` and run_gate turns every qualifying one into its own finding
        (identical results merged), so a distinct shorter qualifying run is never discarded."""
        got = {k: v for k, v in rs.items() if v}
        if not got:
            return None
        rep = max(got, key=lambda k: (got[k]["longest_run"], k == "replaced"))
        r = dict(got[rep])
        r["longest_by_representation"] = {k: (v["longest_run"] if v else 0) for k, v in sorted(rs.items())}
        r["by_representation"] = {k: v for k, v in sorted(got.items())}
        return r

    # ------------------------------------------------------------- text units (unchanged checks)
    def raw(self, name: str, data: bytes, count_binary: bool = True) -> None:
        self.units += 1
        found = [f.__dict__ for f in G.scan_unit(name, data, fps=self.fps, key=self.key12, n=self.n12,
                                                 manual_hashes=self.manual_hashes,
                                                 unscanned=self.unscanned if count_binary else None)]
        if miml_surfaces.is_binary(data):
            self.findings += found
            return
        deleted = None
        try:          # valid UTF-8 without U+FFFD (no lone surrogate possible): scanned once, exactly as gate 3
            malformed = "\ufffd" in data.decode("utf-8")
        except UnicodeDecodeError:
            malformed = True
        if malformed:
            deleted = data.decode("utf-8", errors="ignore").replace("\ufffd", "").encode("utf-8")
        if deleted is None:
            self.findings += found
            r = D.scan_text(name, data.decode("utf-8", errors="replace"), self.grams, self.key9)
            if r:
                self.runs.append(r)
            return
        # gate 4: malformed UTF-8 (incl. encoded lone surrogates) or U+FFFD: also scan with them deleted
        self.malformed["text_units_malformed"] += 1
        self.malformed["units_scanned_twice"] += 1
        found_d = [f.__dict__ for f in G.scan_unit(name, deleted, fps=self.fps, key=self.key12, n=self.n12,
                                                   manual_hashes=self.manual_hashes, unscanned=None)]
        self.findings += self._union(found, found_d)
        r = self._best_run({"replaced": D.scan_text(name, data.decode("utf-8", errors="replace"), self.grams, self.key9),
                            "deleted": D.scan_text(name, deleted.decode("utf-8"), self.grams, self.key9)})
        if r:
            self.runs.append(r)

    def unit(self, name: str, data: bytes, depth: int) -> None:
        k = pdf_kind(name, data[:8192])
        self.raw(name, data, count_binary=k is None)
        if k:
            self.pdf(name, None, data, k, depth, hash_checked=True)

    def file(self, p: Path, rel: str) -> None:
        with p.open("rb") as fh:
            head = fh.read(8192)
        top = pdf_kind(rel, head)
        yielded = any_unit = False
        for name, data in miml_surfaces.expand_path(p, rel, self.unscanned, self.coverage):
            any_unit = True
            if name == rel and top:
                yielded = True
                self.raw(name, data, count_binary=False)
                self.pdf(rel, p, None, top, 0, hash_checked=True)
            else:
                self.unit(name, data, 0)
        if top and not yielded:      # too large for the in-memory expanders: the worker reads it and its hash is checked
            self.pdf(rel, p, None, top, 0, hash_checked=False)
        elif not top and not any_unit and miml_surfaces.container_kind(rel, head[:512]) is None \
                and p.stat().st_size > miml_surfaces.MAX_MEMBER_BYTES:
            self.large(p, rel, head)

    def large(self, p: Path, rel: str, head: bytes) -> None:
        """Gate 5: a non-container, non-PDF file over the in-memory limit. Its hash is still checked (streamed); a
        binary one is accounted by type (not a text surface); a text one is a required gap (never silently skipped)."""
        h = hashlib.sha256()
        with p.open("rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        if h.hexdigest() in self.manual_hashes:
            self.findings.append({"path": rel, "line": 1, "check": "MANUAL_FILE_COPY",
                                  "detail": "bytes match a manual original or derived rendition"})
        if miml_surfaces.is_binary(head):
            miml_surfaces.note_unscanned_binary(self.unscanned, rel, head)
        else:
            self.coverage.append({"unit": rel, "reason": "too_large_text_file"})

    # ------------------------------------------------------------- PDF units
    def fail(self, unit: str, code: str, kind: str) -> None:
        if kind == "lenient" and code in LENIENT_NOT_OPENABLE:
            self.c["lenient_not_openable"] += 1
        else:
            self.failures.append({"unit": unit, "reason": code})

    def pdf(self, unit: str, path: Path | None, data: bytes | None, kind: str, depth: int, *, hash_checked: bool) -> None:
        self.c["units"] += 1
        self.c["lenient_candidates"] += kind == "lenient"
        if depth > MAX_PDF_NESTING:
            return self.fail(unit, "NESTING_TOO_DEEP", kind)
        if not self.runtime_checked:
            self.runtime_checked = True
            self.runtime, self.runtime_error = mupdf_runtime()
            if self.runtime_error is None:
                try:
                    self.pool = _PdfPool(self.workers, self.timeout_s, self.mem_mib, self.done)
                except ImportError:
                    self.runtime_error = "RESOURCE_GUARD_UNAVAILABLE"
        if self.runtime_error:
            return self.fail(unit, self.runtime_error, kind)
        job = {"unit": unit, "path": str(path) if path is not None else None, "data": data, "kind": kind,
               "depth": depth, "hash_checked": hash_checked}
        (self.pool.add if self.in_callback else self.pool.submit)(job)

    def done(self, job: dict, res: dict) -> None:
        self.in_callback = True
        try:
            self._done(job, res)
        finally:
            self.in_callback = False

    def _done(self, job: dict, res: dict) -> None:
        unit = job["unit"]
        if "failure" in res:
            return self.fail(unit, res["failure"], job["kind"])
        self.c["extracted"] += 1
        self.pdf_sha[unit] = res["sha256"]
        if not job["hash_checked"] and res["sha256"] in self.manual_hashes:
            self.findings.append({"path": unit, "line": 1, "check": "MANUAL_FILE_COPY",
                                  "detail": "bytes match a manual original or derived rendition"})
        self.c["pages"] += res["pages"]
        self.c["no_text_layer_pages"] += res["no_text_pages"]
        self.c["no_text_layer_pages_with_images"] += res["no_text_pages_with_images"]
        self.c["no_text_layer_files"] += res["no_text_pages"] == res["pages"]
        self.c["encrypted_open_without_password"] += res["encrypted_open_without_password"]
        streams: dict[str, list] = {"text": [], "annot": [], "meta": []}
        for suffix, stream, text in res["segments"]:
            k = len(_LONE_SURROGATE.findall(text))   # gate 3: counted; stream() scans the replaced (and gate 4: deleted) form
            if k:
                self.c["lone_surrogates_replaced"] += k
                self.surrogate_units[unit + suffix] = self.surrogate_units.get(unit + suffix, 0) + k
            streams[stream].append((unit + suffix, text))
        self.c["page_units_with_text"] += len(streams["text"])
        self.c["annotation_units"] += len(streams["annot"])
        self.c["meta_units"] += len(streams["meta"])
        shingle = False
        for stream, segs in streams.items():
            shingle |= self.stream(unit, stream, segs)
        if shingle:
            self.pdf_fp[unit] = set().union(*(self.matched(_replaced(t)) | self.matched(_deleted(t))
                                              for segs in streams.values() for _, t in segs))
        for suffix, edata in res["embedded"]:
            self.c["embedded_files"] += 1
            for n2, d2 in miml_surfaces.expand(unit + suffix, edata, 0, self.unscanned, self.coverage):
                self.unit(n2, d2, job["depth"] + 1)

    def stream(self, unit: str, stream: str, segs: list) -> bool:
        """One PDF stream (page text, annotation/form text or metadata) scanned as ONE text, so nothing is lost at a
        page break; findings are mapped back to the unit (page) and line they start in."""
        lines, owners = [], []
        for uid, text in segs:
            for i, ln in enumerate(text.splitlines(), 1):   # lone surrogates are never line breaks: same lines in both forms
                lines.append(ln)
                owners.append((uid, i))
        if not lines:
            return False
        raw, sname = "\n".join(lines), f"{unit}#{stream}"

        def where(line: int) -> tuple[str, int]:
            return owners[line - 1] if 1 <= line <= len(owners) else (sname, line)

        def scan(text: str) -> tuple[list[dict], dict | None]:
            fs = [{"path": uid, "line": ln, "check": f.check, "detail": f.detail}
                  for f in G.scan_unit(sname, text.encode("utf-8"), fps=self.fps, key=self.key12, n=self.n12,
                                       manual_hashes=self.manual_hashes, unscanned=None)
                  for uid, ln in (where(f.line),)]
            r = D.scan_text(sname, text, self.grams, self.key9)
            if r:
                toks, tl = G._tokens_with_lines(text)
                pos = [i for i in range(len(toks) - D.N + 1) if D.gram_key(self.key9, toks, i) in self.grams]
                s, e = max(D.runs(pos), key=lambda x: x[1] - x[0])
                a, b = where(tl[s])[0], where(tl[e - 1])[0]
                r["path"] = a if a == b else f"{a}..{b[len(unit):]}"
            return fs, r

        fs, r = scan(_replaced(raw))
        if _MALFORMED.search(raw):               # gate 4: also the deleted representation; union of findings
            self.malformed["pdf_streams_malformed"] += 1
            self.malformed["units_scanned_twice"] += 1
            fs_d, r_d = scan(_deleted(raw))
            fs = self._union(fs, fs_d)
            r = self._best_run({"replaced": r, "deleted": r_d})
        self.findings += fs
        if r:
            self.runs.append(r)
        return any(f["check"] == "MANUAL_SHINGLE" for f in fs)

    def matched(self, text: str) -> set:
        toks, _ = G._tokens_with_lines(text)
        n = self.n12
        return {f for f in (G._fp(self.key12, toks[i:i + n]) for i in range(len(toks) - n + 1)) if f in self.fps}

    def finish(self) -> None:
        if self.pool is not None:
            try:
                self.pool.drain()
            finally:
                self.pool.close()

    # ------------------------------------------------------------- original vs derived (spec S7)
    def discrepancy(self, root: Path, files: list[Path]) -> dict:
        from collections import defaultdict
        rroot = root.resolve()
        der_by_sha, der_by_doc, alt = defaultdict(set), defaultdict(set), defaultdict(set)
        unparsed = 0
        for p in files:
            if p.name not in ("derived_text.jsonl", "documents.jsonl"):
                continue
            base = p.parent.parent if p.parent.name == "data" else p.parent
            try:
                lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue
            for line in lines:
                if not line.strip():
                    continue
                try:
                    r = json.loads(line)
                except ValueError:
                    unparsed += 1
                    continue
                if not isinstance(r, dict):
                    continue
                if p.name == "derived_text.jsonl" and isinstance(r.get("text_path"), str):
                    tp = (base / r["text_path"]).resolve()
                    if isinstance(r.get("source_copy_sha256"), str):
                        der_by_sha[r["source_copy_sha256"]].add(tp)
                    if isinstance(r.get("doc_id"), str):
                        der_by_doc[r["doc_id"]].add(tp)
                elif p.name == "documents.jsonl" and isinstance(r.get("doc_id"), str):
                    for s in r.get("alternate_copy_sha256") or []:
                        if isinstance(s, str):
                            alt[s].add(r["doc_id"])
        shingle_paths = {f["path"] for f in self.findings if f["check"] == "MANUAL_SHINGLE"}
        out = {"bundle_records_unparsed": unparsed, "pdfs_with_derived_text": 0, "derived_text_missing": [],
               "derived_text_outside_tree": 0,
               "only_in_pdf_layer": {"pdfs": 0, "fingerprints": 0, "units": []},
               "only_in_derived_text": {"pdfs": 0, "fingerprints": 0, "units": []}}
        for unit, sha in sorted(self.pdf_sha.items()):
            texts = set(der_by_sha.get(sha, ()))
            for d in alt.get(sha, ()):
                texts |= der_by_doc.get(d, set())
            if not texts:
                continue
            out["pdfs_with_derived_text"] += 1
            pset, dset, drefs = self.pdf_fp.get(unit, set()), set(), []
            for tp in sorted(texts):
                try:
                    rel = tp.relative_to(rroot).as_posix()
                except ValueError:
                    out["derived_text_outside_tree"] += 1
                    continue
                drefs.append(rel)
                if not tp.is_file():
                    out["derived_text_missing"].append(f"{unit} -> {rel}")
                elif rel in shingle_paths:
                    dset |= self.matched(tp.read_bytes().decode("utf-8", errors="replace"))
            if pset - dset:
                o = out["only_in_pdf_layer"]
                o["pdfs"] += 1
                o["fingerprints"] += len(pset - dset)
                o["units"].append(f"{unit} (derived: {', '.join(drefs)})")
            if dset - pset:
                o = out["only_in_derived_text"]
                o["pdfs"] += 1
                o["fingerprints"] += len(dset - pset)
                o["units"].append(f"{', '.join(drefs)} (pdf: {unit})")
        return out


def run_gate(tree: Path, *, store_root=None, pin=None, fail_at: int = D.FAIL_AT, restricted_register=None,
             pdf_workers: int = PDF_WORKERS, pdf_timeout_s: float = PDF_TIMEOUT_S,
             pdf_worker_mem_mib: int = PDF_WORKER_MEM_MIB, measure: bool = False) -> dict:
    """Return the PASS report, or raise GateRefused (code MIML_GATE_UNVERIFIED / MIML_GATE_FAILED)."""
    store_root = store_root or os.environ.get(miml_store.STORE_ENV)
    if fail_at > D.FAIL_AT:
        raise ValueError(f"the release gate threshold cannot exceed {D.FAIL_AT} words")
    if not (1 <= pdf_workers <= MAX_PDF_WORKERS) or pdf_timeout_s <= 0 or pdf_worker_mem_mib < 1:
        raise ValueError("PDF workers must be 1..16, the per-file timeout and the memory limit positive")
    if pdf_workers * pdf_worker_mem_mib > JOB_MEM_MIB - PARENT_RESERVE_MIB:
        raise ValueError(f"PDF workers x memory limit must stay within {JOB_MEM_MIB - PARENT_RESERVE_MIB} MiB "
                         f"(a {JOB_MEM_MIB} MiB job less {PARENT_RESERVE_MIB} MiB for the gate process)")
    t0 = time.monotonic()
    report = {"gate_version": GATE_VERSION, "tree": Path(tree).name, "fail_at_words": fail_at}
    verified = {}
    for art in ("disclosure_index", "fingerprints"):
        try:
            verified[art] = P.verify(store_root, art, pin=pin, restricted_register=restricted_register)
            report[art] = verified[art]["record"]
        except P.IndexUnverified as exc:
            report[art] = P.unverified_record(art, exc)
    bad = [a for a in verified.keys() ^ {"disclosure_index", "fingerprints"}]
    if bad:
        report["gate"] = "UNVERIFIED"
        first = report[sorted(bad)[0]]
        raise GateRefused("MIML_GATE_UNVERIFIED", f"{sorted(bad)[0]}: {first['code']}: {first['message']}", report)
    sc = _Scanner(grams=D.grams_of(verified["disclosure_index"]["parsed"]), key9=verified["disclosure_index"]["key"],
                  fps=set(verified["fingerprints"]["parsed"]["fingerprints"]), key12=verified["fingerprints"]["key"],
                  n12=int(verified["fingerprints"]["parsed"]["n"]), manual_hashes=G.known_manual_hashes(),
                  workers=pdf_workers, timeout_s=pdf_timeout_s, mem_mib=pdf_worker_mem_mib)
    root = Path(tree)
    # gate 5 (Codex C2): the scan root is a required surface; a missing, non-directory or empty root refuses
    root_state = "missing" if not root.exists() else ("not_a_directory" if not root.is_dir() else "present")
    files = sorted(p for p in root.rglob("*") if p.is_file()) if root_state == "present" else []
    if root_state == "present" and not files:
        root_state = "empty"
    if root_state != "present":
        sc.coverage.append({"unit": ".", "reason": {"missing": "missing_root", "not_a_directory": "root_not_a_directory",
                                                    "empty": "empty_root"}[root_state]})
    internal: dict | None = None     # gate 3: an exception inside the scan refuses (fail closed); type only, no message
    rel = None
    try:
        for p in files:
            rel = p.relative_to(root).as_posix()
            try:
                sc.file(p, rel)
            except OSError:
                sc.findings.append({"path": rel, "line": 1, "check": "NOT_SCANNED_UNREADABLE", "detail": "file could not be read"})
                sc.coverage.append({"unit": rel, "reason": "unreadable_file"})
    except Exception as exc:  # noqa: BLE001
        internal = {"type": type(exc).__name__, "phase": "scan", "file": rel}
    finally:
        try:
            sc.finish()
        except Exception as exc:  # noqa: BLE001
            if internal is None:
                internal = {"type": type(exc).__name__, "phase": "finish", "file": rel}
    try:
        discrepancy = sc.discrepancy(root, files)
    except Exception as exc:  # noqa: BLE001
        discrepancy = None
        if internal is None:
            internal = {"type": type(exc).__name__, "phase": "discrepancy", "file": None}
    findings, runs, unscanned = sc.findings, sc.runs, sc.unscanned
    findings += nine_gram_findings(runs, fail_at, sc.malformed)
    failures = sorted(sc.failures, key=lambda f: (f["unit"], f["reason"]))
    coverage = coverage_block(sc, files, failures, root_state)
    pdf = {"runtime": sc.runtime, "accepted_runtimes": sorted(list(r) for r in ACCEPTED_MUPDF), **sc.c,
           "failures": failures,
           "failures_by_reason": {k: sum(1 for f in failures if f["reason"] == k) for k in sorted({f["reason"] for f in failures})},
           "lone_surrogate_units": [{"unit": u, "replaced": k} for u, k in sorted(sc.surrogate_units.items())],
           "discrepancy": discrepancy,
           "limits": {"workers": pdf_workers, "per_file_timeout_s": pdf_timeout_s, "worker_memory_mib": pdf_worker_mem_mib,
                      "job_memory_mib": JOB_MEM_MIB, "max_nesting": MAX_PDF_NESTING}}
    if measure:   # timings are not part of the deterministic report unless asked for
        st = dict(sc.pool.stats) if sc.pool is not None else {}
        st["wall_s"] = round(time.monotonic() - t0, 3)
        st["gate_process_peak_rss_bytes"] = _peak_rss()
        pdf["measured"] = st
    report.update({"files": len(files), "units_scanned": sc.units, "unscanned": unscanned,
                   "malformed_text": dict(sc.malformed),
                   "binary_types": {k[len("binary"):]: v for k, v in sorted(unscanned.items()) if k.startswith("binary")},
                   "pdf": pdf,
                   "coverage": coverage,
                   "findings": sorted(findings, key=lambda f: (f["path"], f["line"], f["check"])),
                   "diagnostic": {"units_with_9gram_runs": len(runs),
                                  "by_class": {c: sum(1 for r in runs if r["class"] == c) for c in ("SHORT", "SENTENCE", "PASSAGE")}}})
    incomplete = ""
    if internal is not None:
        report["internal_error"] = internal
        incomplete = (f"; the scan did not complete (internal error {internal['type']} in {internal['phase']}"
                      f"{', at ' + internal['file'] if internal['file'] else ''})")
    if findings:
        report["gate"] = "FAIL"
        raise GateRefused("MIML_GATE_FAILED", f"{len(findings)} manual-disclosure finding(s) in the release tree" + incomplete,
                          report)
    if internal is not None:
        report["gate"] = "UNVERIFIED"
        raise GateRefused("MIML_GATE_UNVERIFIED", incomplete[2:], report)
    if failures:
        report["gate"] = "UNVERIFIED"
        raise GateRefused("MIML_GATE_UNVERIFIED", f"{len(failures)} PDF unit(s) could not be extracted and scanned "
                          f"({', '.join(f'{k} {v}' for k, v in pdf['failures_by_reason'].items())})", report)
    if not coverage["complete"]:
        report["gate"] = "UNVERIFIED"
        raise GateRefused("MIML_GATE_UNVERIFIED", f"coverage incomplete: {len(coverage['not_scanned'])} required "
                          f"surface(s) not fully scanned ({', '.join(f'{k} {v}' for k, v in coverage['not_scanned_by_reason'].items())})",
                          report)
    report["gate"] = "PASS"
    return report


def nine_gram_findings(runs: list[dict], fail_at: int, malformed: dict) -> list[dict]:
    """MANUAL_PASSAGE_9GRAM findings. A unit scanned once gives at most one (its longest run, as before). Gate 5
    (Codex C3): a twice-scanned unit gives one finding per DISTINCT qualifying representation result; two results are
    the same only when path, run length and run hashes are all equal, and are then reported once with both
    representations. Thresholds are unchanged: a result qualifies when its longest run is >= fail_at."""
    out: list[dict] = []
    for r in runs:
        if "by_representation" not in r:
            if r["longest_run"] >= fail_at:
                out.append({"path": r["path"], "line": 0, "check": "MANUAL_PASSAGE_9GRAM",
                            "detail": f"run of {r['longest_run']} words (hashes {','.join(r['run_hashes'][:3])})"})
            continue
        merged: dict[tuple, dict] = {}
        for rep, rr in sorted(r["by_representation"].items()):
            if not rr or rr["longest_run"] < fail_at:
                continue
            k = (rr["path"], rr["longest_run"], tuple(rr["run_hashes"]))
            if k in merged:
                merged[k]["representations"].append(rep)
                continue
            merged[k] = {"path": rr["path"], "line": 0, "check": "MANUAL_PASSAGE_9GRAM",
                         "detail": f"run of {rr['longest_run']} words (hashes {','.join(rr['run_hashes'][:3])})",
                         "representations": [rep]}
        for f in merged.values():
            f["representations"].sort()
            reps = f["representations"]
            malformed["findings_in_both" if len(reps) == 2 else "findings_only_in_" + reps[0]] += 1
            out.append(f)
    return out


def coverage_block(sc: "_Scanner", files: list[Path], failures: list[dict], root_state: str) -> dict:
    """Gate 5 (Codex C2): explicit coverage accounting. ``not_scanned`` lists every required surface that was not fully
    scanned (unit id and reason code only, never text); any entry makes the gate UNVERIFIED."""
    gaps = [g for g in sc.coverage if g["reason"] in REQUIRED_GAPS]
    gaps += [{"unit": f["unit"], "reason": "pdf_extraction_failed", "pdf_reason": f["reason"]} for f in failures]
    unknown = [g for g in sc.coverage if g["reason"] not in REQUIRED_GAPS | miml_surfaces.INFORMATIONAL_GAPS]
    gaps += unknown                                             # an unclassified gap is treated as required
    info = [g for g in sc.coverage if g["reason"] in miml_surfaces.INFORMATIONAL_GAPS]
    gaps = sorted(gaps, key=lambda g: (g["unit"], g["reason"]))
    by_reason: dict[str, int] = {}
    for g in gaps:
        by_reason[g["reason"]] = by_reason.get(g["reason"], 0) + 1
    return {"root": root_state,
            "required_surfaces": ["scan root (present, a directory, not empty)", "every file",
                                  "every container (zip, tar, gzip, bzip2, xz) and SQLite database, all members/tables, "
                                  f"within {miml_surfaces.MAX_DEPTH} container levels",
                                  f"every PDF (text layer, annotations, metadata, embedded files; {MAX_PDF_NESTING} PDF levels)",
                                  "every text unit (each malformed one in both representations)"],
            "not_required": "binary non-container, non-PDF units: hash-checked and counted by type (binary_types)",
            "files_discovered": len(files), "units_scanned": sc.units,
            "pdf_units_classified": sc.c["units"], "pdf_units_extracted": sc.c["extracted"],
            "not_scanned": gaps, "not_scanned_by_reason": dict(sorted(by_reason.items())),
            "informational": sorted(info, key=lambda g: (g["unit"], g["reason"])),
            "complete": not gaps}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="MIML release gate (paths, counts and hashes only)")
    ap.add_argument("--tree", type=Path, required=True)
    ap.add_argument("--root", help=f"private store root (or env {miml_store.STORE_ENV})")
    ap.add_argument("--pin", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--pdf-workers", type=int, default=PDF_WORKERS)
    ap.add_argument("--pdf-timeout", type=float, default=PDF_TIMEOUT_S, help="wall-clock seconds per PDF")
    ap.add_argument("--pdf-worker-mem-mib", type=int, default=PDF_WORKER_MEM_MIB)
    ap.add_argument("--measure", action="store_true", help="add timings and peak memory to the report")
    a = ap.parse_args(argv)
    try:
        rep, rc = run_gate(a.tree, store_root=a.root, pin=a.pin, pdf_workers=a.pdf_workers, pdf_timeout_s=a.pdf_timeout,
                           pdf_worker_mem_mib=a.pdf_worker_mem_mib, measure=a.measure), 0
    except GateRefused as exc:
        rep, rc = exc.report, (2 if exc.code == "MIML_GATE_UNVERIFIED" else 1)
    if a.out:
        a.out.write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8")
    pdf = rep.get("pdf") or {}
    print(json.dumps({k: rep.get(k) for k in ("gate", "files", "units_scanned", "unscanned")} |
                     {"findings": len(rep.get("findings", [])), "pdf_units": pdf.get("units"),
                      "pdf_failures": len(pdf.get("failures", [])),
                      "coverage_gaps": len((rep.get("coverage") or {}).get("not_scanned", []))}))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
