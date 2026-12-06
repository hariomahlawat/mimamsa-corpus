"""K1/E1: candidates can only be proposed into an append-only review queue; nothing creates an authoritative edge,
a requirement or an AUTH-LEDGER entry."""
import ast
import inspect
import json
import re
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from evstate import candidates as cd
from evstate import quote_verifier as qv

HERE = Path(__file__).resolve().parents[1]
FIX = HERE / "fixtures" / "fable_e9c5777f"
PILOT = json.loads((FIX / "candidates.json").read_text(encoding="utf-8"))
REF = json.loads((FIX / "VERIFICATION.json").read_text(encoding="utf-8"))
SCHEMA = json.loads((HERE / "schema" / "candidates.v1.schema.json").read_text(encoding="utf-8"))
CLOCK = lambda: "2026-12-07T00:00:00Z"  # noqa: E731
MODEL = cd.Actor("MODEL", "local-model-x")
HUMAN = cd.Actor("HUMAN", "researcher-1")

try:
    import jsonschema
except ImportError:
    jsonschema = None

FORBIDDEN_NAME = re.compile(r"approv|accept|promot|publish|authori[sz]|ledger|finali[sz]|validat|create_edge|add_edge|"
                            r"write_edge|requirement|bind|certif|verify_legal|legal_review", re.I)


def placed_store():
    """A synthetic held store in which every pilot quote sits exactly where its candidate says (structure-level
    reproduction; the real-text reproduction is tests/test_quote_verifier.py::ReproducePilotVerification)."""
    prov, lines = {}, {}
    src = PILOT["sources"]
    for c in PILOT["candidates"]:
        for a in c["authority"]:
            key = (src[a["src"]]["doc_id"], a["provision"])
            prov[key] = prov.get(key, "") + " " + a["quote"]
        for j in c.get("judicial", []):
            lines.setdefault(src[j["src"]]["doc_id"], {}).setdefault(j["line"], []).append(j["quote"])
    docs = {}
    for doc, by_line in lines.items():
        n = max(by_line) + 5
        docs[doc] = "\n".join(" ".join(by_line.get(i, [f"filler {i}"])) for i in range(1, n + 1))
    return qv.InMemoryStore(provisions=prov, documents=docs)


def must(basis="STATUTE", quote="shall report the matter within seven days", **kw):
    d = dict(candidate_id="T-1", kind="DUTY", statement="The officer reports within seven days.", modality="MUST",
             modality_basis=basis, verdict="CONFIRMED_BY_STATUTE",
             authority=(cd.AuthorityQuote("STATUTE", "act-example-2000", "s.5", quote),) if quote else ())
    d.update(kw)
    return cd.KnowledgeCandidate(**d)


EX_STORE = qv.InMemoryStore(provisions={("act-example-2000", "s.5"): "Every officer shall report the matter within seven days."},
                            documents={"sc-2001-example": "\n".join(f"line {i}" for i in range(1, 30)) + "\nthe earlier view is overruled by this Court\n"})


