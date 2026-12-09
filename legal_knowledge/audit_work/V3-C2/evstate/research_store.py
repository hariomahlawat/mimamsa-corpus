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
     V3A-04: the treatment export is HELD FROM COMMISSIONING. `treatment_feed()` without an export gate raises
     TreatmentExportHeld. With a gate, an edge is exported only if every binding holds: a verified release (pinned by
     manifest hash), the immutable source bytes (SHA-256 recomputed), the exact quote verbatim at the bound line and
     character offsets of those bytes, the source and target proposition identities, the target document named by SHA-256 in
     the same verified release with its bytes re-hashed (no external-target exception), the loaded family bytes, and the
     final examiner decision SUPPORTED with its examination record hash. Anything unresolved, missing or adverse is held
     with named reasons (`treatment_export_assessment`). Exported items carry the examiner's explanation and every linked
     edge (held, withdrawn or exported), so qualifications and contrary evidence are never dropped; an edge whose
     propositions carry a pending OVERRULES/DISAPPROVES is held. No label calls an unverified edge examined support.
V3A-08: a manifest must also pass strict Draft 2020-12 validation against the corrected schema
     (`evstate/manifest_schema.py`) and the runtime modality rules from `modality_rules.json`, or nothing is written.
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
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Mapping

from . import manifest_schema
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
# V3A-04 treatment export gate. The export is held from commissioning: there is no default gate, no verified release is
# registered anywhere in this package, and exported items always say they are not commissioned.
TREATMENT_EXPORT_COMMISSIONED = False
EXPORTABLE_DECISIONS = ("SUPPORTED",)  # the only final examiner decision that can support an export
ADVERSE_DECISIONS = tuple(d for d in EXAMINER_DECISIONS if d not in EXPORTABLE_DECISIONS)
MIN_QUOTE_CHARS = 25
BINDING_FIELDS = ("release_id", "family_sha256", "source_doc_id", "source_sha256", "line", "char_start", "char_end", "quote_sha256",
                  "from_pid", "from_doc_id", "to_pid", "to_doc_id", "to_doc_sha256", "examiner_decision", "examiner_record_sha256")
FORBIDDEN_STORE_PATH_PARTS = ("AUTH-LEDGER", "curated_originals", "Mimamsa-Data", "app")


class StoreRefused(ValueError):
    """Input refused before anything was written."""


class LegalGateClosed(PermissionError):
    """An operation needs legal approval or a Legal Reviewer, which do not exist."""


class LegalReviewerNotAppointed(LegalGateClosed):
    pass


class TreatmentExportHeld(PermissionError):
    """The treatment export is held from commissioning; it needs an explicit export gate with verified bindings."""


