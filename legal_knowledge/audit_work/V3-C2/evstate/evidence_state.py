"""C2: evidence-state axes per provision, and the one display state a page may show.

Each axis answers one question and takes one named value. A provision with no held record gets
NOT_VERIFIABLE_RECORD_MISSING on every axis that depends on a record, and its display state can never be
UNVERIFIED_NO_ISSUE_RECORDED: "no issue" is only ever said of a provision that had a held record to compare with.

Unknown or inconsistent input raises EvidenceStateError. Nothing falls back to a default state.
Schema: schema/evidence_state.v1.schema.json. Nothing here is legal validation.
"""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Mapping

SCHEMA_VERSION = "evidence_state.v1"
RULES_VERSION = "display-rules.v1"


class EvidenceStateError(ValueError):
    """Input that cannot be given a named state. Never caught and defaulted."""


# ---- vocabulary (single source of truth; tests check the JSON Schema agrees) ----
INSTRUMENT = ("INSTRUMENT_HELD_SPLIT", "INSTRUMENT_HELD_UNSPLIT", "INSTRUMENT_NOT_HELD")
RECORD = ("RECORD_HELD", "RECORD_MISSING", "PROVISION_OMITTED_OR_REPEALED")
NOT_VERIFIABLE = "NOT_VERIFIABLE_RECORD_MISSING"
TEMPORAL = ("VERSION_HISTORY_ON_RECORD", "VERSION_UNRESOLVED", NOT_VERIFIABLE)
VERIFICATION = ("RECORD_TEXT_NOT_CHECKED_AGAINST_ISSUED", "RECORD_TEXT_CHECKED_AGAINST_ISSUED", NOT_VERIFIABLE)
ISSUE = ("P1_CONFLICT_RECORDED", "ISSUE_RECORDED", "NONE_RECORDED")
ISSUE_BASIS = ("COMPARED_WITH_HELD_RECORD", NOT_VERIFIABLE)
REVIEW = ("NOT_REVIEWED", "RESEARCH_AUDIT_RECORDED", "MODEL_REVIEW_ONLY")
LEGAL_REVIEW = "NOT_AVAILABLE_NO_LEGAL_REVIEWER_APPOINTED"
MANUAL = ("ANNOTATED_WITH_NOTES", "REPRODUCED_NO_NOTES", "NOT_LOCATED", "NOT_PROFILED")
PART_ONE = ("CITED_IN_PART_I", "NOT_CITED")
JUDGMENTS = ("MENTIONS_FOUND", "SEARCHED_NONE_FOUND", "NOT_SEARCHED")
DOCUMENT_AUTHORITY = ("ENACTED_OR_NOTIFIED_PRIMARY", "OFFICIAL_JUDICIAL_DECISION", "GOVERNMENT_COMPILATION", "GOVERNMENT_ISSUED_MANUAL",
                      "UNVERIFIED_MANUAL", "THIRD_PARTY_COMMENTARY", "UNKNOWN")
CARRIER_PROVENANCE = ("ISSUING_AUTHORITY", "GOVERNMENT_HOSTED_COPY", "THIRD_PARTY_ARCHIVAL_FACSIMILE", "USER_SUPPLIED",
                      "THIRD_PARTY_TRANSCRIPTION", "UNKNOWN")
COPY_FIDELITY = ("NOT_CHECKED", "HASH_ONLY", "PAGE_IMAGE_CHECKED", "CUSTODIAN_AUTHENTICATED")
AMENDMENT_CHAIN = ("NOT_CHECKED", "PARTIAL", "CHECKED_FOR_RELEVANT_PERIOD", "NOT_APPLICABLE")

# Display states in precedence order (first that applies wins).
DISPLAY_LABELS = {
    "HISTORICAL_PROVISION_OMITTED": "Historical: provision omitted or repealed",
    "BLOCKED_RECORDED_CONFLICT": "Blocked: priority-one conflict recorded",
    "QUALIFIED_RECORDED_ISSUE": "Qualified: issue recorded",
    "NOT_VERIFIABLE_RECORD_MISSING": "Not verifiable: record missing",
    "UNVERIFIED_NO_ISSUE_RECORDED": "Unverified: no issue recorded against the held record",
}
QUALIFIERS = ("RECORD_MISSING_NOT_VERIFIABLE", "VERSION_UNRESOLVED", "INSTRUMENT_NOT_HELD", "AMENDMENT_CHAIN_NOT_CHECKED",
              "NOT_LEGALLY_REVIEWED", "JUDGMENT_SEARCH_LOWER_BOUND")

PROVISION_RE = re.compile(r"^[sr]\.[0-9]+[A-Z]*$")


