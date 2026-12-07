"""Q13 candidate store, Q15 judicial treatment table and Q16 human review queue: one research-layer SQLite store.

RESEARCH LAYER ONLY. This is not the application database, it is not wired into any application or release, and nothing
in it is legally validated. Every table is append-only (SQL triggers refuse UPDATE and DELETE).

Q13  Candidate manifests (schema 2.1) load into `candidate`, keyed by (candidate_id, revision), with state and survivor.
     A manifest must pass the ported acceptance checker before anything is written. Manual-derived (private) statements
     never enter: the loader refuses them, and a CHECK constraint refuses a non-null statement on a private candidate.
     Retired and queued candidates can never feed an output: the only output accessor reads a view that excludes them,
     and re-checks every row in Python.
Q15  Proposition-level treatment edges with type, evidence line, examiner decision and needs_legal_review. Withdrawn
     edges are stored for audit and never shown. OVERRULES and DISAPPROVES edges are never shown: they need legal
     approval, and `legal_approval_id` is constrained to NULL, so that gate is closed in the database itself.
Q16  A work list of queued candidates and flagged edges showing both AI views where they disagree. A decision can be
     recorded only through a Legal Reviewer designation. None is appointed: the designation register is empty, the
     record path raises, and a trigger refuses any row in `review_decision`.

No output here is operational guidance. `operational_feed` exists only to fail: operational use stays behind the formal
legal-authority gates (Legal Reviewer, approval artefacts), which this module does not and cannot open.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterable

from .ports.check_manifests import check_manifest, load_schema

STORE_SCHEMA_VERSION = "research_store.v1"
CANDIDATE_STATES = ("EXTRACTED_NOT_CONSOLIDATED", "AI_REVIEWED_NO_OPEN_FINDING", "AI_REVIEWED_CORRECTED", "HUMAN_REVIEW_QUEUE",
                    "RETIRED_DUPLICATE", "RETIRED_UNSUPPORTED")
# States that may feed a research-edition output. Retired, queued and unconsolidated candidates never do (R3.8 rule 17).
FEED_STATES = ("AI_REVIEWED_NO_OPEN_FINDING", "AI_REVIEWED_CORRECTED")
NEVER_FEED_STATES = tuple(s for s in CANDIDATE_STATES if s not in FEED_STATES)
TREATMENT_TYPES = ("FOLLOWS", "APPLIES", "EXPLAINS", "QUALIFIES", "DISTINGUISHES", "DOUBTS", "DISAPPROVES", "OVERRULES",
                   "CONTRARY_VIEW_EARLIER_CASE_NOT_NOTICED", "LIMITED_TO_FACTS")
GATED_TREATMENT_TYPES = ("OVERRULES", "DISAPPROVES")  # never displayed without legal approval; the gate is closed
EXAMINER_DECISIONS = ("SUPPORTED", "HOLDING_LABEL_DOUBTFUL", "WRONG_TYPE", "NOT_SUPPORTED", "PASSAGE_NOT_COURTS_OWN",
                      "DIFFERENT_STATUTE_OR_FORCE", "NOT_EXAMINED")
LEGAL_REVIEWER_DESIGNATIONS: tuple[str, ...] = ()  # none appointed; there is no API to add one
FORBIDDEN_STORE_PATH_PARTS = ("AUTH-LEDGER", "curated_originals", "Mimamsa-Data", "app")


class StoreRefused(ValueError):
    """Input refused before anything was written."""


class LegalGateClosed(PermissionError):
    """An operation needs legal approval or a Legal Reviewer, which do not exist."""


class LegalReviewerNotAppointed(LegalGateClosed):
    pass


_q = lambda xs: ",".join(f"'{x}'" for x in xs)  # noqa: E731  (constants only, never user input)

DDL = f"""
CREATE TABLE store_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE manifest_load (
  load_id INTEGER PRIMARY KEY, stage TEXT NOT NULL, revision INTEGER NOT NULL, manifest_sha256 TEXT NOT NULL,
  source TEXT NOT NULL, loaded_at TEXT NOT NULL, candidates INTEGER NOT NULL, UNIQUE (stage, revision));
