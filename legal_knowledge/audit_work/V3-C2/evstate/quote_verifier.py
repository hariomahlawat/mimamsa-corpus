"""K2: quote verifier. Every stored quote must be found in the held text at the stated provision or line.

Matching is exact, or exact after one fixed normalisation (page markers removed, whitespace runs collapsed). There is no
fuzzy, case-insensitive or typographic matching: a quote that differs by one character fails. Every result names its
state, carries the location found (character offsets into the held text, line numbers) and the hashes of the quote and of
the held text it was checked against.

A failure is loud: Report.raise_if_failed() raises QuoteVerificationFailed listing every failure, and the CLI exits 2.
A pass means the words are where the record says they are. It is not a finding that the statement is legally correct.

Quotes from a MANUAL source are verified the same way but their wording is never put in a result, an error or a log:
only hashes and offsets (standing rule 6).
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Iterable, Protocol

VERIFIER_VERSION = "quote-verifier.v1"
PAGE_MARKER = re.compile(r"\[\[page \d+\]\]")
WS = re.compile(r"\s+")
SOURCE_KINDS = ("STATUTE", "RULE", "REGULATION", "JUDGMENT", "MANUAL")
PUBLIC_KINDS = ("STATUTE", "RULE", "REGULATION", "JUDGMENT")
VERIFIED = ("VERIFIED_EXACT", "VERIFIED_NORMALISED")
FAILURES = ("NOT_FOUND_AT_LOCATION", "FOUND_ELSEWHERE_NOT_AT_STATED_LOCATION", "SOURCE_NOT_HELD", "PROVISION_RECORD_MISSING",
            "LOCATION_UNRESOLVED", "QUOTE_TOO_SHORT", "INVALID_REQUEST")
STATUSES = VERIFIED + FAILURES
DEFAULT_LINE_TOLERANCE = 3
DEFAULT_MIN_WORDS = 3
DEFAULT_WINDOW_CHARS = 9000


def sha256(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def normalise_with_map(raw: str) -> tuple[str, list[int]]:
    """Remove page markers and collapse whitespace; return the normalised text and, per normalised char, its raw offset."""
    chars: list[str] = []
    idx: list[int] = []
    pos = 0
    pending_space_at = None
    for m in list(PAGE_MARKER.finditer(raw)) + [None]:
        end = m.start() if m else len(raw)
        for i in range(pos, end):
            c = raw[i]
            if c.isspace():
                if pending_space_at is None:
                    pending_space_at = i
                continue
            if pending_space_at is not None and chars:
                chars.append(" ")
                idx.append(pending_space_at)
            pending_space_at = None
            chars.append(c)
            idx.append(i)
        if m:
            if pending_space_at is None:
                pending_space_at = m.start()
            pos = m.end()
    return "".join(chars), idx


def normalise(s: str) -> str:
    return WS.sub(" ", PAGE_MARKER.sub(" ", s)).strip()


@dataclass(frozen=True)
class HeldText:
    text: str
    sha256: str


class HeldTextStore(Protocol):
    """Read-only access to held text. Implementations must not write anywhere."""

    def provision(self, doc_id: str, provision: str) -> HeldText | None: ...

    def document(self, doc_id: str) -> HeldText | None: ...


class FilesystemCorpusStore:
    """Corpus data folder layout: sections/<doc_id>/s<N>.json (field 'text') and text/<doc_id>.txt. Read-only."""

    def __init__(self, corpus_dir: Path):
        self.root = Path(corpus_dir)
        self._docs: dict[str, HeldText | None] = {}

    def provision(self, doc_id: str, provision: str) -> HeldText | None:
        m = re.fullmatch(r"([sr])\.(\d+[A-Z]*)", provision)
        if not m:
            return None
        f = self.root / "sections" / doc_id / f"{m.group(1)}{m.group(2)}.json"
        if not f.is_file():
            return None
        t = json.loads(f.read_bytes().decode("utf-8"))["text"]
        return HeldText(t, sha256(t))

    def document(self, doc_id: str) -> HeldText | None:
        if doc_id not in self._docs:
            f = self.root / "text" / f"{doc_id}.txt"
            if f.is_file():
                t = f.read_bytes().decode("utf-8", errors="replace")
                self._docs[doc_id] = HeldText(t, sha256(t))
            else:
                self._docs[doc_id] = None
        return self._docs[doc_id]


class InMemoryStore:
    def __init__(self, provisions: dict[tuple[str, str], str] | None = None, documents: dict[str, str] | None = None):
        self._p = {k: HeldText(v, sha256(v)) for k, v in (provisions or {}).items()}
        self._d = {k: HeldText(v, sha256(v)) for k, v in (documents or {}).items()}

    def provision(self, doc_id, provision):
        return self._p.get((doc_id, provision))

    def document(self, doc_id):
        return self._d.get(doc_id)


@dataclass(frozen=True)
class UnsplitAnchor:
    """Where a provision starts inside an instrument held as one unsplit document."""
    marker: str
    occurrence: int = 1
    window_chars: int = DEFAULT_WINDOW_CHARS


def load_anchors(path: Path) -> dict[str, dict[str, UnsplitAnchor]]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return {doc: {p: UnsplitAnchor(**a) for p, a in provs.items()} for doc, provs in raw["anchors"].items()}


@dataclass(frozen=True)
class QuoteRequest:
    request_id: str
    source_kind: str
    doc_id: str | None
    quote: str
    provision: str | None = None
    line: int | None = None
    line_tolerance: int = DEFAULT_LINE_TOLERANCE


@dataclass
class QuoteResult:
    request_id: str
    source_kind: str
    doc_id: str | None
    status: str
    location_basis: str | None = None
    provision: str | None = None
    stated_line: int | None = None
    char_start: int | None = None
    char_end: int | None = None
    line_start: int | None = None
    line_end: int | None = None
    occurrences_in_location: int = 0
    found_elsewhere_lines: list[int] = field(default_factory=list)
    held_text_sha256: str | None = None
    quote_sha256: str | None = None
    quote: str | None = None
    detail: str | None = None
    verifier_version: str = VERIFIER_VERSION

    @property
    def ok(self) -> bool:
        return self.status in VERIFIED


class QuoteVerificationFailed(AssertionError):
    def __init__(self, failures: list[QuoteResult]):
        self.failures = failures
        lines = [f"{len(failures)} quote(s) failed verification:"]
        for f in failures:
            where = f.provision or (f"line {f.stated_line}" if f.stated_line else "")
            shown = f" quote={f.quote[:60]!r}" if f.quote else f" quote_sha256={f.quote_sha256}"
            lines.append(f"  {f.request_id} [{f.source_kind} {f.doc_id} {where}] {f.status}: {f.detail or ''}{shown}")
        super().__init__("\n".join(lines))


@dataclass
class Report:
    results: list[QuoteResult]

    @property
    def failures(self) -> list[QuoteResult]:
        return [r for r in self.results if not r.ok]

    @property
    def passed(self) -> bool:
        return not self.failures and bool(self.results)

    def raise_if_failed(self) -> None:
        if not self.results:
            raise QuoteVerificationFailed([QuoteResult("(none)", "-", None, "INVALID_REQUEST", detail="no quotes were submitted")])
        if self.failures:
            raise QuoteVerificationFailed(self.failures)

    def as_dict(self) -> dict:
        from collections import Counter
        return {"verifier_version": VERIFIER_VERSION,
                "note": "A pass means the quoted words are in the held text at the stated place. It is not legal validation.",
                "quotes": len(self.results), "verified": len(self.results) - len(self.failures),
                "by_status": dict(Counter(r.status for r in self.results).most_common()),
                "results": [asdict(r) for r in self.results]}


def _line_of(raw: str, offset: int) -> int:
    return raw.count("\n", 0, offset) + 1


def _find_all(hay: str, needle: str, limit: int = 50) -> list[int]:
    out, i = [], hay.find(needle)
    while i >= 0 and len(out) < limit:
        out.append(i)
        i = hay.find(needle, i + 1)
    return out


class QuoteVerifier:
    def __init__(self, store: HeldTextStore, anchors: dict[str, dict[str, UnsplitAnchor]] | None = None,
                 min_words: int = DEFAULT_MIN_WORDS):
        self.store = store
        self.anchors = anchors or {}
        self.min_words = min_words

    # -- public --
    def verify(self, req: QuoteRequest) -> QuoteResult:
        res = QuoteResult(req.request_id, req.source_kind, req.doc_id, "INVALID_REQUEST", provision=req.provision, stated_line=req.line)
        if req.source_kind not in SOURCE_KINDS:
            res.detail = f"unknown source kind {req.source_kind!r}"
            return res
        q = req.quote if isinstance(req.quote, str) else ""
        res.quote_sha256 = sha256(q)
        if req.source_kind in PUBLIC_KINDS:
            res.quote = q
        qn = normalise(q)
        if len(qn.split()) < self.min_words:
            res.status, res.detail = "QUOTE_TOO_SHORT", f"fewer than {self.min_words} words cannot be verified meaningfully"
            return res
        if not req.doc_id:
            res.status, res.detail = "SOURCE_NOT_HELD", "no held document is named for this source"
            return res
        if (req.provision is None) == (req.line is None):
            res.detail = "state exactly one of provision or line"
            return res
        if req.line is not None:
            return self._verify_line(req, q, qn, res)
        return self._verify_provision(req, q, qn, res)

    def verify_all(self, reqs: Iterable[QuoteRequest]) -> Report:
        return Report([self.verify(r) for r in reqs])

    # -- internals --
    def _match(self, region_raw: str, region_offset: int, doc_raw: str, q: str, qn: str, res: QuoteResult) -> bool:
        hits = _find_all(region_raw, q) if q else []
        if hits:
            res.status = "VERIFIED_EXACT"
            start = region_offset + hits[0]
            end = start + len(q)
        else:
            norm, idx = normalise_with_map(region_raw)
            nh = _find_all(norm, qn)
            if not nh:
                return False
            hits = nh
            res.status = "VERIFIED_NORMALISED"
            start = region_offset + idx[nh[0]]
            end = region_offset + idx[nh[0] + len(qn) - 1] + 1
        res.char_start, res.char_end = start, end
        res.line_start, res.line_end = _line_of(doc_raw, start), _line_of(doc_raw, end)
        res.occurrences_in_location = len(hits)
        return True

    def _elsewhere(self, doc: HeldText | None, qn: str, res: QuoteResult) -> None:
        if doc is None:
            return
        norm, idx = normalise_with_map(doc.text)
        res.found_elsewhere_lines = sorted({_line_of(doc.text, idx[i]) for i in _find_all(norm, qn, limit=10)})

    def _fail(self, res: QuoteResult, doc: HeldText | None, qn: str, where: str) -> QuoteResult:
        self._elsewhere(doc, qn, res)
        if res.found_elsewhere_lines:
            res.status = "FOUND_ELSEWHERE_NOT_AT_STATED_LOCATION"
            res.detail = f"not in {where}; the held document has it at line(s) {res.found_elsewhere_lines}"
        else:
            res.status = "NOT_FOUND_AT_LOCATION"
            res.detail = f"not in {where}" + ("" if doc is None else "; not anywhere in the held document either")
        return res

    def _verify_line(self, req: QuoteRequest, q: str, qn: str, res: QuoteResult) -> QuoteResult:
        doc = self.store.document(req.doc_id)
        if doc is None:
            res.status, res.detail = "SOURCE_NOT_HELD", f"no held text for {req.doc_id}"
            return res
        lines = doc.text.split("\n")
        if not (1 <= req.line <= len(lines)):
            res.status, res.detail = "LOCATION_UNRESOLVED", f"line {req.line} outside 1..{len(lines)}"
            return res
        a = max(1, req.line - req.line_tolerance)
        b = min(len(lines), req.line + req.line_tolerance)
        off = sum(len(x) + 1 for x in lines[: a - 1])
        region = "\n".join(lines[a - 1: b])
        res.location_basis = f"LINE_WINDOW_{a}_{b}"
        res.held_text_sha256 = doc.sha256
        if self._match(region, off, doc.text, q, qn, res):
            return res
        return self._fail(res, doc, qn, f"lines {a}-{b}")

    def _verify_provision(self, req: QuoteRequest, q: str, qn: str, res: QuoteResult) -> QuoteResult:
        rec = self.store.provision(req.doc_id, req.provision)
        if rec is not None:
            res.location_basis = "PROVISION_RECORD"
            res.held_text_sha256 = rec.sha256
            if self._match(rec.text, 0, rec.text, q, qn, res):
                return res
            return self._fail(res, self.store.document(req.doc_id), qn, f"held record {req.provision}")
        anchor = self.anchors.get(req.doc_id, {}).get(req.provision)
        doc = self.store.document(req.doc_id)
        if anchor is None:
            if doc is None:
                res.status, res.detail = "SOURCE_NOT_HELD", f"neither a record for {req.provision} nor any text of {req.doc_id} is held"
            else:
                res.status = "PROVISION_RECORD_MISSING"
                res.detail = (f"no provision-level record for {req.provision} and no anchor into the unsplit document; "
                              "the whole document is never searched in place of the provision")
            return res
        if doc is None:
            res.status, res.detail = "SOURCE_NOT_HELD", f"no held text for {req.doc_id}"
            return res
        norm, idx = normalise_with_map(doc.text)
        pos = -1
        for _ in range(anchor.occurrence):
            pos = norm.find(normalise(anchor.marker), pos + 1)
            if pos < 0:
                res.status, res.detail = "LOCATION_UNRESOLVED", f"anchor marker for {req.provision} not found (occurrence {anchor.occurrence})"
                return res
        end_n = min(len(norm), pos + anchor.window_chars)
        raw_start = idx[pos]
        raw_end = idx[end_n - 1] + 1
        res.location_basis = f"UNSPLIT_ANCHOR_WINDOW_{anchor.window_chars}"
        res.held_text_sha256 = doc.sha256
        if self._match(doc.text[raw_start:raw_end], raw_start, doc.text, q, qn, res):
            return res
        return self._fail(res, doc, qn, f"anchored window for {req.provision}")


# ---- adapter: knowledge-candidate file (MANUAL_KNOWLEDGE_MODEL section 2) -> quote requests ----
SOURCE_KIND_FOR = {"STATUTE": "STATUTE", "RULE": "RULE", "REGULATION": "REGULATION", "JUDGMENT": "JUDGMENT"}


def requests_from_candidates(cand_file: dict) -> list[QuoteRequest]:
    src = cand_file["sources"]
    out = []
    for c in cand_file["candidates"]:
        for i, au in enumerate(c.get("authority", [])):
            s = src.get(au["src"], {})
            out.append(QuoteRequest(f"{c['id']}/A{i}", SOURCE_KIND_FOR.get(s.get("kind"), "INVALID"), s.get("doc_id"), au["quote"],
                                    provision=au["provision"]))
        for i, ju in enumerate(c.get("judicial", [])):
            s = src.get(ju["src"], {})
            out.append(QuoteRequest(f"{c['id']}/J{i}", "JUDGMENT", s.get("doc_id"), ju["quote"], line=ju["line"]))
    return out


def per_candidate_counts(report: Report) -> dict[str, dict[str, str]]:
    """Q and J counts per candidate in the form the research VERIFICATION.json uses ('verified/total')."""
    agg: dict[str, dict[str, list[int]]] = {}
    for r in report.results:
        cid, kind = r.request_id.rsplit("/", 1)
        key = "Q_quotes" if kind.startswith("A") else "J_judgment_quotes"
        a = agg.setdefault(cid, {"Q_quotes": [0, 0], "J_judgment_quotes": [0, 0]})
        a[key][0] += int(r.ok)
        a[key][1] += 1
    return {cid: {k: f"{v[0]}/{v[1]}" for k, v in d.items()} for cid, d in agg.items()}


def main(argv: list[str] | None = None) -> int:
    import argparse
    import sys
    ap = argparse.ArgumentParser(description="Verify every quote in a knowledge-candidate file against held text.")
    ap.add_argument("--corpus", required=True, type=Path, help="held corpus data folder (sections/, text/); read-only")
    ap.add_argument("--candidates", required=True, type=Path)
    ap.add_argument("--anchors", type=Path, default=Path(__file__).resolve().parents[1] / "config" / "unsplit_anchors.pilot.json")
    ap.add_argument("--out", type=Path, help="write the full report here (outside the repo if the corpus is private)")
    a = ap.parse_args(argv)
    v = QuoteVerifier(FilesystemCorpusStore(a.corpus), load_anchors(a.anchors))
    rep = v.verify_all(requests_from_candidates(json.loads(a.candidates.read_text(encoding="utf-8"))))
    d = rep.as_dict()
    if a.out:
        a.out.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: d[k] for k in ("verifier_version", "quotes", "verified", "by_status")}, indent=1))
    try:
        rep.raise_if_failed()
    except QuoteVerificationFailed as e:
        print(str(e), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