def _one_of(axis: str, value, allowed: Iterable[str]) -> str:
    if value not in allowed:
        raise EvidenceStateError(f"{axis}: {value!r} is not a named state; allowed: {sorted(allowed)}")
    return value


@dataclass(frozen=True)
class SourceAuthenticity:
    document_authority: str
    carrier_provenance: str
    copy_fidelity: str
    amendment_chain_status: str
    basis: str

    def __post_init__(self):
        _one_of("document_authority", self.document_authority, DOCUMENT_AUTHORITY)
        _one_of("carrier_provenance", self.carrier_provenance, CARRIER_PROVENANCE)
        _one_of("copy_fidelity", self.copy_fidelity, COPY_FIDELITY)
        _one_of("amendment_chain_status", self.amendment_chain_status, AMENDMENT_CHAIN)
        if not self.basis:
            raise EvidenceStateError("source_authenticity.basis is required")

    def as_dict(self) -> dict:
        return dict(document_authority=self.document_authority, carrier_provenance=self.carrier_provenance,
                    copy_fidelity=self.copy_fidelity, amendment_chain_status=self.amendment_chain_status, basis=self.basis)


# Conservative instrument profiles. They assert no more than the policy and the held copy allow:
# India Code is a government compilation (SOURCE_AUTHORITY_POLICY v1); held bytes are hashed; no amendment chain has been
# checked by this tool. Replace from the source register (C3) and the Rules amendment chain (C6) when those land.
_INDIA_CODE_BASIS = ("India Code consolidated copy held in the corpus; policy v1 classes India Code as a government compilation; "
                     "byte hash only; amendment chain not checked by this tool (conservative default pending C3 and C6)")
INSTRUMENT_PROFILES = {
    "act-army-1950": SourceAuthenticity("GOVERNMENT_COMPILATION", "GOVERNMENT_HOSTED_COPY", "HASH_ONLY", "NOT_CHECKED", _INDIA_CODE_BASIS),
    "rules-army-rules-1954": SourceAuthenticity("GOVERNMENT_COMPILATION", "GOVERNMENT_HOSTED_COPY", "HASH_ONLY", "NOT_CHECKED", _INDIA_CODE_BASIS),
}
UNKNOWN_SOURCE = SourceAuthenticity("UNKNOWN", "UNKNOWN", "NOT_CHECKED", "NOT_CHECKED", "instrument not held; nothing to assess")


@dataclass(frozen=True)
class Axes:
    instrument: str
    record: str
    temporal: str
    source_authenticity: SourceAuthenticity
    verification: str
    issue: str
    issue_basis: str
    review: str
    manual: str
    part_one: str
    judgments_state: str
    judgments_files: int | None
    judgments_search_basis: str
    legal_review: str = LEGAL_REVIEW

    def __post_init__(self):
        _one_of("instrument", self.instrument, INSTRUMENT)
        _one_of("record", self.record, RECORD)
        _one_of("temporal", self.temporal, TEMPORAL)
        _one_of("verification", self.verification, VERIFICATION)
        _one_of("issue", self.issue, ISSUE)
        _one_of("issue_basis", self.issue_basis, ISSUE_BASIS)
        _one_of("review", self.review, REVIEW)
        _one_of("manual", self.manual, MANUAL)
        _one_of("part_one", self.part_one, PART_ONE)
        _one_of("judgments", self.judgments_state, JUDGMENTS)
        if self.legal_review != LEGAL_REVIEW:
            raise EvidenceStateError("legal_review cannot be recorded in evidence_state.v1 (no Legal Reviewer appointed)")
        self._check_consistency()

    def _check_consistency(self):
        dependent = {"temporal": self.temporal, "issue_basis": self.issue_basis, "verification": self.verification}
        if self.record == "RECORD_MISSING":
            wrong = {k: v for k, v in dependent.items() if v != NOT_VERIFIABLE}
            if wrong:
                raise EvidenceStateError(f"record is missing but {wrong} claim something about it; must be {NOT_VERIFIABLE}")
        else:
            wrong = {k: v for k, v in dependent.items() if v == NOT_VERIFIABLE}
            if wrong:
                raise EvidenceStateError(f"record is {self.record} but {sorted(wrong)} say it is missing")
        if self.instrument == "INSTRUMENT_NOT_HELD" and self.record != "RECORD_MISSING":
            raise EvidenceStateError("instrument not held but a record is claimed")
        if self.judgments_state == "MENTIONS_FOUND" and not self.judgments_files:
            raise EvidenceStateError("MENTIONS_FOUND needs a positive file count")
        if self.judgments_state == "SEARCHED_NONE_FOUND" and self.judgments_files != 0:
            raise EvidenceStateError("SEARCHED_NONE_FOUND needs a file count of 0")
        if self.judgments_state == "NOT_SEARCHED" and self.judgments_files is not None:
            raise EvidenceStateError("NOT_SEARCHED cannot carry a file count")