CREATE TABLE candidate (
  candidate_id TEXT NOT NULL, revision INTEGER NOT NULL, stage TEXT NOT NULL, load_id INTEGER NOT NULL REFERENCES manifest_load(load_id),
  state TEXT NOT NULL CHECK (state IN ({_q(CANDIDATE_STATES)})),
  survivor_id TEXT, kind TEXT, modality TEXT, modality_basis TEXT, verdict TEXT,
  disclosure TEXT NOT NULL CHECK (disclosure IN ('PUBLIC_LAW_STATEMENT','PRIVATE_MANUAL_DERIVED')),
  statement TEXT, statement_sha256_16 TEXT NOT NULL, queue_reason TEXT,
  legal_validation TEXT NOT NULL CHECK (legal_validation = 'NONE'),
  record_json TEXT NOT NULL,
  PRIMARY KEY (candidate_id, revision),
  CHECK (disclosure = 'PUBLIC_LAW_STATEMENT' OR statement IS NULL),
  CHECK (state <> 'RETIRED_DUPLICATE' OR (survivor_id IS NOT NULL AND survivor_id <> candidate_id)),
  CHECK (state <> 'RETIRED_UNSUPPORTED' OR survivor_id IS NULL),
  CHECK (state LIKE 'RETIRED%' OR survivor_id = candidate_id));
CREATE VIEW candidate_current AS
  SELECT c.* FROM candidate c JOIN (SELECT candidate_id, MAX(revision) AS r FROM candidate GROUP BY candidate_id) m
  ON c.candidate_id = m.candidate_id AND c.revision = m.r;
CREATE VIEW candidate_feed AS
  SELECT candidate_id, revision, stage, state, kind, modality, modality_basis, verdict, statement, statement_sha256_16
  FROM candidate_current WHERE state IN ({_q(FEED_STATES)}) AND disclosure = 'PUBLIC_LAW_STATEMENT' AND legal_validation = 'NONE';
CREATE TABLE family_load (
  family TEXT PRIMARY KEY, family_sha256 TEXT NOT NULL, source TEXT NOT NULL, loaded_at TEXT NOT NULL, title TEXT);
CREATE TABLE proposition (
  pid TEXT PRIMARY KEY, family TEXT NOT NULL REFERENCES family_load(family), doc_id TEXT NOT NULL, line INTEGER NOT NULL CHECK (line >= 1),
  quote TEXT NOT NULL, passage_is TEXT NOT NULL, court TEXT, year INTEGER, proposition TEXT, record_json TEXT NOT NULL);
CREATE TABLE treatment_edge (
  edge_id TEXT PRIMARY KEY, family TEXT NOT NULL REFERENCES family_load(family),
  status TEXT NOT NULL CHECK (status IN ('KEPT','WITHDRAWN_AFTER_EXAMINATION')),
  type TEXT NOT NULL CHECK (type IN ({_q(TREATMENT_TYPES)}) OR status = 'WITHDRAWN_AFTER_EXAMINATION'),
  type_as_extracted TEXT, from_pid TEXT, to_pid TEXT, to_case TEXT,
  doc_id TEXT, line INTEGER CHECK (line IS NULL OR line >= 1), quote TEXT,
  examiner_decision TEXT NOT NULL CHECK (examiner_decision IN ({_q(EXAMINER_DECISIONS)})),
  examiner_explanation TEXT, examiner_suggested TEXT,
  needs_legal_review INTEGER NOT NULL CHECK (needs_legal_review IN (0, 1)),
  legal_approval_id TEXT CHECK (legal_approval_id IS NULL),
  record_json TEXT NOT NULL,
  CHECK (status = 'WITHDRAWN_AFTER_EXAMINATION' OR (doc_id IS NOT NULL AND line IS NOT NULL AND quote IS NOT NULL)));
CREATE VIEW treatment_feed AS
  SELECT edge_id, family, type, from_pid, to_pid, to_case, doc_id, line, quote, examiner_decision, needs_legal_review
  FROM treatment_edge WHERE status = 'KEPT' AND type NOT IN ({_q(GATED_TREATMENT_TYPES)}) AND legal_approval_id IS NULL;
CREATE TABLE review_decision (
  decision_id INTEGER PRIMARY KEY, item_id TEXT NOT NULL, designation_id TEXT NOT NULL, decision TEXT NOT NULL, recorded_at TEXT NOT NULL);
CREATE TRIGGER review_decision_closed BEFORE INSERT ON review_decision
  BEGIN SELECT RAISE(ABORT, 'no Legal Reviewer is appointed: review decisions cannot be recorded'); END;