class PilotLoads(unittest.TestCase):
    """K1 acceptance: the 55 pilot candidates load and re-verify."""

    @classmethod
    def setUpClass(cls):
        cls.cands = cd.knowledge_candidates_from_pilot(PILOT)
        cls.q = cd.ReviewQueue(clock=CLOCK)
        cls.verifier = qv.QuoteVerifier(placed_store())
        for c in cls.cands:
            cls.q.propose(c, cd.Actor("PROGRAM", "pilot-loader"), verifier=cls.verifier)

    def test_55_loaded(self):
        self.assertEqual(len(self.cands), 55)
        self.assertEqual(len(self.q.candidate_ids()), 55)
        self.q.verify_integrity()

    def test_checks_incomplete_only_where_manual_anchors_need_the_private_store(self):
        props = [e for e in self.q.entries() if e["op"] == "PROPOSE"]
        no_manual = sum(1 for c in PILOT["candidates"] if not c["manual"])
        self.assertEqual(no_manual, 3)
        self.assertEqual(Counter(e["state"] for e in props),
                         Counter({"CHECKS_INCOMPLETE": 55 - no_manual, "CHECKS_PASSED_AWAITING_REVIEW": no_manual}))
        for e in props:
            not_run = [k for k, v in e["checks"].items() if v["result"] == "NOT_RUN"]
            self.assertEqual(not_run, ["M_manual_anchors"] if e["candidate"]["manual"] else [], e["candidate_id"])

    def test_checks_match_research_verification(self):
        by = {e["candidate_id"]: e["checks"] for e in self.q.entries() if e["op"] == "PROPOSE"}
        for row in REF["rows"]:
            ch = by[row["id"]]
            self.assertEqual(ch["Q_authority_quotes"].get("verified", "0/0"), row["checks"]["Q_quotes"], row["id"])
            self.assertEqual(ch["J_judicial_quotes"].get("verified", "0/0"), row["checks"]["J_judgment_quotes"], row["id"])
            self.assertEqual(ch["D_modality_discipline"]["result"] == "PASS", row["checks"]["D_modality_discipline"], row["id"])

    def test_with_manual_resolver_they_pass_checks_but_await_review(self):
        class Resolver:
            def resolve(self, anchor):
                return {"locator": "private", "unit_sha256_16": "0" * 16, "text": "MUST NOT LEAK"}
        q = cd.ReviewQueue(clock=CLOCK)
        for c in self.cands[:5]:
            e = q.propose(c, HUMAN, verifier=self.verifier, manual=Resolver())
            self.assertEqual(e["state"], "CHECKS_PASSED_AWAITING_REVIEW")
            self.assertNotIn("MUST NOT LEAK", json.dumps(e))
            self.assertTrue(q.display(c.candidate_id).startswith("Research candidate, not validated"))

    def test_without_verifier_mandatory_candidates_are_not_passed(self):
        q = cd.ReviewQueue(clock=CLOCK)
        for c in self.cands:
            e = q.propose(c, HUMAN)
            if c.modality in cd.MANDATORY:
                self.assertEqual(e["checks"]["D_modality_discipline"]["result"], "NOT_RUN", c.candidate_id)
            self.assertNotEqual(e["state"], "CHECKS_PASSED_AWAITING_REVIEW")

    @unittest.skipIf(jsonschema is None, "jsonschema not installed")
    def test_queue_entries_validate(self):
        v = jsonschema.Draft202012Validator(SCHEMA)
        for e in self.q.entries():
            errs = list(v.iter_errors(json.loads(json.dumps(e))))
            self.assertFalse(errs, (e.get("candidate_id"), [x.message for x in errs][:3]))