def derive_display(ax: Axes) -> dict:
    """Fixed precedence: omitted, blocked, qualified, NOT VERIFIABLE (record missing), unverified-no-issue."""
    if ax.record == "PROVISION_OMITTED_OR_REPEALED":
        state = "HISTORICAL_PROVISION_OMITTED"
    elif ax.issue == "P1_CONFLICT_RECORDED":
        state = "BLOCKED_RECORDED_CONFLICT"
    elif ax.issue == "ISSUE_RECORDED":
        state = "QUALIFIED_RECORDED_ISSUE"
    elif ax.record == "RECORD_MISSING" or ax.issue_basis != "COMPARED_WITH_HELD_RECORD":
        state = "NOT_VERIFIABLE_RECORD_MISSING"
    elif ax.record == "RECORD_HELD" and ax.issue == "NONE_RECORDED":
        state = "UNVERIFIED_NO_ISSUE_RECORDED"
    else:  # unreachable with the vocabulary above; kept so a future value cannot fall through to "no issue"
        raise EvidenceStateError(f"no display rule for {ax}")
    q = []
    if ax.record == "RECORD_MISSING":
        q.append("RECORD_MISSING_NOT_VERIFIABLE")
    if ax.temporal == "VERSION_UNRESOLVED":
        q.append("VERSION_UNRESOLVED")
    if ax.instrument == "INSTRUMENT_NOT_HELD":
        q.append("INSTRUMENT_NOT_HELD")
    if ax.source_authenticity.amendment_chain_status in ("NOT_CHECKED", "PARTIAL"):
        q.append("AMENDMENT_CHAIN_NOT_CHECKED")
    q.append("NOT_LEGALLY_REVIEWED")
    if ax.judgments_state == "SEARCHED_NONE_FOUND":
        q.append("JUDGMENT_SEARCH_LOWER_BOUND")
    return {"state": state, "label": DISPLAY_LABELS[state], "qualifiers": q}


def build_record(provision: str, instrument_id: str, ax: Axes, issue_refs: list[str], derived_from: str) -> dict:
    if not PROVISION_RE.match(provision):
        raise EvidenceStateError(f"bad provision key {provision!r}")
    return {
        "schema_version": SCHEMA_VERSION,
        "provision": provision,
        "instrument_id": instrument_id,
        "axes": {
            "instrument": ax.instrument, "record": ax.record, "temporal": ax.temporal,
            "source_authenticity": ax.source_authenticity.as_dict(), "verification": ax.verification,
            "issue": ax.issue, "issue_basis": ax.issue_basis, "review": ax.review, "legal_review": ax.legal_review,
            "manual": ax.manual, "part_one": ax.part_one,
            "judgments": {"state": ax.judgments_state, "files_mentioning": ax.judgments_files, "search_basis": ax.judgments_search_basis},
        },
        "issue_refs": issue_refs,
        "display": derive_display(ax),
        "derivation": {"rules_version": RULES_VERSION, "input": derived_from},
    }


# ---- adapter for the research output PROVISION_EVIDENCE_STATES.csv (Fable, e9c5777f) ----
FABLE_JUDGMENT_SEARCH = ("two conservative patterns ('Section N ... of the Army Act'; 'Army Rule N' / 'Rule N ... of the Army Rules') "
                         "over 4,276 held judgment text files; lower bound")
_FABLE_COLUMNS = ("provision", "instrument", "record", "version", "issue", "issue_basis", "issue_refs", "manual", "part_one",
                  "judgment_files_mentioning", "judgments", "display")


