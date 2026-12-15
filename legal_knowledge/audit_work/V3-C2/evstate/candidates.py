"""K1/E1 interfaces: typed research candidates and the append-only review queue they go into.

The only write operations this module offers are: propose a candidate, record a check result, record a review finding,
append a correction, withdraw. There is no operation that accepts, approves, publishes or promotes a candidate, creates a
graph edge, creates a requirement, or writes to AUTH-LEDGER, and no queue state means any of those things. A candidate's
best possible state is CHECKS_PASSED_AWAITING_REVIEW, and it is always displayed as a research candidate.

The rules apply to every proposer alike (model, person or program): data-quality policy is source-neutral.

Modality discipline (roadmap K3, standing rule 5): MUST / MUST_NOT is admitted only on a STATUTE, RULE or
BINDING_REGULATION_AUTHENTICATED basis with at least one authority quote; a MUST on any other basis is rejected and
never enters the queue. Its quotes must then pass the quote verifier (K2) before the candidate can reach
CHECKS_PASSED_AWAITING_REVIEW. No regulation is authenticated today, so BINDING_REGULATION_AUTHENTICATED is rejected
unless the caller supplies an authenticated-regulation register, which does not exist in v1.
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterable, Protocol

from .quote_verifier import QuoteRequest, QuoteVerifier, sha256

QUEUE_SCHEMA = "review_queue.v1"


class CandidateRejected(ValueError):
    """Structurally inadmissible: never appended to the queue."""


class ModalityDisciplineError(CandidateRejected):
    pass


class QueueIntegrityError(RuntimeError):
    pass


# ---------------- vocabulary ----------------
ACTOR_TYPES = ("MODEL", "HUMAN", "PROGRAM")
CANDIDATE_TYPES = ("KNOWLEDGE", "PROPOSITION", "TREATMENT", "EDGE")
# Deliberately absent: ACCEPTED, APPROVED, VALIDATED, AUTHORITATIVE, PUBLISHED, PROMOTED, LEGALLY_REVIEWED.
QUEUE_STATES = ("PROPOSED_CHECKS_NOT_RUN", "CHECKS_FAILED", "CHECKS_INCOMPLETE", "CHECKS_PASSED_AWAITING_REVIEW",
                "REVIEW_FINDINGS_RECORDED", "WITHDRAWN")
OPS = ("QUEUE_HEADER", "PROPOSE", "CHECK_RESULT", "REVIEW_FINDING", "CORRECTION", "WITHDRAW")

KINDS = ("DEFINITION", "POWER", "DUTY", "RIGHT", "CONDITION", "EXCEPTION", "PROCEDURE_STEP", "EVIDENCE_REQUIREMENT",
         "CONSEQUENCE", "RELATIONSHIP")
MODALITIES = ("MUST", "MUST_NOT", "MAY", "SHOULD", "DEFINES", "EXEMPTS", "INTERPRETS", "CONSEQUENCE")
MODALITY_BASES = ("STATUTE", "RULE", "BINDING_REGULATION_AUTHENTICATED", "ADMINISTRATIVE_ORDER_UNDER_RULE",
                  "ADMINISTRATIVE_DIRECTION", "JUDGMENT", "MANUAL_COMMENTARY", "MANUAL_ADVICE",
                  "CUSTOM_OR_UNAUTHENTICATED_REGULATION")
REQUIRING_BASES = ("STATUTE", "RULE", "BINDING_REGULATION_AUTHENTICATED")
MANDATORY = ("MUST", "MUST_NOT")
VERDICTS = ("CONFIRMED_BY_STATUTE", "CONFIRMED_BY_RULE_TEXT_VERSION_UNRESOLVED", "CONFIRMED_BY_RULE_TEXT_AND_JUDGMENT",
            "CONFIRMED_BY_JUDGMENT", "CONFIRMED_BY_STATUTE_AND_JUDGMENT_PART_I_PREDATES", "FOLLOWS_FROM_RULE_TEXT",
            "MANUAL_INTERPRETATION_STATUTE_SILENT", "MANUAL_INTERPRETATION_CONSISTENT_WITH_DEFINITION", "MANUAL_ONLY",
            "MANUAL_ONLY_CONSISTENT_WITH_PERMISSIVE_STATUTE", "MANUAL_ONLY_NO_HELD_AUTHORITY_FOUND",
            "MANUAL_WIDER_THAN_CITED_AUTHORITY", "SOURCES_DIFFER_ON_INSTRUMENT", "JUDICIAL_QUALIFICATION_NOT_IN_MANUAL",
            "FOLLOWS_FROM_STATUTE_TEXT", "STATUTE_RULE_DIFFERENCE", "MANUAL_DIFFERS_FROM_STATUTE",
            "MANUAL_INTERPRETATION_CONSISTENT_WITH_STATUTE", "CONFIRMED_BY_RULE_TEXT_AND_JUDGMENT_VERSION_UNRESOLVED",
            "PARTLY_CONFIRMED_COMPLETENESS_NOT_CHECKED", "REGULATION_NOT_HELD")
AUTHORITY_SOURCE_KINDS = ("STATUTE", "RULE", "REGULATION")
SPAN_ROLES = ("COURT_REASONING", "COURT_CONCLUSION", "COURT_ISSUE", "OPERATIVE_ORDER", "COURT_RESERVATION",
              "EDITORIAL_HEADNOTE", "EDITORIAL_TREATMENT_TABLE", "PARTY_SUBMISSION", "QUOTED_AUTHORITY", "STATUTE_TEXT",
              "BENCH_LINE")
PROPOSITION_KINDS = ("COURT", "COURT_ORDER", "COURT_RESERVATION", "EDITORIAL", "SUBMISSION", "QUOTED", "STATUTE")
ROLE_FOR_KIND = {  # from the research engine (V3-FABLE B_pilot/engine.py); a mismatch is an integrity failure
    "COURT": {"COURT_REASONING", "COURT_CONCLUSION", "COURT_ISSUE"},
    "COURT_ORDER": {"OPERATIVE_ORDER"},
    "COURT_RESERVATION": {"COURT_RESERVATION"},
    "EDITORIAL": {"EDITORIAL_HEADNOTE", "EDITORIAL_TREATMENT_TABLE"},
    "SUBMISSION": {"PARTY_SUBMISSION"},
    "QUOTED": {"QUOTED_AUTHORITY"},
    "STATUTE": {"STATUTE_TEXT"},
}
POLARITIES = ("PERMITS", "RESTRICTS", "PRESERVES", "NEUTRAL")
TREATMENTS = ("FOLLOWS", "APPLIES", "DISTINGUISHES", "DOUBTS", "DISAPPROVES", "BASIS_DISAPPROVED", "HELD_NOT_CORRECT_LAW",
              "OVERRULES", "REFERS")
EDGE_TYPES = ("amends", "amended_by", "supersedes", "superseded_by", "repeals", "overrules", "overruled_by", "follows",
              "distinguishes", "cites", "implements")
EDGE_CONFIDENCE = ("extracted", "llm_proposed")  # 'human_verified' is not settable through this interface

MANUAL_ANCHOR = re.compile(r"^mml:[a-z0-9]+(:[A-Za-z0-9.]+)+$")
ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,79}$")
DOC_ID = re.compile(r"^[a-z0-9][a-z0-9._-]{0,199}$")
PROVISION = re.compile(r"^[sr]\.[0-9]+[A-Z]*$")
MAX_STATEMENT = 600


def _req(cond: bool, msg: str, exc=CandidateRejected):
    if not cond:
        raise exc(msg)


def _enum(name, v, allowed):
    _req(v in allowed, f"{name}={v!r} not in {list(allowed)}")


def _strict_from_dict(cls, d: dict, nested: dict | None = None):
    """Build a dataclass from a dict, rejecting unknown keys (so 'authoritative', 'approved', 'legal_status' etc. can never ride along)."""
    _req(isinstance(d, dict), f"{cls.__name__}: expected an object")
    names = {f.name for f in dataclasses.fields(cls)}
    extra = set(d) - names
    _req(not extra, f"{cls.__name__}: unknown field(s) {sorted(extra)}")
    kw = dict(d)
    for k, sub in (nested or {}).items():
        if k in kw and kw[k] is not None:
            kw[k] = tuple(_strict_from_dict(sub, x) for x in kw[k])
    try:
        return cls(**kw)
    except TypeError as e:
        raise CandidateRejected(f"{cls.__name__}: {e}") from None


def _as_dict(obj) -> dict:
    d = dataclasses.asdict(obj)
    return {k: (list(v) if isinstance(v, tuple) else v) for k, v in d.items()}


# ---------------- candidate types ----------------
@dataclass(frozen=True)
class AuthorityQuote:
    source_kind: str
    doc_id: str | None
    provision: str
    quote: str

    def __post_init__(self):
        _enum("authority.source_kind", self.source_kind, AUTHORITY_SOURCE_KINDS)
        _req(PROVISION.match(self.provision or "") is not None, f"authority.provision {self.provision!r} malformed")
        _req(bool(self.quote and self.quote.strip()), "authority.quote empty")


@dataclass(frozen=True)
class JudicialQuote:
    doc_id: str
    line: int
    quote: str
    effect: str

    def __post_init__(self):
        _req(DOC_ID.match(self.doc_id or "") is not None, f"judicial.doc_id {self.doc_id!r} malformed")
        _req(isinstance(self.line, int) and self.line >= 1, "judicial.line must be a positive integer")
        _req(bool(self.quote and self.quote.strip()), "judicial.quote empty")
        _req(re.fullmatch(r"[A-Z][A-Z_]{2,60}", self.effect or "") is not None, f"judicial.effect {self.effect!r} malformed")


@dataclass(frozen=True)
class KnowledgeCandidate:
    """MANUAL_KNOWLEDGE_MODEL section 2. `statement` is in the project's own words, never manual wording."""
    candidate_id: str
    kind: str
    statement: str
    modality: str
    modality_basis: str
    verdict: str
    manual: tuple[str, ...] = ()
    authority: tuple[AuthorityQuote, ...] = ()
    judicial: tuple[JudicialQuote, ...] = ()
    actor: str | None = None
    time_limit: str | None = None
    form: str | None = None
    temporal: str | None = None
    searched: str | None = None
    open_question: str | None = None
    note: str | None = None
    source_modality: str | None = None
    candidate_type: str = "KNOWLEDGE"

    def __post_init__(self):
        _req(self.candidate_type == "KNOWLEDGE", "candidate_type mismatch")
        _req(ID.match(self.candidate_id or "") is not None, f"candidate_id {self.candidate_id!r} malformed")
        _enum("kind", self.kind, KINDS)
        _enum("modality", self.modality, MODALITIES)
        _enum("modality_basis", self.modality_basis, MODALITY_BASES)
        _enum("verdict", self.verdict, VERDICTS)
        _req(bool(self.statement and self.statement.strip()) and len(self.statement) <= MAX_STATEMENT,
             f"statement must be 1..{MAX_STATEMENT} characters")
        for a in self.manual:
            _req(MANUAL_ANCHOR.match(a) is not None, f"manual anchor {a!r} is not a unit id (manual wording never goes here)")
        for a in self.authority:
            _req(isinstance(a, AuthorityQuote), "authority entries must be AuthorityQuote")
        for j in self.judicial:
            _req(isinstance(j, JudicialQuote), "judicial entries must be JudicialQuote")

    @classmethod
    def from_dict(cls, d: dict) -> "KnowledgeCandidate":
        d = dict(d)
        d.setdefault("candidate_type", "KNOWLEDGE")
        for k in ("manual",):
            if k in d:
                d[k] = tuple(d[k])
        return _strict_from_dict(cls, d, {"authority": AuthorityQuote, "judicial": JudicialQuote})