class ModalityDiscipline(unittest.TestCase):
    def test_manual_only_must_rejected_and_not_appended(self):
        q = cd.ReviewQueue(clock=CLOCK)
        n = len(q.entries())
        for basis in ("MANUAL_COMMENTARY", "MANUAL_ADVICE", "CUSTOM_OR_UNAUTHENTICATED_REGULATION", "ADMINISTRATIVE_DIRECTION",
                      "JUDGMENT", "ADMINISTRATIVE_ORDER_UNDER_RULE"):
            for mod in cd.MANDATORY:
                with self.assertRaises(cd.ModalityDisciplineError, msg=(basis, mod)):
                    q.propose(must(basis=basis, modality=mod, verdict="MANUAL_ONLY"), MODEL)
        self.assertEqual(len(q.entries()), n)

    def test_must_without_quote_rejected(self):
        with self.assertRaises(cd.ModalityDisciplineError):
            cd.ReviewQueue(clock=CLOCK).propose(must(quote=None), HUMAN)

    def test_authenticated_regulation_basis_rejected_while_none_is_authenticated(self):
        c = must(basis="BINDING_REGULATION_AUTHENTICATED",
                 authority=(cd.AuthorityQuote("REGULATION", "regs-army-1987", "r.392", "a quote from the regulation"),))
        with self.assertRaises(cd.ModalityDisciplineError):
            cd.ReviewQueue(clock=CLOCK).propose(c, HUMAN)

    def test_statute_must_with_failing_quote_is_recorded_as_failed(self):
        q = cd.ReviewQueue(clock=CLOCK)
        e = q.propose(must(quote="shall report the matter within eight days"), MODEL, verifier=qv.QuoteVerifier(EX_STORE))
        self.assertEqual(e["state"], "CHECKS_FAILED")
        self.assertEqual(e["checks"]["D_modality_discipline"]["result"], "FAIL")
        self.assertEqual(q.display("T-1"), "Research candidate, not validated (checks failed)")

    def test_statute_must_with_verified_quote_still_only_awaits_review(self):
        q = cd.ReviewQueue(clock=CLOCK)
        e = q.propose(must(), MODEL, verifier=qv.QuoteVerifier(EX_STORE))
        self.assertEqual(e["state"], "CHECKS_PASSED_AWAITING_REVIEW")

    @unittest.skipIf(jsonschema is None, "jsonschema not installed")
    def test_schema_also_rejects_manual_must(self):
        v = jsonschema.Draft202012Validator({"$schema": SCHEMA["$schema"], "$defs": SCHEMA["$defs"], "$ref": "#/$defs/knowledge_candidate"})
        d = cd._as_dict(must())
        self.assertFalse(list(v.iter_errors(d)))
        d["modality_basis"] = "MANUAL_ADVICE"
        self.assertTrue(list(v.iter_errors(d)))


