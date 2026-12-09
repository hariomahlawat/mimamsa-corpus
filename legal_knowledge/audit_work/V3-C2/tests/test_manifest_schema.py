"""V3A-08: every C2 schema passes strict Draft 2020-12 `check_schema`; the corrected manifest schema and the runtime
modality rules agree on positive and negative modality/status records; the research store refuses what either refuses.

Requires `jsonschema` (the strict path fails closed without it, so these tests do not skip silently)."""
import copy
import dataclasses
import hashlib
import json
import unittest
from pathlib import Path

import jsonschema

from evstate import candidates as cd
from evstate import manifest_schema as ms
from evstate import research_store as rs
from evstate.ports import check_manifests as p_cm

HERE = Path(__file__).resolve().parents[1]
RULES = json.loads(ms.MODALITY_RULES.read_text(encoding="utf-8"))
STATES = ("EXTRACTED_NOT_CONSOLIDATED", "AI_REVIEWED_NO_OPEN_FINDING", "AI_REVIEWED_CORRECTED", "HUMAN_REVIEW_QUEUE",
          "RETIRED_DUPLICATE", "RETIRED_UNSUPPORTED")


def cand(cid="XX-01", basis="STATUTE", modality="MAY", state="AI_REVIEWED_NO_OPEN_FINDING", **kw):
    st = "A synthetic public statement used only for schema tests."
    c = {"id": cid, "kind": "POWER", "topic": "synthetic", "modality": modality, "modality_basis": basis, "verdict": "FOLLOWS_FROM_STATUTE_TEXT",
         "disclosure": "PUBLIC_LAW_STATEMENT", "statement": st, "statement_sha256_16": hashlib.sha256(st.encode()).hexdigest()[:16],
         "authority": [{"src": "AA", "unit": "s.1", "quote": "a synthetic quote of sufficient length for tests"}],
         "judicial": [], "manual": [], "state": state, "legal_validation": "NONE", "links": [], "duplicate_of": None, "queue_reason": None}
    c.update(kw)
    return c


def manifest(*cands, revision=1):
    cs = list(cands) or [cand()]
    counts = {}
    for c in cs:
        k = c.get("state") or "EXTRACTED_NOT_CONSOLIDATED"
        counts[k] = counts.get(k, 0) + 1
    return {"stage": "synthetic_stage", "format": 2, "revision": revision, "counts_by_state": counts, "counts": {}, "candidates": cs}


class StrictSchemas(unittest.TestCase):
    def test_every_c2_schema_passes_draft_2020_12_check_schema(self):
        files = sorted((HERE / "schema").glob("*.json"))
        self.assertIn(ms.C2_SCHEMA, files)
        for f in files:
            with self.subTest(schema=f.name):
                S = json.loads(f.read_text(encoding="utf-8"))
                self.assertEqual(S.get("$schema"), "https://json-schema.org/draft/2020-12/schema")
                jsonschema.Draft202012Validator.check_schema(S)

    def test_vendored_research_schema_is_the_invalid_one_and_is_never_the_strict_schema(self):
        """The pinned fixture stays byte-identical (provenance); it is the structurally invalid document Codex found."""
        S = json.loads(ms.FIXTURE_SCHEMA.read_text(encoding="utf-8"))
        with self.assertRaises(jsonschema.SchemaError) as cm:
            jsonschema.Draft202012Validator.check_schema(S)
        self.assertIn("modality_basis", "/".join(str(p) for p in cm.exception.absolute_path))
        self.assertNotEqual(ms.C2_SCHEMA, ms.FIXTURE_SCHEMA)
        prov = json.loads((ms.FIXTURE_SCHEMA.parent / "PROVENANCE.json").read_text(encoding="utf-8"))
        self.assertEqual(hashlib.sha256(ms.FIXTURE_SCHEMA.read_bytes()).hexdigest(),
                         prov["files"][ms.FIXTURE_SCHEMA.name]["sha256"])

    def test_committed_corrected_schema_equals_rebuild(self):
        self.assertEqual(ms.main(["--check"]), 0)

    def test_corrected_enum_is_the_rules_bases(self):
        S = json.loads(ms.C2_SCHEMA.read_text(encoding="utf-8"))
        props = S["$defs"]["candidate"]["properties"]
        self.assertEqual(props["modality_basis"]["enum"], list(RULES["bases"]))
        self.assertEqual(set(props["modality"]["enum"]), set(RULES["modalities"]))
        self.assertEqual(props["legal_validation"], {"const": "NONE"})