"""
for _t in ("store_meta", "manifest_load", "candidate", "family_load", "proposition", "treatment_edge", "review_decision"):
    DDL += (f"CREATE TRIGGER {_t}_no_update BEFORE UPDATE ON {_t} BEGIN SELECT RAISE(ABORT, 'append-only: {_t}'); END;\n"
            f"CREATE TRIGGER {_t}_no_delete BEFORE DELETE ON {_t} BEGIN SELECT RAISE(ABORT, 'append-only: {_t}'); END;\n")


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def candidate_label(state: str) -> str:
    return f"Research candidate, not legally validated ({state.replace('_', ' ').lower()})"


def treatment_label(t: str, needs_review: bool) -> str:
    return (f"Research reading: {t.replace('_', ' ').lower()} (AI-examined{', flagged for legal review' if needs_review else ''}; "
            "not legally validated)")


class ResearchStore:
    def __init__(self, path: str | Path = ":memory:", clock: Callable[[], str] = _now):
        if str(path) != ":memory:":
            parts = set(Path(path).resolve().parts)
            name = Path(path).name.lower()
            if any(p in parts for p in FORBIDDEN_STORE_PATH_PARTS) or name.startswith("mimamsa_b1"):
                raise StoreRefused("the research store may not live in the application tree, AUTH-LEDGER, originals or a B1 database")
        self.db = sqlite3.connect(str(path))
        self.db.execute("PRAGMA foreign_keys = ON")
        self.clock = clock
        if not self.db.execute("SELECT 1 FROM sqlite_master WHERE name = 'candidate'").fetchone():
            self.db.executescript(DDL)
            self.db.execute("INSERT INTO store_meta VALUES ('schema_version', ?), ('layer', 'RESEARCH_ONLY_NOT_APPLICATION')", (STORE_SCHEMA_VERSION,))
            self.db.commit()

    # ---------------- Q13: candidates ----------------
    def load_manifest(self, raw: bytes, source: str) -> dict:
        """Load one sanitised manifest (schema 2.1). Refuses, writing nothing, if the ported acceptance check finds any
        violation, if a private statement is present, or if the same stage and revision was loaded with different bytes."""
        if source.endswith(".private.json"):
            raise StoreRefused("private manifests never enter the store")
        D = json.loads(raw.decode("utf-8"))
        viol = check_manifest(D, load_schema())
        if viol:
            raise StoreRefused(f"manifest fails the acceptance check ({len(viol)} violations), first: {viol[:3]}")
        stage, rev, sha = D["stage"], int(D["revision"]), _sha(raw)
        prior = self.db.execute("SELECT manifest_sha256 FROM manifest_load WHERE stage = ? AND revision = ?", (stage, rev)).fetchone()
        if prior:
            if prior[0] == sha:
                return {"stage": stage, "revision": rev, "loaded": 0, "already_loaded": True}
            raise StoreRefused(f"{stage} revision {rev} already loaded with different bytes; a correction needs a new revision")
        rows = []
        for c in D["candidates"]:
            state = c.get("state") or "EXTRACTED_NOT_CONSOLIDATED"
            if c.get("disclosure") != "PUBLIC_LAW_STATEMENT" and c.get("statement") is not None:
                raise StoreRefused(f"{c['id']}: manual-derived statement present")
            survivor = c["duplicate_of"] if state == "RETIRED_DUPLICATE" else (None if state.startswith("RETIRED") else c["id"])
            rows.append((c["id"], rev, stage, state, survivor, c.get("kind"), c.get("modality"), c.get("modality_basis"), c.get("verdict"),
                         c["disclosure"], c.get("statement") if c["disclosure"] == "PUBLIC_LAW_STATEMENT" else None,
                         c["statement_sha256_16"], c.get("queue_reason"), c["legal_validation"],
                         json.dumps(c, sort_keys=True, ensure_ascii=False)))
        with self.db:
            cur = self.db.execute("INSERT INTO manifest_load (stage, revision, manifest_sha256, source, loaded_at, candidates) VALUES (?,?,?,?,?,?)",
                                  (stage, rev, sha, source, self.clock(), len(rows)))
            self.db.executemany("INSERT INTO candidate VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                                [r[:3] + (cur.lastrowid,) + r[3:] for r in rows])
        return {"stage": stage, "revision": rev, "loaded": len(rows), "already_loaded": False}

    def candidate(self, candidate_id: str) -> dict | None:
        cur = self.db.execute("SELECT * FROM candidate_current WHERE candidate_id = ?", (candidate_id,))
        row = cur.fetchone()
        return dict(zip([d[0] for d in cur.description], row)) if row else None

    def counts_by_state(self) -> dict:
        return dict(self.db.execute("SELECT state, COUNT(*) FROM candidate_current GROUP BY state").fetchall())

    def research_edition_feed(self) -> list[dict]:
        """The only accessor meant for an output. Research edition only: every item is labelled as a research candidate.
        Retired, queued and unconsolidated candidates, and private statements, are excluded in SQL and re-checked here."""
        cur = self.db.execute("SELECT * FROM candidate_feed ORDER BY stage, candidate_id")
        cols = [d[0] for d in cur.description]
        out = []
        for row in cur:
            d = dict(zip(cols, row))
            if d["state"] not in FEED_STATES or d["statement"] is None:
                raise AssertionError(f"feed invariant broken for {d['candidate_id']}")
            d["label"] = candidate_label(d["state"])
            out.append(d)
        return out

    def operational_feed(self, *_args, **_kw):
        raise LegalGateClosed("operational use needs a Legal Reviewer and approval artefacts at the output's tier; none exist")

    # ---------------- Q15: judicial treatment ----------------
    def load_family(self, raw: bytes, source: str) -> dict:
        D = json.loads(raw.decode("utf-8"))
        fam = D["family"]
        if D.get("legal_validation") != "NONE":
            raise StoreRefused(f"{fam}: legal_validation must be NONE")
        sha = _sha(raw)
        prior = self.db.execute("SELECT family_sha256 FROM family_load WHERE family = ?", (fam,)).fetchone()
        if prior:
            if prior[0] == sha:
                return {"family": fam, "already_loaded": True}
            raise StoreRefused(f"{fam} already loaded with different bytes")
        props = [(p["pid"], fam, p["doc_id"], p["line"], p["quote"], p["passage_is"], p.get("court"), p.get("year"), p.get("proposition"),
                  json.dumps(p, sort_keys=True, ensure_ascii=False)) for p in D.get("propositions") or []]
        edges = []
        for t in D.get("treatments") or []:
            ex = t.get("ai_examination") or {"decision": "NOT_EXAMINED"}
            if t.get("type") not in TREATMENT_TYPES:
                raise StoreRefused(f"{t.get('tid')}: unknown treatment type {t.get('type')!r}")
            edges.append((t["tid"], fam, "KEPT", t["type"], t.get("type_as_extracted"), t.get("from_pid"), t.get("to_pid"), t.get("to_case"),
                          t.get("doc_id"), t.get("line"), t.get("quote"), ex["decision"], ex.get("explanation"), None,
                          1 if t.get("needs_legal_review") else 0, None, json.dumps(t, sort_keys=True, ensure_ascii=False)))
        for w in D.get("withdrawn_after_examination") or []:
            edges.append((w["tid"], fam, "WITHDRAWN_AFTER_EXAMINATION", w.get("type_as_extracted") or "UNKNOWN", w.get("type_as_extracted"),
                          w.get("from_pid"), w.get("to_pid"), w.get("to_case"), w.get("doc_id"), w.get("line"), None, w["decision"],
                          w.get("explanation"), w.get("examiner_suggested"), 0, None, json.dumps(w, sort_keys=True, ensure_ascii=False)))
        with self.db:
            self.db.execute("INSERT INTO family_load VALUES (?,?,?,?,?)", (fam, sha, source, self.clock(), D.get("title")))
            self.db.executemany("INSERT INTO proposition VALUES (?,?,?,?,?,?,?,?,?,?)", props)
            self.db.executemany("INSERT INTO treatment_edge VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", edges)
        return {"family": fam, "propositions": len(props), "edges": len(edges), "already_loaded": False}

    def treatment_feed(self) -> list[dict]:
        """Kept edges only, never OVERRULES or DISAPPROVES (legal approval gate closed), each labelled as a research reading."""
        cur = self.db.execute("SELECT * FROM treatment_feed ORDER BY family, edge_id")
        cols = [d[0] for d in cur.description]
        out = []
        for row in cur:
            d = dict(zip(cols, row))
            if d["type"] in GATED_TREATMENT_TYPES:
                raise AssertionError(f"gated edge {d['edge_id']} reached the feed")
            d["label"] = treatment_label(d["type"], bool(d["needs_legal_review"]))
            out.append(d)
        return out

    def treatment_audit(self) -> list[dict]:
        """All edges including withdrawn ones, for audit. Not an output."""
        cur = self.db.execute("SELECT edge_id, family, status, type, type_as_extracted, examiner_decision, needs_legal_review FROM treatment_edge ORDER BY edge_id")
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur]

    def legal_approval_for(self, edge_id: str) -> None:
        """Always None: no approval can exist while no Legal Reviewer is appointed (and the column is constrained to NULL)."""
        return None

    # ---------------- Q16: human review queue ----------------
    def review_worklist(self) -> list[dict]:
        items = []
        for (rec,) in self.db.execute("SELECT record_json FROM candidate_current WHERE state = 'HUMAN_REVIEW_QUEUE' ORDER BY stage, candidate_id"):
            c = json.loads(rec)
            views = []
            for field, pair in (c.get("extractor_disagreement") or {}).items():
                if isinstance(pair, list) and len(pair) == 2 and pair[0] != pair[1]:
                    views.append({"aspect": field, "view_1": {"by": "extractor A", "says": pair[0]}, "view_2": {"by": "extractor B", "says": pair[1]}})
            for fl in c.get("ai_review_flags") or []:
                views.append({"aspect": "examiner finding", "view_1": {"by": "extractors (candidate as recorded)", "says": {
                              k: c.get(k) for k in ("kind", "modality", "modality_basis", "verdict")}},
                              "view_2": {"by": fl.get("reviewer"), "says": fl.get("defect"), "severity": fl.get("severity")}})
            items.append({"item_id": f"candidate:{c['id']}", "subject": "candidate", "id": c["id"], "reason": c.get("queue_reason"),
                          "statement_available": c.get("statement") is not None, "views_disagree": views,
                          "label": candidate_label("HUMAN_REVIEW_QUEUE")})
        cur = self.db.execute("SELECT edge_id, family, type, type_as_extracted, examiner_decision, examiner_explanation, needs_legal_review "
                              "FROM treatment_edge WHERE status = 'KEPT' AND (needs_legal_review = 1 OR type_as_extracted IS NOT NULL "
                              f"OR type IN ({_q(GATED_TREATMENT_TYPES)})) ORDER BY edge_id")
        for eid, fam, typ, ext, dec, expl, nlr in cur.fetchall():
            views = []
            if ext and ext != typ:
                views.append({"aspect": "treatment type", "view_1": {"by": "extractor", "says": ext}, "view_2": {"by": "examiner", "says": typ, "why": expl}})
            if dec == "HOLDING_LABEL_DOUBTFUL":
                views.append({"aspect": "is the passage a holding", "view_1": {"by": "extractor", "says": "HOLDING"},
                              "view_2": {"by": "examiner", "says": dec, "why": expl}})
            reasons = [r for r, on in (("FLAGGED_BY_EXAMINER", nlr), ("RETYPED_BY_EXAMINER", ext and ext != typ),
                                       ("NEGATIVE_TREATMENT_NEEDS_LEGAL_APPROVAL", typ in GATED_TREATMENT_TYPES)) if on]
            items.append({"item_id": f"edge:{eid}", "subject": "treatment_edge", "id": eid, "family": fam, "reason": ";".join(reasons),
                          "views_disagree": views, "label": treatment_label(typ, True)})
        return items

    def record_decision(self, item_id: str, decision: str, designation_id: str | None = None) -> None:
        """Fails closed. Only a Legal Reviewer designation could record a decision, and none is appointed."""
        if not designation_id or designation_id not in LEGAL_REVIEWER_DESIGNATIONS:
            raise LegalReviewerNotAppointed("decisions are recorded only through the Legal Reviewer designation, which is not appointed")
        raise LegalReviewerNotAppointed("unreachable while the designation register is empty")  # pragma: no cover


def load_research_run(store: ResearchStore, read: Callable[[str], bytes | None], stages: Iterable[str], families: Iterable[str]) -> dict:
    """Load the research manifests and treatment families from a reader (see ports/fable_source.py)."""
    from .ports.fable_source import family_path, manifest_path
    out = {"manifests": [], "families": [], "missing": []}
    for s in stages:
        b = read(manifest_path(s))
        (out["manifests"].append(store.load_manifest(b, f"{s}/candidates.json")) if b else out["missing"].append(s))
    for f in families:
        b = read(family_path(f))
        (out["families"].append(store.load_family(b, f"judicial_families/{f}.json")) if b else out["missing"].append(f))
    return out