@dataclass(frozen=True)
class EvidenceSpan:
    """E1 evidence span: an exact slice of a held text, with its role in the document and who is speaking."""
    span_id: str
    doc_id: str
    text_sha256: str
    char_start: int
    char_end: int
    line_start: int
    line_end: int
    quote: str
    quote_sha256: str
    role: str
    speaker: str
    page: int | None = None
    para: str | None = None

    def __post_init__(self):
        _req(ID.match(self.span_id or "") is not None, f"span_id {self.span_id!r} malformed")
        _req(DOC_ID.match(self.doc_id or "") is not None, "doc_id malformed")
        _enum("role", self.role, SPAN_ROLES)
        _req(0 <= self.char_start < self.char_end, "char offsets invalid")
        _req(1 <= self.line_start <= self.line_end, "line numbers invalid")
        _req(sha256(self.quote) == self.quote_sha256, f"{self.span_id}: quote_sha256 does not match quote")
        _req(re.fullmatch(r"[0-9a-f]{64}", self.text_sha256 or "") is not None, "text_sha256 malformed")

    @classmethod
    def from_dict(cls, d: dict) -> "EvidenceSpan":
        return _strict_from_dict(cls, d)


def verify_span(span: EvidenceSpan, held_text: str) -> list[str]:
    """Port of resolve_spans.py --verify. Returns failure codes; empty means the span is exactly where it says."""
    out = []
    if sha256(held_text) != span.text_sha256:
        out.append("TEXT_HASH_MISMATCH")
    elif held_text[span.char_start:span.char_end] != span.quote:
        out.append("SPAN_MISMATCH")
    elif held_text.count("\n", 0, span.char_start) + 1 != span.line_start:
        out.append("LINE_MISMATCH")
    return out


