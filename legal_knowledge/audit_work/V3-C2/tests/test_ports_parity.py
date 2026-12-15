"""R3.6: each port gives the same results as the research original on the same inputs.

The research originals are read from the pinned commit (ports/fable_source.py), written to a temporary directory
outside the repository and run with `python -I`, exactly as the research run did. Inputs:
  - check_manifests: the ten real research manifests (full parity, no corpus needed);
  - rule_text, verify_candidates, verify_treatments, headnote_scan: synthetic held text written for these tests (it is
    not the text of any instrument, judgment or manual) - parity of behaviour on identical inputs;
  - with MIMAMSA_HELD_CORPUS set: verify_candidates on the real held Army Rules text as well.
"""
import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from evstate.ports import check_manifests as p_cm
from evstate.ports import fable_source as fs
from evstate.ports import headnote_scan as p_hn
from evstate.ports import rule_text as p_rt
from evstate.ports import verify_candidates as p_vc
from evstate.ports import verify_treatments as p_vt

KL = "M_manual/knowledge_lib/"
RESEARCH = [KL + f for f in ("check_manifests.py", "rule_text.py", "verify_candidates.py", "headnote_scan.py", "modality_rules.json",
                             "schema/knowledge_candidate_manifest.v2_1.schema.json")] + ["C_validation/verify_treatments.py"]
HAVE_GIT = fs.read_bytes(KL + "rule_text.py") is not None

RULES_TEXT = """EXAMPLE RULES FOR TESTS
[[page 1]]
1. Short title.
These rules may be called the example rules for tests.

2. Delay reports.
(1)
The officer in charge shall make a report every eight days in the form given in the example appendix.
(2)
A copy of every such report shall be sent to the higher example authority.
(3)
(i)
The higher authority may sanction further detention for a stated period.
(ii)
Any such detention beyond three months shall require the approval of the example government.

NOTES
1. Open or close arrest counts as custody in this example note.

3. Rights of the accused.
(1)
The accused may have a friend present at the example hearing.
(2)
The accused shall not be denied access to the example documents.
[[page 2]]
ORDER
Signed at Example Town on the first day of the example month.

5. Later rule.
The later example rule shall apply to every example case.

6. Omitted.
"""
SECTION = {"number": "5", "status": "in_force", "heading": "Duty", "text": "(1) It shall be the duty of every example officer to report.\n(2) No example officer shall delay the report.", "amendment_history": []}
JUDG_ID = "sc-2001-example-v-example"
JUDG = "\n".join([f"Line {i} of the example judgment, reporter's material." for i in range(1, 11)] + ["HELD: the example headnote says something."] +
                 ["Judgment of the Court was delivered by Example, J."] + [f"Line {i} the court reasons that the example period was exceeded and the trial is bad." for i in range(13, 60)])


def research_dir(tmp: Path) -> Path:
    if not fs.materialise(RESEARCH, tmp):
        raise unittest.SkipTest("research originals not available at the pinned commit")
    return tmp / fs.ROOT


def run_research(script: Path, *args) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-I", str(script), *map(str, args)], capture_output=True, text=True, encoding="utf-8", timeout=300)


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    sys.path.insert(0, str(path.parent))
    try:
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m
    finally:
        sys.path.remove(str(path.parent))


def synthetic_corpus(root: Path) -> Path:
    (root / "text").mkdir(parents=True)
    (root / "sections" / "act-army-1950").mkdir(parents=True)
    (root / "text" / "rules-army-rules-1954.txt").write_text(RULES_TEXT, encoding="utf-8")
    (root / "text" / f"{JUDG_ID}.txt").write_text(JUDG, encoding="utf-8")
    (root / "sections" / "act-army-1950" / "s5.json").write_text(json.dumps(SECTION), encoding="utf-8")
    return root


def cand(cid, **kw):
    c = {"id": cid, "kind": "DUTY", "topic": "Example topic", "statement": "An example statement.", "modality": "MUST", "modality_basis": "RULE",
         "verdict": "CONFIRMED_BY_RULE_TEXT_VERSION_UNRESOLVED", "manual": [],
         "authority": [{"src": "AR", "unit": "r.2(1)", "quote": "The officer in charge shall make a report every eight days"}]}
    c.update(kw)
    return c