class NoAuthoritativePath(unittest.TestCase):
    def test_queue_states_contain_no_authority(self):
        for s in cd.QUEUE_STATES:
            self.assertNotRegex(s, r"ACCEPT|APPROV|VALIDATED|AUTHORIT|PUBLISH|PROMOT|LEGAL|FINAL|BIND")
        self.assertEqual(set(SCHEMA["$defs"]["queue_state"]["enum"]), set(cd.QUEUE_STATES))

    def test_no_public_operation_named_for_authority(self):
        names = [n for n in dir(cd.ReviewQueue) if not n.startswith("_")]
        names += [n for n, o in vars(cd).items() if not n.startswith("_") and callable(o) and getattr(o, "__module__", "") == cd.__name__]
        bad = [n for n in names if FORBIDDEN_NAME.search(n)]
        self.assertEqual(bad, [])
        writes = {n for n in dir(cd.ReviewQueue) if not n.startswith("_") and callable(getattr(cd.ReviewQueue, n))} - {
            "entries", "candidate_ids", "history", "current", "state_of", "display", "verify_integrity"}
        self.assertEqual(writes, {"propose", "recheck", "record_review_finding", "append_correction", "withdraw"})

    def test_module_writes_only_the_queue_file(self):
        tree = ast.parse(inspect.getsource(cd))
        calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
        opens = [n for n in calls if getattr(n.func, "id", None) == "open"]
        self.assertEqual([n.args[1].value for n in opens], ["a"], "the only file operation allowed is appending to the queue file")
        fs = {"write_text", "write_bytes", "mkdir", "unlink", "rename", "rmtree", "remove", "truncate"}
        self.assertEqual([n.func.attr for n in calls if getattr(n.func, "attr", None) in fs], [])
        src = inspect.getsource(cd) + inspect.getsource(qv)
        self.assertNotRegex(src, r"AUTH-LEDGER/|ledger\.jsonl|relations\.jsonl|requirements?_table")

    def test_queue_refuses_forbidden_locations(self):
        with tempfile.TemporaryDirectory() as d:
            for part in cd.FORBIDDEN_PATH_PARTS:
                p = Path(d) / part / "queue.jsonl"
                p.parent.mkdir()
                with self.assertRaises(cd.QueueIntegrityError):
                    cd.ReviewQueue(p, clock=CLOCK)
                self.assertFalse(p.exists())

    def test_forbidden_fields_cannot_ride_along(self):
        base = cd._as_dict(must())
        for k, v in (("authoritative", True), ("approved", True), ("legal_status", "IN_FORCE"), ("auth_ledger_id", "X"),
                     ("is_requirement", True), ("state", "ACCEPTED")):
            with self.assertRaises(cd.CandidateRejected, msg=k):
                cd.candidate_from_dict({**base, k: v})

    def test_edge_candidate_can_never_be_a_finding(self):
        good = dict(candidate_id="E-1", edge_type="overrules", source_doc_id="sc-2001-example", target_doc_id=None,
                    target_raw_reference="(1999) 1 SCC 1", evidence_doc_id="sc-2001-example",
                    evidence_quote="the earlier view is overruled by this Court", confidence="llm_proposed", evidence_line=30)
        e = cd.EdgeCandidate(**good)
        q = cd.ReviewQueue(clock=CLOCK)
        self.assertEqual(q.propose(e, MODEL, verifier=qv.QuoteVerifier(EX_STORE))["state"], "CHECKS_PASSED_AWAITING_REVIEW")
        for over in ({"is_finding": True}, {"authoritative": True}, {"confidence": "human_verified"}, {"evidence_quote": " "},
                     {"edge_type": "binds"}, {"evidence_line": None}):
            with self.assertRaises(cd.CandidateRejected, msg=over):
                cd.EdgeCandidate(**{**good, **over})

    def test_treatment_candidate_displays_as_research_candidate(self):
        t = cd.TreatmentCandidate("T-9", "sc-2001-example", None, "(1999) 1 SCC 1", "OVERRULES", "overruled",
                                  "the earlier view is overruled by this Court", 30)
        q = cd.ReviewQueue(clock=CLOCK)
        q.propose(t, MODEL, verifier=qv.QuoteVerifier(EX_STORE))
        self.assertEqual(q.display("T-9"), "Research candidate, not validated (checks passed awaiting review)")
        for s in cd.QUEUE_STATES:
            self.assertTrue(cd.display_label(s).startswith("Research candidate, not validated ("))
        with self.assertRaises(cd.CandidateRejected):
            cd.display_label("ACCEPTED")

    def test_review_finding_cannot_pass_a_candidate(self):
        q = cd.ReviewQueue(clock=CLOCK)
        q.propose(must(quote="shall report the matter within eight days"), MODEL, verifier=qv.QuoteVerifier(EX_STORE))
        q.record_review_finding("T-1", HUMAN, "HIGH", "The quoted period does not match the section.")
        self.assertEqual(q.state_of("T-1"), "REVIEW_FINDINGS_RECORDED")
        self.assertNotIn(q.state_of("T-1"), ("CHECKS_PASSED_AWAITING_REVIEW",))


class SourceNeutral(unittest.TestCase):
    def test_model_and_person_face_the_same_checks(self):
        v = qv.QuoteVerifier(EX_STORE)
        a = cd.ReviewQueue(clock=CLOCK).propose(must(), MODEL, verifier=v)
        b = cd.ReviewQueue(clock=CLOCK).propose(must(), HUMAN, verifier=v)
        self.assertEqual((a["checks"], a["state"]), (b["checks"], b["state"]))
        for actor in (MODEL, HUMAN):
            with self.assertRaises(cd.ModalityDisciplineError):
                cd.ReviewQueue(clock=CLOCK).propose(must(basis="MANUAL_ADVICE"), actor)