@dataclass(frozen=True)
class PropositionCandidate:
    """E1 proposition: what a source says, supported by spans whose role must fit the proposition's kind."""
    candidate_id: str
    source_doc_id: str
    kind: str
    sub_issue: str
    statement: str
    support: tuple[str, ...]
    polarity: str
    note: str | None = None
    candidate_type: str = "PROPOSITION"

    def __post_init__(self):
        _req(self.candidate_type == "PROPOSITION", "candidate_type mismatch")
        _req(ID.match(self.candidate_id or "") is not None, "candidate_id malformed")
        _req(DOC_ID.match(self.source_doc_id or "") is not None, "source_doc_id malformed")
        _enum("kind", self.kind, PROPOSITION_KINDS)
        _enum("polarity", self.polarity, POLARITIES)
        _req(len(self.support) > 0, "a proposition needs at least one supporting span")
        _req(bool(self.statement) and len(self.statement) <= MAX_STATEMENT, "statement length")

    @classmethod
    def from_dict(cls, d: dict) -> "PropositionCandidate":
        d = dict(d, support=tuple(d.get("support", ())))
        d.setdefault("candidate_type", "PROPOSITION")
        return _strict_from_dict(cls, d)


@dataclass(frozen=True)
class TreatmentCandidate:
    """E3/P2-3: a passage where a later document may treat an earlier one. A lead for a reader, never a status."""
    candidate_id: str
    treating_doc_id: str
    treated_doc_id: str | None
    treated_raw_citation: str
    proposed_treatment: str
    cue: str
    window_quote: str
    window_line: int
    candidate_type: str = "TREATMENT"

    def __post_init__(self):
        _req(self.candidate_type == "TREATMENT", "candidate_type mismatch")
        _req(ID.match(self.candidate_id or "") is not None, "candidate_id malformed")
        _req(DOC_ID.match(self.treating_doc_id or "") is not None, "treating_doc_id malformed")
        _req(self.treated_doc_id is None or DOC_ID.match(self.treated_doc_id) is not None, "treated_doc_id malformed")
        _req(bool(self.treated_raw_citation.strip()), "treated_raw_citation required (keeps unresolved references visible)")
        _enum("proposed_treatment", self.proposed_treatment, TREATMENTS)
        _req(bool(self.window_quote.strip()) and isinstance(self.window_line, int) and self.window_line >= 1, "quoted window required")

    @classmethod
    def from_dict(cls, d: dict) -> "TreatmentCandidate":
        d = dict(d)
        d.setdefault("candidate_type", "TREATMENT")
        return _strict_from_dict(cls, d)