CANDIDATES = {"candidates": [
    cand("T-01"),
    cand("T-02", authority=[{"src": "AR", "unit": "r.2(1)", "quote": "Open or close arrest counts as custody"}]),
    cand("T-03", authority=[{"src": "AR", "unit": "r.2", "quote": "The officer in charge shall make a report every eight days"}]),
    cand("T-04", modality="DEFINES", modality_basis="ADMINISTRATIVE_ORDER_UNDER_RULE", verdict="SOURCES_DIFFER_ON_INSTRUMENT",
         authority=[{"src": "ORD", "unit": "r.3", "quote": "Signed at Example Town on the first day"}]),
    cand("T-05", modality_basis="MANUAL_ADVICE", verdict="MANUAL_ONLY", manual=["mml:p1:chIII:para10"]),
    cand("T-06", authority=[{"src": "AR", "unit": "r.2(3)(i)", "quote": "The higher authority may sanction further detention"}]),
    cand("T-07", modality="MAY", authority=[{"src": "AR", "unit": "r.2(3)(i)", "quote": "The higher authority may sanction further detention"}]),
    cand("T-08", modality="MUST_NOT"),
    cand("T-09", modality_basis="STATUTE", verdict="CONFIRMED_BY_STATUTE", authority=[{"src": "AA", "unit": "s.5(1)", "quote": "It shall be the duty of every example officer"}]),
    cand("T-10", modality="MUST_NOT", modality_basis="STATUTE", verdict="CONFIRMED_BY_STATUTE", authority=[{"src": "AA", "unit": "s.5(2)", "quote": "No example officer shall delay the report"}]),
    cand("T-11", modality_basis="STATUTE", verdict="CONFIRMED_BY_STATUTE", authority=[{"src": "AA", "unit": "s.9", "quote": "It shall be the duty"}]),
    cand("T-12", modality="CONSEQUENCE", modality_basis="JUDGMENT", verdict="CONFIRMED_BY_JUDGMENT", authority=[],
         judicial=[{"doc_id": JUDG_ID, "line": 20, "quote": "the court reasons that the example period was exceeded", "effect": "HOLDS"}]),
    cand("T-13", modality="CONSEQUENCE", modality_basis="JUDGMENT", verdict="CONFIRMED_BY_JUDGMENT", authority=[],
         judicial=[{"doc_id": JUDG_ID, "line": 2, "quote": "the court reasons that the example period", "effect": "HOLDS"}]),
    cand("T-14", authority=[{"src": "AR", "unit": "r.4", "quote": "anything at all here"}]),
    cand("T-15", authority=[{"src": "AR", "unit": "r.6", "quote": "Omitted"}]),
    cand("T-16", modality_basis="BINDING_REGULATION_AUTHENTICATED"),
    cand("T-17", verdict="MANUAL_ONLY"),
    cand("T-19", authority=[{"src": "AR", "unit": "r.3(2)", "quote": "The accused shall not be denied access"}], modality="MUST_NOT"),
    cand("T-18", links=[{"type": "PRECONDITION_OF", "target": "AR:r.3(1)"}, {"type": "BOGUS", "target": "AR:r.3"}]),
    cand("T-01"),
]}


@unittest.skipUnless(HAVE_GIT, "git object for the research commit not available")
class CheckManifestsParity(unittest.TestCase):
    def test_ten_real_manifests_identical_output_and_zero_violations(self):
        with tempfile.TemporaryDirectory() as d:
            r = research_dir(Path(d))
            fs.materialise([fs.manifest_path(s) for s in fs.MANIFESTS], Path(d))
            files = sorted(str(p) for p in (r / "M_manual").glob("*/candidates.json"))
            self.assertEqual(len(files), 10)
            res = run_research(r / KL / "check_manifests.py")
            self.assertEqual(res.returncode, 0, res.stderr)
            port_lines = []
            for f in files:
                D = json.loads(Path(f).read_text(encoding="utf-8"))
                out = p_cm.check_manifest(D)
                self.assertEqual(out, [], f)
                port_lines.append(p_cm.report_line(Path(f).parent.name, D, out))
            self.assertEqual(res.stdout.splitlines(), port_lines)

    def test_violations_identical_on_broken_manifests(self):
        D = json.loads(fs.read_bytes(fs.manifest_path("pilot_arrest_custody")))
        c0, c1 = D["candidates"][0], D["candidates"][1]
        c0["legal_validation"] = "APPROVED"
        c1["disclosure"], c1["statement"] = "PRIVATE_MANUAL_DERIVED", "leaked words"
        D["candidates"][2]["state"], D["candidates"][2]["duplicate_of"] = "RETIRED_DUPLICATE", "NO-999"
        D["candidates"][3]["id"] = "bad id"
        with tempfile.TemporaryDirectory() as d:
            r = research_dir(Path(d))
            f = Path(d) / "x" / "candidates.json"
            f.parent.mkdir()
            f.write_text(json.dumps(D), encoding="utf-8")
            res = run_research(r / KL / "check_manifests.py", f)
            out = p_cm.check_manifest(D)
            self.assertEqual(res.returncode, 1)
            self.assertEqual(res.stdout.strip(), p_cm.report_line("x", D, out))
            self.assertGreaterEqual(len(out), 5)