def axes_from_fable_row(row: Mapping[str, str]) -> tuple[str, Axes]:
    missing_cols = [c for c in _FABLE_COLUMNS if c not in row]
    if missing_cols:
        raise EvidenceStateError(f"input row lacks columns {missing_cols}")
    p = row["provision"]
    instrument_id = "act-army-1950" if p.startswith("s.") else "rules-army-rules-1954" if p.startswith("r.") else None
    if instrument_id is None:
        raise EvidenceStateError(f"cannot place provision {p!r} in an instrument")
    record = _one_of("record", row["record"], RECORD)
    held = record != "RECORD_MISSING"
    instrument = _one_of("instrument", row["instrument"], INSTRUMENT)
    version_in = row["version"]
    if held:
        temporal = _one_of("version", version_in, ("VERSION_HISTORY_ON_RECORD", "VERSION_UNRESOLVED"))
    else:
        if version_in not in ("VERSION_UNRESOLVED", NOT_VERIFIABLE):  # the research file says VERSION_UNRESOLVED
            raise EvidenceStateError(f"{p}: record missing but version says {version_in!r}")
        temporal = NOT_VERIFIABLE
    basis_in = row["issue_basis"]
    expected_basis = "COMPARED_WITH_HELD_RECORD" if held else "NOT_COMPARABLE_NO_RECORD"
    if basis_in not in (expected_basis, NOT_VERIFIABLE if not held else expected_basis):
        raise EvidenceStateError(f"{p}: issue_basis {basis_in!r} inconsistent with record {record}")
    issue_basis = "COMPARED_WITH_HELD_RECORD" if held else NOT_VERIFIABLE
    issue = _one_of("issue", row["issue"], ISSUE)
    n = int(row["judgment_files_mentioning"])
    jstate = _one_of("judgments", row["judgments"], JUDGMENTS)
    src = INSTRUMENT_PROFILES[instrument_id] if instrument != "INSTRUMENT_NOT_HELD" else UNKNOWN_SOURCE
    ax = Axes(
        instrument=instrument, record=record, temporal=temporal, source_authenticity=src,
        verification="RECORD_TEXT_NOT_CHECKED_AGAINST_ISSUED" if held else NOT_VERIFIABLE,
        issue=issue, issue_basis=issue_basis,
        review="RESEARCH_AUDIT_RECORDED" if issue != "NONE_RECORDED" else "NOT_REVIEWED",
        manual=_one_of("manual", row["manual"], MANUAL), part_one=_one_of("part_one", row["part_one"], PART_ONE),
        judgments_state=jstate, judgments_files=n, judgments_search_basis=FABLE_JUDGMENT_SEARCH,
    )
    return instrument_id, ax


def records_from_fable_csv(path: Path, derived_from: str) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    out = []
    for r in rows:
        inst, ax = axes_from_fable_row(r)
        refs = [x for x in (r["issue_refs"] or "").split(";") if x]
        out.append(build_record(r["provision"], inst, ax, refs, derived_from))
    return out


# ---- build: research CSV -> outputs/PROVISION_EVIDENCE_STATES.v1.jsonl and a summary ----
HERE = Path(__file__).resolve().parents[1]
FABLE_CSV = HERE / "fixtures" / "fable_e9c5777f" / "PROVISION_EVIDENCE_STATES.csv"
FABLE_INPUT = "V3-FABLE/M_manual/PROVISION_EVIDENCE_STATES.csv @ e9c5777f"
OUT_JSONL = HERE / "outputs" / "PROVISION_EVIDENCE_STATES.v1.jsonl"
OUT_SUMMARY = HERE / "outputs" / "PROVISION_EVIDENCE_STATES.v1.summary.json"


def summarise(records: list[dict]) -> dict:
    from collections import Counter
    missing_none = [r["provision"] for r in records if r["axes"]["record"] == "RECORD_MISSING" and r["axes"]["issue"] == "NONE_RECORDED"]
    return {
        "schema_version": SCHEMA_VERSION, "rules_version": RULES_VERSION, "input": FABLE_INPUT, "provisions": len(records),
        "note": "Axes are independent. NOT_VERIFIABLE_RECORD_MISSING means no held record exists to compare with; it is never 'no issue'. Not legal validation.",
        "display": dict(Counter(r["display"]["state"] for r in records).most_common()),
        "record": dict(Counter(r["axes"]["record"] for r in records).most_common()),
        "carrying_record_missing_qualifier": sum("RECORD_MISSING_NOT_VERIFIABLE" in r["display"]["qualifiers"] for r in records),
        "record_missing_and_no_issue_recorded": len(missing_none),
        "record_missing_and_no_issue_recorded_provisions": missing_none,
    }


def canonical_line(rec: dict) -> str:
    import json
    return json.dumps(rec, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def main(argv: list[str] | None = None) -> int:
    import argparse
    import json
    ap = argparse.ArgumentParser(description="Build provision evidence states (C2) from the research CSV.")
    ap.add_argument("--check", action="store_true", help="fail if the committed outputs differ from a rebuild")
    a = ap.parse_args(argv)
    recs = records_from_fable_csv(FABLE_CSV, FABLE_INPUT)
    body = "".join(canonical_line(r) + "\n" for r in recs)
    summ = json.dumps(summarise(recs), indent=1, ensure_ascii=False) + "\n"
    if a.check:
        same = OUT_JSONL.read_text(encoding="utf-8") == body and OUT_SUMMARY.read_text(encoding="utf-8") == summ
        print("outputs match rebuild" if same else "OUTPUTS DIFFER FROM REBUILD")
        return 0 if same else 2
    OUT_JSONL.parent.mkdir(exist_ok=True)
    OUT_JSONL.write_text(body, encoding="utf-8", newline="\n")
    OUT_SUMMARY.write_text(summ, encoding="utf-8", newline="\n")
    print(summ)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