@dataclass(frozen=True)
class EdgeCandidate:
    """A proposed typed edge. It is never written to a graph by this module; is_finding and authoritative are fixed False."""
    candidate_id: str
    edge_type: str
    source_doc_id: str
    target_doc_id: str | None
    target_raw_reference: str
    evidence_doc_id: str
    evidence_quote: str
    confidence: str
    evidence_line: int | None = None
    evidence_provision: str | None = None
    effective_date: str | None = None
    is_finding: bool = False
    authoritative: bool = False
    candidate_type: str = "EDGE"

    def __post_init__(self):
        _req(self.candidate_type == "EDGE", "candidate_type mismatch")
        _req(self.is_finding is False and self.authoritative is False,
             "an edge candidate cannot be a finding or authoritative; only a Legal Reviewer process (not this module) could make one")
        _req(ID.match(self.candidate_id or "") is not None, "candidate_id malformed")
        _enum("edge_type", self.edge_type, EDGE_TYPES)
        _enum("confidence", self.confidence, EDGE_CONFIDENCE)
        _req(DOC_ID.match(self.source_doc_id or "") is not None, "source_doc_id malformed")
        _req(self.target_doc_id is None or DOC_ID.match(self.target_doc_id) is not None, "target_doc_id malformed")
        _req(bool(self.target_raw_reference.strip()), "target_raw_reference required")
        _req(bool(self.evidence_quote.strip()), "every edge candidate needs its evidence sentence")
        _req((self.evidence_line is None) != (self.evidence_provision is None), "state exactly one of evidence_line or evidence_provision")
        _req(self.effective_date is None or re.fullmatch(r"\d{4}-\d{2}-\d{2}", self.effective_date) is not None, "effective_date must be YYYY-MM-DD")

    @classmethod
    def from_dict(cls, d: dict) -> "EdgeCandidate":
        d = dict(d)
        d.setdefault("candidate_type", "EDGE")
        return _strict_from_dict(cls, d)