class AppendOnly(unittest.TestCase):
    def test_correction_appends_and_keeps_history(self):
        q = cd.ReviewQueue(clock=CLOCK)
        v = qv.QuoteVerifier(EX_STORE)
        q.propose(must(quote="shall report the matter within eight days"), MODEL, verifier=v)
        q.append_correction("T-1", must(), HUMAN, "quote corrected to the held text", verifier=v)
        h = q.history("T-1")
        self.assertEqual([e["op"] for e in h], ["PROPOSE", "CORRECTION"])
        self.assertEqual([e["version"] for e in h], [1, 2])
        self.assertIn("eight days", h[0]["candidate"]["authority"][0]["quote"])
        self.assertEqual(q.state_of("T-1"), "CHECKS_PASSED_AWAITING_REVIEW")
        with self.assertRaises(cd.CandidateRejected):
            q.propose(must(), MODEL)

    def test_withdrawn_is_final_for_that_id(self):
        q = cd.ReviewQueue(clock=CLOCK)
        q.propose(must(), MODEL)
        q.withdraw("T-1", HUMAN, "duplicate")
        with self.assertRaises(cd.CandidateRejected):
            q.append_correction("T-1", must(), HUMAN, "try again")

    def test_persisted_queue_detects_tampering(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "queue.jsonl"
            q = cd.ReviewQueue(p, clock=CLOCK)
            q.propose(must(), MODEL)
            q.propose(must(candidate_id="T-2"), MODEL)
            cd.ReviewQueue(p, clock=CLOCK).verify_integrity()  # reload is fine
            lines = p.read_text(encoding="utf-8").splitlines()
            for tampered in (
                    [lines[0], lines[1].replace("seven days", "six days"), lines[2]],  # edited
                    [lines[0], lines[2]],                                            # deleted
                    [lines[0], lines[2], lines[1]],                                  # reordered
                    [lines[0], lines[1].replace("CHECKS_INCOMPLETE", "ACCEPTED").replace("PROPOSED_CHECKS_NOT_RUN", "ACCEPTED"), lines[2]]):
                p.write_text("\n".join(tampered) + "\n", encoding="utf-8")
                with self.assertRaises(cd.QueueIntegrityError):
                    cd.ReviewQueue(p, clock=CLOCK)


class EvidenceSpans(unittest.TestCase):
    TEXT = "Heading\nHeadnote: the editor's summary.\nThe Court holds that the order stands.\n"

    def span(self, quote, role, sid="S1"):
        i = self.TEXT.index(quote)
        return cd.EvidenceSpan(sid, "sc-2001-example", qv.sha256(self.TEXT), i, i + len(quote), self.TEXT.count("\n", 0, i) + 1,
                               self.TEXT.count("\n", 0, i + len(quote)) + 1, quote, qv.sha256(quote), role, "court")

    def test_verify_span(self):
        s = self.span("The Court holds that the order stands.", "COURT_CONCLUSION")
        self.assertEqual(cd.verify_span(s, self.TEXT), [])
        self.assertEqual(cd.verify_span(s, self.TEXT.replace("stands", "falls")), ["TEXT_HASH_MISMATCH"])
        with self.assertRaises(cd.CandidateRejected):
            cd.EvidenceSpan(**{**s.__dict__, "quote_sha256": "0" * 64})

    def test_role_kind_mismatch_fails_checks(self):
        spans = {"H": self.span("Headnote: the editor's summary.", "EDITORIAL_HEADNOTE", "H"),
                 "C": self.span("The Court holds that the order stands.", "COURT_CONCLUSION", "C")}
        q = cd.ReviewQueue(clock=CLOCK)
        ok = cd.PropositionCandidate("P-1", "sc-2001-example", "COURT", "X", "The order stands.", ("C",), "PRESERVES")
        bad = cd.PropositionCandidate("P-2", "sc-2001-example", "COURT", "X", "The order stands.", ("H",), "PRESERVES")
        self.assertEqual(q.propose(ok, MODEL, spans=spans)["state"], "CHECKS_PASSED_AWAITING_REVIEW")
        e = q.propose(bad, MODEL, spans=spans)
        self.assertEqual(e["state"], "CHECKS_FAILED")
        self.assertEqual(e["checks"]["R_role_kind"]["mismatched_spans"], ["H"])


if __name__ == "__main__":
    unittest.main()