class ModalityStatusParity(unittest.TestCase):
    """Strict schema, runtime rules and the research store give the same answer on every record."""

    def both(self, c):
        D = manifest(c)
        return not ms.strict_violations(D), not ms.runtime_modality_violations(D)

    def test_full_basis_by_modality_grid(self):
        n_pos = n_neg = 0
        for basis, spec in RULES["bases"].items():
            for mod in RULES["modalities"]:
                with self.subTest(basis=basis, modality=mod):
                    strict, runtime = self.both(cand(basis=basis, modality=mod))
                    expected = mod in spec["allowed_modalities"]
                    self.assertEqual(strict, expected)
                    self.assertEqual(runtime, expected)
                    n_pos += expected
                    n_neg += not expected
        self.assertGreater(n_pos, 20)
        self.assertGreater(n_neg, 20)

    def test_negative_records(self):
        bad = {"unknown basis": cand(basis="SERVICE_PRACTICE"), "unknown modality": cand(modality="SHALL"),
               "judgment MUST": cand(basis="JUDGMENT", modality="MUST"), "manual MUST_NOT": cand(basis="MANUAL_ADVICE", modality="MUST_NOT"),
               "commentary MAY": cand(basis="MANUAL_COMMENTARY", modality="MAY"),
               "legal_validation approved": cand(legal_validation="APPROVED"), "unknown state": cand(state="LEGALLY_VALIDATED"),
               "missing basis": {k: v for k, v in cand().items() if k != "modality_basis"}}
        for name, c in bad.items():
            with self.subTest(name):
                D = manifest(c)
                self.assertTrue(ms.strict_violations(D), name)
                if name != "missing basis":
                    self.assertTrue(ms.runtime_modality_violations(D), name)

    def test_positive_status_records(self):
        for st in ("EXTRACTED_NOT_CONSOLIDATED", "AI_REVIEWED_NO_OPEN_FINDING", "AI_REVIEWED_CORRECTED", "HUMAN_REVIEW_QUEUE"):
            with self.subTest(state=st):
                self.assertEqual(self.both(cand(state=st)), (True, True))

    def test_the_port_alone_misses_a_disallowed_pair_and_the_store_refuses_it(self):
        D = manifest(cand(basis="JUDGMENT", modality="MUST"))
        self.assertEqual(p_cm.check_manifest(copy.deepcopy(D)), [])  # research checker: dict-key membership only
        s = rs.ResearchStore()
        with self.assertRaises(rs.StoreRefused):
            s.load_manifest(json.dumps(D).encode("utf-8"), "synthetic/candidates.json")
        self.assertEqual(s.db.execute("SELECT COUNT(*) FROM candidate").fetchone()[0], 0)
        ok = manifest(cand(basis="JUDGMENT", modality="INTERPRETS"))
        self.assertEqual(s.load_manifest(json.dumps(ok).encode("utf-8"), "synthetic/candidates.json")["loaded"], 1)

    def test_strict_path_fails_closed_without_a_validator(self):
        orig = ms._validator
        try:
            def unavailable():
                raise ms.StrictSchemaUnavailable("simulated")
            ms._validator = unavailable
            with self.assertRaises(rs.StoreRefused):
                rs.ResearchStore().load_manifest(json.dumps(manifest()).encode("utf-8"), "synthetic/candidates.json")
        finally:
            ms._validator = orig


class KnowledgeCandidateSchemaParity(unittest.TestCase):
    """candidates.v1 (K1) schema vs runtime admission on MUST / MUST_NOT discipline. Known, intended difference: the
    schema cannot see the (empty) register of authenticated regulations, so admission alone rejects that basis."""

    def test_mandatory_discipline_grid(self):
        S = json.loads((HERE / "schema" / "candidates.v1.schema.json").read_text(encoding="utf-8"))
        v = jsonschema.Draft202012Validator({"$schema": S["$schema"], "$defs": S["$defs"], "$ref": "#/$defs/knowledge_candidate"})
        base = cd.KnowledgeCandidate(candidate_id="T-1", kind="DUTY", statement="A synthetic duty statement for tests.", modality="MUST",
                                     modality_basis="STATUTE", verdict="CONFIRMED_BY_STATUTE",
                                     authority=(cd.AuthorityQuote("STATUTE", "act-example-2000", "s.5", "shall do the synthetic thing"),))
        for basis in cd.MODALITY_BASES:
            for mod in cd.MODALITIES:
                with self.subTest(basis=basis, modality=mod):
                    c = dataclasses.replace(base, modality=mod, modality_basis=basis)
                    schema_ok = not list(v.iter_errors(cd._as_dict(c)))
                    try:
                        cd.admit(c)
                        runtime_ok = True
                    except cd.CandidateRejected:
                        runtime_ok = False
                    if basis == "BINDING_REGULATION_AUTHENTICATED":
                        self.assertTrue(schema_ok)
                        self.assertFalse(runtime_ok)
                    else:
                        self.assertEqual(schema_ok, runtime_ok)


if __name__ == "__main__":
    unittest.main()