Candidate = KnowledgeCandidate | PropositionCandidate | TreatmentCandidate | EdgeCandidate
_FROM_DICT = {"KNOWLEDGE": KnowledgeCandidate, "PROPOSITION": PropositionCandidate, "TREATMENT": TreatmentCandidate, "EDGE": EdgeCandidate}


def candidate_from_dict(d: dict) -> Candidate:
    t = d.get("candidate_type")
    _req(t in _FROM_DICT, f"candidate_type {t!r} not in {list(_FROM_DICT)}")
    return _FROM_DICT[t].from_dict(d)


def display_label(state: str) -> str:
    """The only label a page may show for any candidate. Never a status, never a finding."""
    _enum("state", state, QUEUE_STATES)
    return f"Research candidate, not validated ({state.replace('_', ' ').lower()})"


# ---------------- admission (structural) and checks ----------------
def admit(c: Candidate, authenticated_regulations: frozenset[str] = frozenset()) -> None:
    """Structural admission. Raises CandidateRejected; nothing rejected here is ever appended."""
    _req(isinstance(c, (KnowledgeCandidate, PropositionCandidate, TreatmentCandidate, EdgeCandidate)), "not a candidate type")
    if isinstance(c, KnowledgeCandidate):
        if c.modality in MANDATORY:
            _req(c.modality_basis in REQUIRING_BASES,
                 f"{c.candidate_id}: {c.modality} on basis {c.modality_basis} rejected; MUST only from statute, rule or "
                 "authenticated binding regulation", ModalityDisciplineError)
            _req(len(c.authority) > 0, f"{c.candidate_id}: {c.modality} needs at least one authority quote", ModalityDisciplineError)
        if c.modality_basis == "BINDING_REGULATION_AUTHENTICATED":
            regs = {a.doc_id for a in c.authority if a.source_kind == "REGULATION"}
            _req(bool(regs) and regs <= authenticated_regulations,
                 f"{c.candidate_id}: no authenticated regulation edition is held; basis BINDING_REGULATION_AUTHENTICATED rejected",
                 ModalityDisciplineError)


class ManualAnchorResolver(Protocol):
    """Private manual store. Returns locator and hash only, never text."""

    def resolve(self, anchor: str) -> dict | None: ...