def _canon_sha(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class VerifiedRelease:
    """A release manifest: the immutable source bytes (by SHA-256) each document id names in that release."""
    release_id: str
    documents: Mapping[str, str]

    def manifest_sha256(self) -> str:
        return _canon_sha({"release_id": self.release_id, "documents": dict(self.documents)})


@dataclass(frozen=True)
class TreatmentExportGate:
    """Everything an export must be bound to. A release counts as verified only if its manifest hash is pinned in
    `verified_release_sha256`; source bytes come from `read_source(release_id, doc_id)` and are re-hashed here.
    No gate exists by default and this package registers no verified release."""
    releases: Mapping[str, VerifiedRelease]
    verified_release_sha256: frozenset
    read_source: Callable[[str, str], "bytes | None"]
    bindings: Mapping[str, Mapping] = field(default_factory=dict)


def examiner_record_sha256(record_json: str) -> str:
    """Hash of the stored examination record of an edge (the final examiner decision it carries)."""
    return _canon_sha(json.loads(record_json).get("ai_examination"))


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
CREATE VIEW treatment_kept_unverified AS
  SELECT edge_id, family, type, type_as_extracted, from_pid, to_pid, to_case, doc_id, line, quote, examiner_decision,
         examiner_explanation, needs_legal_review, record_json
  FROM treatment_edge WHERE status = 'KEPT' AND legal_approval_id IS NULL;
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


def treatment_label(t: str, decision: str, needs_review: bool, verified_release: str | None = None) -> str:
    """Only an edge whose quote was verified against released source bytes AND whose final examiner decision is SUPPORTED
    is described as supported; every other edge states its actual decision and that its quote is not verified."""
    t = "negative treatment pending legal approval" if t in GATED_TREATMENT_TYPES else t.replace("_", " ").lower()
    flag = "; flagged for legal review" if needs_review else ""
    if verified_release and decision in EXPORTABLE_DECISIONS:
        return (f"Research reading: {t} (AI examiner decision: supported; quote verified verbatim against source bytes in release "
                f"{verified_release}{flag}; not commissioned; not legally validated)")
    d = "not examined" if decision == "NOT_EXAMINED" else f"AI examiner decision: {decision.replace('_', ' ').lower()}"
    return f"Research reading under review: {t} ({d}; quote not verified against released source bytes{flag}; not legally validated)"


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
        try:  # V3A-08: strict Draft 2020-12 schema and runtime modality rules; an unavailable validator refuses
            strict = manifest_schema.strict_violations(D)
        except manifest_schema.StrictSchemaUnavailable as e:
            raise StoreRefused(f"strict manifest validation unavailable: {e}") from None
        modal = manifest_schema.runtime_modality_violations(D)
        if strict or modal:
            raise StoreRefused(f"manifest fails strict schema or modality rules ({len(strict)} schema, {len(modal)} modality), "
                               f"first: {(strict + modal)[:3]}")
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

    def treatment_feed(self, gate: TreatmentExportGate | None = None) -> list[dict]:
        """Held from commissioning: raises without an export gate. With one, returns only edges whose every binding holds
        (see `treatment_export_assessment`), never OVERRULES or DISAPPROVES, each with its qualifications."""
        if gate is None:
            raise TreatmentExportHeld("the treatment export is held from commissioning; no verified release, source bytes, "
                                      "quote, identity and final-decision bindings were supplied")
        out = []
        for a in self.treatment_export_assessment(gate):
            if not a["exportable"]:
                continue
            if a["type"] in GATED_TREATMENT_TYPES or a["examiner_decision"] not in EXPORTABLE_DECISIONS or a["reasons"] \
                    or not a["binding"]:
                raise AssertionError(f"export invariant broken for {a['edge_id']}")
            item = {k: a[k] for k in ("edge_id", "family", "type", "from_pid", "to_pid", "doc_id", "line", "quote", "examiner_decision",
                                      "examiner_explanation", "needs_legal_review", "binding", "qualifications", "label")}
            item.update(commissioned=TREATMENT_EXPORT_COMMISSIONED, legal_validation="NONE")
            out.append(item)
        return out

    def treatment_export_assessment(self, gate: TreatmentExportGate | None = None) -> list[dict]:
        """Every kept edge with `exportable` and the named reasons it is held. For audit; not an output. Fails closed:
        an edge is exportable only when its reason list is empty."""
        props = {r[0]: {"family": r[1], "doc_id": r[2]} for r in self.db.execute("SELECT pid, family, doc_id FROM proposition")}
        fam_sha = dict(self.db.execute("SELECT family, family_sha256 FROM family_load").fetchall())
        cur = self.db.execute("SELECT * FROM treatment_kept_unverified ORDER BY family, edge_id")
        cols = [d[0] for d in cur.description]
        kept = [dict(zip(cols, r)) for r in cur]
        acur = self.db.execute("SELECT edge_id, status, type, from_pid, to_pid, examiner_decision FROM treatment_edge ORDER BY edge_id")
        acols = [d[0] for d in acur.description]
        every = [dict(zip(acols, r)) for r in acur]
        rows = []
        for e in kept:
            reasons, bound = self._edge_reasons(e, props, fam_sha, gate)
            rows.append({**{k: e[k] for k in ("edge_id", "family", "type", "type_as_extracted", "from_pid", "to_pid", "to_case", "doc_id",
                                             "line", "quote", "examiner_decision", "examiner_explanation", "needs_legal_review")},
                         "reasons": reasons, "binding": bound})
        # Linked edges: every other edge sharing a proposition. A pending OVERRULES/DISAPPROVES on a linked proposition holds
        # the edge; every linked edge is attached as a qualification, with its status, so contrary evidence is never dropped.
        for r in rows:
            linked = {p for p in (r["from_pid"], r["to_pid"]) if p}
            r["_linked"] = [o for o in every if o["edge_id"] != r["edge_id"] and ({o["from_pid"], o["to_pid"]} & linked)]
            for o in r["_linked"]:
                if o["status"] == "KEPT" and o["type"] in GATED_TREATMENT_TYPES:
                    r["reasons"].append(f"NEGATIVE_TREATMENT_PENDING_ON_LINKED_PROPOSITION:{o['edge_id']}")
        held = {r["edge_id"]: r["reasons"] for r in rows if r["reasons"]}
        for r in rows:
            quals = []
            for o in r.pop("_linked"):
                gated = o["type"] in GATED_TREATMENT_TYPES
                status = "WITHDRAWN_AFTER_EXAMINATION" if o["status"] != "KEPT" else ("HELD" if o["edge_id"] in held else "EXPORTED")
                quals.append({"edge_id": o["edge_id"], "status": status,
                              "relation": "NEGATIVE_TREATMENT_PENDING_LEGAL_APPROVAL" if gated else o["type"],
                              "examiner_decision": o["examiner_decision"], "held_reasons": list(held.get(o["edge_id"], []))})
            r["qualifications"] = quals
            r["exportable"] = not r["reasons"]
            if not r["exportable"]:
                r["binding"] = None
            r["label"] = treatment_label(r["type"], r["examiner_decision"], bool(r["needs_legal_review"]),
                                         r["binding"]["release_id"] if r["exportable"] else None)
        return rows

    @staticmethod
    def _edge_reasons(e: dict, props: dict, fam_sha: dict, gate: TreatmentExportGate | None) -> tuple[list[str], dict | None]:
        """Named reasons an edge cannot be exported; empty only if every binding holds."""
        R: list[str] = []
        dec = e["examiner_decision"]
        if e["type"] in GATED_TREATMENT_TYPES:
            R.append("NEGATIVE_TREATMENT_NEEDS_LEGAL_APPROVAL")
        if dec not in EXPORTABLE_DECISIONS:
            R.append(f"EXAMINER_DECISION_{dec}")
        if e["needs_legal_review"]:
            R.append("FLAGGED_FOR_LEGAL_REVIEW")
        if e["type_as_extracted"] and e["type_as_extracted"] != e["type"]:
            R.append("RETYPED_BY_EXAMINER_PENDING_REVIEW")
        src = props.get(e["from_pid"]) if e["from_pid"] else None
        if src is None:
            R.append("SOURCE_PROPOSITION_UNRESOLVED")
        elif src["doc_id"] != e["doc_id"] or src["family"] != e["family"]:
            R.append("SOURCE_PROPOSITION_IDENTITY_MISMATCH")
        tgt = props.get(e["to_pid"]) if e["to_pid"] else None
        if tgt is None:
            R.append("TARGET_UNRESOLVED")
        q = e["quote"] or ""
        if len(q.strip()) < MIN_QUOTE_CHARS:
            R.append("QUOTE_TOO_SHORT")
        if gate is None:
            R.append("NO_EXPORT_GATE_HELD_FROM_COMMISSIONING")
            return R, None
        b = gate.bindings.get(e["edge_id"])
        if not isinstance(b, Mapping):
            R.append("NO_BINDING")
            return R, None
        missing = [f for f in BINDING_FIELDS if b.get(f) is None]
        if missing:
            R.append("BINDING_INCOMPLETE:" + ",".join(missing))
            return R, None
        expect = {"family_sha256": fam_sha.get(e["family"]), "source_doc_id": e["doc_id"], "line": e["line"],
                  "quote_sha256": hashlib.sha256(q.encode("utf-8")).hexdigest(), "from_pid": e["from_pid"],
                  "from_doc_id": src["doc_id"] if src else None, "to_pid": e["to_pid"], "to_doc_id": tgt["doc_id"] if tgt else None,
                  "examiner_decision": dec, "examiner_record_sha256": examiner_record_sha256(e["record_json"])}
        for k, v in expect.items():
            if v is None or b[k] != v or type(b[k]) is not type(v):
                R.append(f"BINDING_MISMATCH:{k}")
        rel = gate.releases.get(b["release_id"])
        if rel is None or rel.release_id != b["release_id"] or rel.manifest_sha256() not in gate.verified_release_sha256:
            R.append("RELEASE_NOT_VERIFIED")
            return R, None
        # Target provenance (Codex differential on 15e0dc42): the target proposition's document must be named, by the bound
        # SHA-256, in the SAME pinned release, and its bytes re-hashed exactly like the source side. No external-target exception.
        if tgt is not None:
            if tgt["doc_id"] not in rel.documents:
                R.append("TARGET_NOT_IN_RELEASE")
            elif rel.documents[tgt["doc_id"]] != b["to_doc_sha256"]:
                R.append("TARGET_NOT_IN_RELEASE_AS_BOUND")
            else:
                traw = gate.read_source(b["release_id"], tgt["doc_id"])
                if traw is None:
                    R.append("TARGET_BYTES_UNAVAILABLE")
                elif hashlib.sha256(traw).hexdigest() != b["to_doc_sha256"]:
                    R.append("TARGET_BYTES_HASH_MISMATCH")
        if rel.documents.get(e["doc_id"]) != b["source_sha256"]:
            R.append("SOURCE_NOT_IN_RELEASE_AS_BOUND")
            return R, None
        raw = gate.read_source(b["release_id"], e["doc_id"])
        if raw is None:
            R.append("SOURCE_BYTES_UNAVAILABLE")
            return R, None
        if hashlib.sha256(raw).hexdigest() != b["source_sha256"]:
            R.append("SOURCE_BYTES_HASH_MISMATCH")
            return R, None
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            R.append("SOURCE_NOT_UTF8")
            return R, None
        lines = text.split("\n")
        ln, cs, ce = b["line"], b["char_start"], b["char_end"]
        if not all(isinstance(x, int) and not isinstance(x, bool) for x in (ln, cs, ce)) or not (1 <= ln <= len(lines)):
            R.append("LOCATOR_OUT_OF_RANGE")
            return R, None
        L = lines[ln - 1][:-1] if lines[ln - 1].endswith("\r") else lines[ln - 1]
        if not (0 <= cs < ce <= len(L)):
            R.append("LOCATOR_OUT_OF_RANGE")
        elif L[cs:ce] != q:
            R.append("QUOTE_NOT_VERBATIM_AT_LOCATOR")
        return R, {**{k: b[k] for k in BINDING_FIELDS}, "release_manifest_sha256": rel.manifest_sha256()}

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
                          "examiner_decision": dec, "views_disagree": views, "label": treatment_label(typ, dec, True)})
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