@unittest.skipUnless(HAVE_GIT, "git object for the research commit not available")
class RuleTextParity(unittest.TestCase):
    def test_same_boundaries_and_answers(self):
        with tempfile.TemporaryDirectory() as d:
            ref = load_module(research_dir(Path(d)) / KL / "rule_text.py", "research_rule_text")
        a, b = ref.Rules(RULES_TEXT), p_rt.Rules(RULES_TEXT)
        self.assertEqual(a.rules, b.rules)
        self.assertEqual(a.not_located, b.not_located)
        probes = [(u, q) for u in ("r.1", "r.2", "r.2(1)", "r.2(2)", "r.2(3)", "r.2(3)(ii)", "r.2(4)", "r.3(2)", "r.4", "r.5", "r.6", "rule 2")
                  for q in ("shall make a report every eight days", "Open or close arrest", "shall require the approval", "", "Signed at Example Town")]
        for u, q in probes:
            self.assertEqual(a.contains(u, q), b.contains(u, q), (u, q))


@unittest.skipUnless(HAVE_GIT, "git object for the research commit not available")
class VerifyCandidatesParity(unittest.TestCase):
    def _both(self, corpus: Path, cands: dict, d: Path) -> tuple[dict, dict]:
        r = research_dir(d / "r")
        cf = d / "c.json"
        cf.write_text(json.dumps(cands), encoding="utf-8")
        res = run_research(r / KL / "verify_candidates.py", "--corpus", corpus, "--candidates", cf, "--out", d / "research.json")
        self.assertIn(res.returncode, (0, 1), res.stderr)
        with contextlib.redirect_stdout(io.StringIO()):
            rc = p_vc.main(["--corpus", str(corpus), "--candidates", str(cf), "--out", str(d / "port.json")])
        self.assertEqual(rc, res.returncode)
        return (json.loads((d / "research.json").read_text(encoding="utf-8")), json.loads((d / "port.json").read_text(encoding="utf-8")))

    def test_synthetic_identical(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            ref, port = self._both(synthetic_corpus(d / "corpus"), CANDIDATES, d)
            self.assertEqual(ref, port)
            self.assertGreater(port["passed"], 0)
            self.assertLess(port["passed"], port["candidates"])  # the inputs exercise both outcomes

    @unittest.skipUnless(os.environ.get("MIMAMSA_HELD_CORPUS"), "set MIMAMSA_HELD_CORPUS for the real held text")
    def test_real_held_text_identical(self):
        with tempfile.TemporaryDirectory() as d:
            ref, port = self._both(Path(os.environ["MIMAMSA_HELD_CORPUS"]), CANDIDATES, Path(d))
            self.assertEqual(ref, port)


@unittest.skipUnless(HAVE_GIT, "git object for the research commit not available")
class VerifyTreatmentsParity(unittest.TestCase):
    def test_synthetic_identical(self):
        q = "the court reasons that the example period was exceeded"
        fam = {"family": "FX", "title": "Example family", "legal_validation": "NONE", "anchors_read": [],
               "propositions": [{"pid": "FX-P1", "doc_id": JUDG_ID, "line": 20, "quote": q, "passage_is": "HOLDING", "court": "SC-2"},
                                {"pid": "FX-P2", "doc_id": JUDG_ID, "line": 21, "quote": q, "passage_is": "OBITER"},
                                {"pid": "FX-P3", "doc_id": JUDG_ID, "line": 22, "quote": "short", "passage_is": "HOLDING"},
                                {"pid": "FX-P4", "doc_id": "acq:example", "line": 2, "quote": "reporter's material in the headnote area", "passage_is": "HOLDING"},
                                {"pid": "FX-P5", "doc_id": "sc-none", "line": 1, "quote": q, "passage_is": "HOLDING"}],
               "treatments": [{"tid": "FX-T1", "from_pid": "FX-P1", "to_pid": "FX-P2", "type": "FOLLOWS", "doc_id": JUDG_ID, "line": 20, "quote": q},
                              {"tid": "FX-T2", "from_pid": "FX-P2", "to_pid": "FX-P1", "type": "FOLLOWS", "doc_id": JUDG_ID, "line": 21, "quote": q},
                              {"tid": "FX-T3", "from_pid": "FX-P1", "to_case": "Some case", "type": "OVERRULES", "doc_id": JUDG_ID, "line": 25, "quote": q},
                              {"tid": "FX-T4", "from_pid": "FX-P9", "type": "MAYBE", "doc_id": JUDG_ID, "line": 20, "quote": q}],
               "amendments": [], "missing": ["x"], "unresolved": []}
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            corpus = synthetic_corpus(d / "corpus")
            acq = d / "acq"
            acq.mkdir()
            (acq / "example-1.txt").write_text("Title\nreporter's material in the headnote area\nJUDGMENT\nbody", encoding="utf-8")
            fin = d / "FX.json"
            fin.write_text(json.dumps(fam), encoding="utf-8")
            r = research_dir(d / "r")
            res = run_research(r / "C_validation" / "verify_treatments.py", "--corpus", corpus, "--acquired", acq, "--in", fin,
                               "--out-dir", d / "ro", "--report", d / "rr.json")
            self.assertEqual(res.returncode, 0, res.stderr)
            with contextlib.redirect_stdout(io.StringIO()):
                rc = p_vt.main(["--corpus", str(corpus), "--acquired", str(acq), "--in", str(fin), "--out-dir", str(d / "po"),
                                "--report", str(d / "pr.json")])
            self.assertEqual(rc, 0)
            self.assertEqual((d / "rr.json").read_text(encoding="utf-8"), (d / "pr.json").read_text(encoding="utf-8"))
            self.assertEqual((d / "ro" / "FX.json").read_text(encoding="utf-8"), (d / "po" / "FX.json").read_text(encoding="utf-8"))
            failed = {x["id"] for x in json.loads((d / "pr.json").read_text(encoding="utf-8"))["families"]["FX"]["failed"]}
            self.assertEqual(failed, {"FX-P3", "FX-P4", "FX-P5", "FX-T2", "FX-T4"})


@unittest.skipUnless(HAVE_GIT, "git object for the research commit not available")
class HeadnoteScanParity(unittest.TestCase):
    def test_synthetic_identical(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            corpus = synthetic_corpus(d / "corpus")
            (corpus / "text" / "sc-2002-plain.txt").write_text("\n".join(f"line {i}" for i in range(40)), encoding="utf-8")
            k = d / "knowledge" / "stage_x"
            k.mkdir(parents=True)
            C = {"candidates": [{"id": "X-01", "state": "AI_REVIEWED_NO_OPEN_FINDING", "judicial": [{"doc_id": JUDG_ID, "line": 5}, {"doc_id": JUDG_ID, "line": 30}]},
                                {"id": "X-02", "state": "RETIRED_DUPLICATE", "judicial": [{"doc_id": JUDG_ID, "line": 3}]},
                                {"id": "X-03", "state": None, "judicial": [{"doc_id": "sc-2002-plain", "line": 3}, {"doc_id": "sc-missing", "line": 1}]}]}
            (k / "candidates.private.json").write_text(json.dumps(C), encoding="utf-8")
            r = research_dir(d / "r")
            res = run_research(r / KL / "headnote_scan.py", "--corpus", corpus, "--knowledge", d / "knowledge", "--out", d / "r.json")
            self.assertEqual(res.returncode, 0, res.stderr)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(p_hn.main(["--corpus", str(corpus), "--knowledge", str(d / "knowledge"), "--out", str(d / "p.json")]), 0)
            self.assertEqual((d / "r.json").read_text(encoding="utf-8"), (d / "p.json").read_text(encoding="utf-8"))
            rep = json.loads((d / "p.json").read_text(encoding="utf-8"))
            self.assertEqual(rep["stages"]["stage_x"]["flagged_in_headnote"], 1)


class VendoredRulesFile(unittest.TestCase):
    def test_vendored_files_are_the_research_files(self):
        import hashlib
        prov = json.loads((Path(__file__).resolve().parents[1] / "fixtures" / "fable_9eb55bd5" / "PROVENANCE.json").read_text(encoding="utf-8"))
        for name, meta in prov["files"].items():
            local = (Path(__file__).resolve().parents[1] / "fixtures" / "fable_9eb55bd5" / name).read_bytes()
            self.assertEqual(hashlib.sha256(local).hexdigest(), meta["sha256"], name)
            if HAVE_GIT:
                self.assertEqual(fs.read_bytes(meta["source_path"]), local, name)


if __name__ == "__main__":
    unittest.main()