def run_checks(c: Candidate, verifier: QuoteVerifier | None, manual: ManualAnchorResolver | None = None,
               spans: dict[str, EvidenceSpan] | None = None) -> dict:
    """Deterministic checks (research verify_candidates.py Q, J, M, D, V; plus role-kind for propositions).
    Each check is PASS, FAIL or NOT_RUN. Results carry hashes and states, no held or manual text."""
    ch: dict[str, dict] = {}
    q_ok: list[bool] = []
    if isinstance(c, KnowledgeCandidate):
        reqs = [QuoteRequest(f"{c.candidate_id}/A{i}", a.source_kind, a.doc_id, a.quote, provision=a.provision) for i, a in enumerate(c.authority)]
        jreqs = [QuoteRequest(f"{c.candidate_id}/J{i}", "JUDGMENT", j.doc_id, j.quote, line=j.line) for i, j in enumerate(c.judicial)]
        for key, rs in (("Q_authority_quotes", reqs), ("J_judicial_quotes", jreqs)):
            if not rs:
                ch[key] = {"result": "PASS", "verified": "0/0"}
            elif verifier is None:
                ch[key] = {"result": "NOT_RUN"}
            else:
                res = [verifier.verify(r) for r in rs]
                if key == "Q_authority_quotes":
                    q_ok = [r.ok for r in res]
                ch[key] = {"result": "PASS" if all(r.ok for r in res) else "FAIL", "verified": f"{sum(r.ok for r in res)}/{len(res)}",
                           "statuses": [r.status for r in res], "quote_sha256": [r.quote_sha256 for r in res],
                           "held_text_sha256": [r.held_text_sha256 for r in res]}
        if not c.manual:
            ch["M_manual_anchors"] = {"result": "PASS", "resolved": "0/0"}
        elif manual is None:
            ch["M_manual_anchors"] = {"result": "NOT_RUN"}
        else:
            got = [manual.resolve(a) for a in c.manual]
            ch["M_manual_anchors"] = {"result": "PASS" if all(got) else "FAIL", "resolved": f"{sum(bool(g) for g in got)}/{len(got)}",
                                      "locators": [{"unit": a, **{k: v for k, v in (g or {}).items() if k in ("locator", "unit_sha256_16")}}
                                                   for a, g in zip(c.manual, got)]}
        d = "PASS"
        if c.modality in MANDATORY:
            if ch["Q_authority_quotes"]["result"] == "NOT_RUN":
                d = "NOT_RUN"
            elif not (q_ok and all(q_ok)):
                d = "FAIL"
        if c.modality_basis == "STATUTE" and not any(a.source_kind == "STATUTE" for a in c.authority):
            d = "FAIL"
        if c.modality_basis == "JUDGMENT" and not c.judicial:
            d = "FAIL"
        if d == "PASS" and c.modality_basis in ("STATUTE", "JUDGMENT"):
            k = "Q_authority_quotes" if c.modality_basis == "STATUTE" else "J_judicial_quotes"
            d = {"PASS": "PASS", "FAIL": "FAIL", "NOT_RUN": "NOT_RUN"}[ch[k]["result"]]
        ch["D_modality_discipline"] = {"result": d}
        ch["V_verdict_vocabulary"] = {"result": "PASS"}  # enforced at construction
    elif isinstance(c, PropositionCandidate):
        if spans is None:
            ch["R_role_kind"] = {"result": "NOT_RUN"}
        else:
            bad = [s for s in c.support if s not in spans or spans[s].role not in ROLE_FOR_KIND.get(c.kind, set())]
            ch["R_role_kind"] = {"result": "FAIL" if bad else "PASS", "mismatched_spans": bad}
    elif isinstance(c, TreatmentCandidate):
        if verifier is None:
            ch["W_window_quote"] = {"result": "NOT_RUN"}
        else:
            r = verifier.verify(QuoteRequest(f"{c.candidate_id}/W", "JUDGMENT", c.treating_doc_id, c.window_quote, line=c.window_line))
            ch["W_window_quote"] = {"result": "PASS" if r.ok else "FAIL", "status": r.status}
    elif isinstance(c, EdgeCandidate):
        if verifier is None:
            ch["E_evidence_quote"] = {"result": "NOT_RUN"}
        else:
            kind = "JUDGMENT" if c.evidence_line is not None else ("STATUTE" if c.evidence_doc_id.startswith("act-") else "RULE")
            r = verifier.verify(QuoteRequest(f"{c.candidate_id}/E", kind, c.evidence_doc_id, c.evidence_quote,
                                             provision=c.evidence_provision, line=c.evidence_line))
            ch["E_evidence_quote"] = {"result": "PASS" if r.ok else "FAIL", "status": r.status}
    return ch


def state_from_checks(checks: dict) -> str:
    results = [v["result"] for v in checks.values()]
    if "FAIL" in results:
        return "CHECKS_FAILED"
    if all(r == "NOT_RUN" for r in results):
        return "PROPOSED_CHECKS_NOT_RUN"
    if "NOT_RUN" in results:
        return "CHECKS_INCOMPLETE"
    return "CHECKS_PASSED_AWAITING_REVIEW"


# ---------------- the append-only review queue ----------------
FORBIDDEN_PATH_PARTS = ("AUTH-LEDGER", "curated_originals", "Mimamsa-Data")


def _canonical(o) -> str:
    return json.dumps(o, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


@dataclass(frozen=True)
class Actor:
    actor_type: str
    actor_id: str

    def __post_init__(self):
        _enum("actor_type", self.actor_type, ACTOR_TYPES)
        _req(ID.match(self.actor_id or "") is not None, "actor_id malformed")


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class ReviewQueue:
    """Append-only, hash-chained. Each entry's sha256 covers its content and the previous entry's sha256.
    Corrections append a new version; nothing is overwritten or deleted. Persisted as JSONL when a path is given."""

    def __init__(self, path: Path | None = None, clock: Callable[[], str] = _utc_now,
                 authenticated_regulations: Iterable[str] = ()):
        self._path = Path(path) if path else None
        self._clock = clock
        self._regs = frozenset(authenticated_regulations)
        self._entries: list[dict] = []
        if self._path is not None:
            parts = set(self._path.resolve().parts)
            _req(not any(p in parts for p in FORBIDDEN_PATH_PARTS),
                 f"the review queue may not live under {FORBIDDEN_PATH_PARTS}", QueueIntegrityError)
            if self._path.exists() and self._path.stat().st_size:
                self._entries = [json.loads(l) for l in self._path.read_text(encoding="utf-8").splitlines() if l.strip()]
                self.verify_integrity()
        if not self._entries:
            self._append({"op": "QUEUE_HEADER", "queue_schema": QUEUE_SCHEMA,
                          "note": "Research candidates only. No entry here is legal validation, an accepted edge, a requirement or an AUTH-LEDGER record."})

    # -- read --
    def entries(self) -> list[dict]:
        return [dict(e) for e in self._entries]

    def candidate_ids(self) -> list[str]:
        return sorted({e["candidate_id"] for e in self._entries if e["op"] == "PROPOSE"})

    def history(self, candidate_id: str) -> list[dict]:
        return [dict(e) for e in self._entries if e.get("candidate_id") == candidate_id]

    def current(self, candidate_id: str) -> Candidate:
        h = [e for e in self._entries if e.get("candidate_id") == candidate_id and e["op"] in ("PROPOSE", "CORRECTION")]
        _req(bool(h), f"unknown candidate {candidate_id}", KeyError)
        return candidate_from_dict(h[-1]["candidate"])

    def state_of(self, candidate_id: str) -> str:
        h = [e for e in self._entries if e.get("candidate_id") == candidate_id]
        _req(bool(h), f"unknown candidate {candidate_id}", KeyError)
        return h[-1]["state"]

    def display(self, candidate_id: str) -> str:
        return display_label(self.state_of(candidate_id))

    def verify_integrity(self) -> None:
        prev = None
        for i, e in enumerate(self._entries):
            body = {k: v for k, v in e.items() if k != "entry_sha256"}
            if e.get("seq") != i or body.get("prev_entry_sha256") != prev or sha256(_canonical(body)) != e.get("entry_sha256"):
                raise QueueIntegrityError(f"review queue entry {i} altered, reordered or removed")
            if e["op"] not in OPS or (e["op"] != "QUEUE_HEADER" and e.get("state") not in QUEUE_STATES):
                raise QueueIntegrityError(f"review queue entry {i} has an unknown op or state")
            prev = e["entry_sha256"]

    # -- write (the complete list of write operations) --
    def propose(self, candidate: Candidate, proposer: Actor, verifier: QuoteVerifier | None = None,
                manual: ManualAnchorResolver | None = None, spans: dict[str, EvidenceSpan] | None = None) -> dict:
        admit(candidate, self._regs)
        _req(isinstance(proposer, Actor), "proposer must be an Actor")
        _req(candidate.candidate_id not in self.candidate_ids(),
             f"{candidate.candidate_id} already proposed; append a correction instead")
        checks = run_checks(candidate, verifier, manual, spans)
        return self._append({"op": "PROPOSE", "candidate_id": candidate.candidate_id, "candidate_type": candidate.candidate_type,
                             "version": 1, "actor": dataclasses.asdict(proposer), "candidate": _as_dict(candidate),
                             "checks": checks, "state": state_from_checks(checks)})

    def recheck(self, candidate_id: str, actor: Actor, verifier: QuoteVerifier | None,
                manual: ManualAnchorResolver | None = None, spans: dict[str, EvidenceSpan] | None = None) -> dict:
        self._live(candidate_id)
        checks = run_checks(self.current(candidate_id), verifier, manual, spans)
        return self._append({"op": "CHECK_RESULT", "candidate_id": candidate_id, "actor": dataclasses.asdict(actor),
                             "checks": checks, "state": state_from_checks(checks)})

    def record_review_finding(self, candidate_id: str, reviewer: Actor, severity: str, finding: str) -> dict:
        """Research review (a person or a second model). It can only add findings; it can never pass a candidate."""
        self._live(candidate_id)
        _enum("severity", severity, ("HIGH", "MEDIUM", "LOW"))
        _req(bool(finding.strip()) and len(finding) <= 2000, "finding text required (own words, no manual wording)")
        return self._append({"op": "REVIEW_FINDING", "candidate_id": candidate_id, "actor": dataclasses.asdict(reviewer),
                             "severity": severity, "finding": finding, "state": "REVIEW_FINDINGS_RECORDED"})

    def append_correction(self, candidate_id: str, corrected: Candidate, actor: Actor, reason: str,
                          verifier: QuoteVerifier | None = None, manual: ManualAnchorResolver | None = None,
                          spans: dict[str, EvidenceSpan] | None = None) -> dict:
        self._live(candidate_id)
        _req(corrected.candidate_id == candidate_id, "a correction keeps the candidate id")
        _req(bool(reason.strip()), "a correction needs a reason")
        admit(corrected, self._regs)
        checks = run_checks(corrected, verifier, manual, spans)
        version = 1 + sum(1 for e in self._entries if e.get("candidate_id") == candidate_id and e["op"] in ("PROPOSE", "CORRECTION"))
        return self._append({"op": "CORRECTION", "candidate_id": candidate_id, "candidate_type": corrected.candidate_type,
                             "version": version, "actor": dataclasses.asdict(actor), "reason": reason,
                             "candidate": _as_dict(corrected), "checks": checks, "state": state_from_checks(checks)})

    def withdraw(self, candidate_id: str, actor: Actor, reason: str) -> dict:
        self._live(candidate_id)
        _req(bool(reason.strip()), "withdrawal needs a reason")
        return self._append({"op": "WITHDRAW", "candidate_id": candidate_id, "actor": dataclasses.asdict(actor),
                             "reason": reason, "state": "WITHDRAWN"})

    # -- internals --
    def _live(self, candidate_id: str):
        _req(self.state_of(candidate_id) != "WITHDRAWN", f"{candidate_id} was withdrawn; propose a new candidate")

    def _append(self, body: dict) -> dict:
        e = {"seq": len(self._entries), "recorded_at": self._clock(),
             "prev_entry_sha256": self._entries[-1]["entry_sha256"] if self._entries else None, **body}
        e["entry_sha256"] = sha256(_canonical(e))
        self._entries.append(e)
        if self._path is not None:
            with open(self._path, "a", encoding="utf-8", newline="\n") as f:
                f.write(_canonical(e) + "\n")
        return dict(e)


# ---------------- adapter for the research candidate file (V3-FABLE pilot) ----------------
_SRC_KIND = {"STATUTE": "STATUTE", "RULE": "RULE", "REGULATION": "REGULATION"}


def knowledge_candidates_from_pilot(cand_file: dict) -> list[KnowledgeCandidate]:
    src = cand_file["sources"]
    out = []
    for c in cand_file["candidates"]:
        d = {k: v for k, v in c.items() if k not in ("id", "authority", "judicial", "manual")}
        auth = []
        for a in c.get("authority", []):
            s = src[a["src"]]
            auth.append(AuthorityQuote(_SRC_KIND[s["kind"]], s.get("doc_id"), a["provision"], a["quote"]))
        jud = [JudicialQuote(src[j["src"]]["doc_id"], j["line"], j["quote"], j["effect"]) for j in c.get("judicial", [])]
        out.append(KnowledgeCandidate(candidate_id=c["id"], manual=tuple(c.get("manual", [])), authority=tuple(auth),
                                      judicial=tuple(jud), **d))
    return out
