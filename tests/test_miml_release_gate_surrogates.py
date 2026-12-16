"""Gate 3 (R2 pre-check diagnosis, 2026-12-10): lone surrogates in extracted PDF text and internal scan errors.

Root cause reproduced synthetically: a NUL inside a UTF-16 PDF metadata string is emitted by MuPDF as modified UTF-8
(``C0 80``), which PyMuPDF surrogate-escapes to two lone surrogates; gate 2 crashed on ``text.encode("utf-8")``.
Synthetic store and synthetic canary words only (``miml_synthetic``); never the real store, never manual text."""
import os
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_miml_release_gate_pdf as T  # noqa: E402

R, M, S, P, fitz = T.R, T.M, T.S, T.P, T.fitz
SURR = re.compile("[\ud800-\udfff]")


def with_utf16_title(pdf: bytes, title: str) -> bytes:
    """Set the Info /Title as a UTF-16BE hex string (lets a NUL through, as in the affected corpus PDFs)."""
    doc = fitz.open(stream=pdf, filetype="pdf")
    doc.set_metadata({"title": "seed"})
    info = int(doc.xref_get_key(-1, "Info")[1].split()[0])
    doc.xref_set_key(info, "Title", "<FEFF" + title.encode("utf-16-be").hex().upper() + ">")
    out = doc.tobytes()
    doc.close()
    return out


@unittest.skipUnless(T.RUNTIME_OK, "the accepted MuPDF runtime is not installed")
class LoneSurrogates(unittest.TestCase):
    setUp, tearDown = T.PdfGate.setUp, T.PdfGate.tearDown
    canary, clean, put, gate, checks = T.PdfGate.canary, T.PdfGate.clean, T.PdfGate.put, T.PdfGate.gate, T.PdfGate.checks

    def pdf(self, title: str) -> bytes:
        data = with_utf16_title(T.make_pdf([self.clean()]), title)
        meta = [t for _, s, t in R.extract_pdf(data)["segments"] if s == "meta"]
        self.assertTrue(meta and SURR.search(meta[0]), "fixture must yield lone surrogates (the gate 2 crash input)")
        return data

    def test_version_is_gate_5(self):   # gate 4 (owner approval 2026-12-10) superseded gate 3; gate 5 (Codex C2, C3)
        self.assertEqual(R.GATE_VERSION, "miml-release-gate-5")

    def test_metadata_with_lone_surrogates_scans_and_is_counted(self):
        self.put("originals/a.pdf", self.pdf(self.clean(0, 3) + "\x00" + self.clean(3, 6)))
        code, rep = self.gate()
        self.assertEqual(code, "PASS")
        self.assertEqual(rep["gate_version"], "miml-release-gate-5")
        self.assertEqual(rep["pdf"]["lone_surrogates_replaced"], 2)
        self.assertEqual(rep["pdf"]["lone_surrogate_units"], [{"unit": "originals/a.pdf#meta", "replaced": 2}])
        self.assertNotIn("internal_error", rep)

    def test_clean_pdf_reports_zero(self):
        self.put("originals/a.pdf", T.make_pdf([self.clean()]))
        code, rep = self.gate()
        self.assertEqual((code, rep["pdf"]["lone_surrogates_replaced"], rep["pdf"]["lone_surrogate_units"]), ("PASS", 0, []))

    def test_shingle_split_by_a_surrogate_between_words_is_caught(self):
        w = self.canary().split(" ")
        self.put("originals/a.pdf", self.pdf(" ".join(w[:7]) + "\x00" + " ".join(w[7:])))
        code, rep = self.gate()
        self.assertEqual(code, "MIML_GATE_FAILED")
        self.assertIn(("originals/a.pdf#meta", "MANUAL_SHINGLE"), self.checks(rep))
        self.assertEqual(rep["pdf"]["lone_surrogates_replaced"], 2)

    def test_surrogate_inside_a_word_is_caught_by_the_deleted_form_unlike_a_space(self):
        """Gate 3 did not catch this (the replaced form splits the word). Gate 4's deleted representation rejoins it.
        The same split made by a genuine space is still not a manual window (a space is real text, never deleted)."""
        w = self.canary().split(" ")
        mid = w[7][: len(w[7]) // 2], w[7][len(w[7]) // 2:]
        self.put("originals/a.pdf", self.pdf(" ".join(w[:7] + [mid[0] + "\x00" + mid[1]] + w[8:])))
        code_nul, rep_nul = self.gate()
        self.assertEqual(code_nul, "MIML_GATE_FAILED")
        hit = [f for f in rep_nul["findings"] if (f["path"], f["check"]) == ("originals/a.pdf#meta", "MANUAL_SHINGLE")]
        self.assertGreater(len(hit), 0)
        self.assertTrue(all(f["representations"] == ["deleted"] for f in hit))
        self.assertEqual(rep_nul["pdf"]["lone_surrogates_replaced"], 2)
        self.put("originals/a.pdf", with_utf16_title(T.make_pdf([self.clean()]), " ".join(w[:7] + [" ".join(mid)] + w[8:])))
        code_space, rep_space = self.gate()
        self.assertEqual(code_space, "PASS")
        self.assertEqual(rep_space["malformed_text"]["units_scanned_twice"], 0)


@unittest.skipUnless(T.RUNTIME_OK, "the accepted MuPDF runtime is not installed")
class InternalErrorRefuses(unittest.TestCase):
    setUp, tearDown = T.PdfGate.setUp, T.PdfGate.tearDown
    canary, clean, put, gate, checks = T.PdfGate.canary, T.PdfGate.clean, T.PdfGate.put, T.PdfGate.gate, T.PdfGate.checks

    def boom(self):
        real = R._Scanner.stream

        def stream(*a, **k):
            raise RuntimeError("synthetic failure text that must not reach the report")
        R._Scanner.stream = stream
        self.addCleanup(setattr, R._Scanner, "stream", real)

    def test_exception_in_pdf_scan_is_unverified_with_reason(self):
        self.put("originals/a.pdf", T.make_pdf([self.clean()]))
        self.boom()
        code, rep = self.gate()
        self.assertEqual(code, "MIML_GATE_UNVERIFIED")
        self.assertEqual(rep["gate"], "UNVERIFIED")
        self.assertEqual(rep["internal_error"]["type"], "RuntimeError")
        self.assertIn(rep["internal_error"]["phase"], ("scan", "finish"))
        self.assertNotIn("synthetic failure text", str(rep))

    def test_exception_with_findings_still_fails(self):
        (self.tree / "data" / "leak.txt").write_text(self.canary() + "\n", encoding="utf-8")
        self.put("originals/a.pdf", T.make_pdf([self.clean()]))
        self.boom()
        code, rep = self.gate()
        self.assertEqual(code, "MIML_GATE_FAILED")
        self.assertIn(("data/leak.txt", "MANUAL_SHINGLE"), self.checks(rep))
        self.assertEqual(rep["internal_error"]["type"], "RuntimeError")

    def test_cli_exit_is_2_for_internal_error(self):
        self.put("originals/a.pdf", T.make_pdf([self.clean()]))
        self.boom()
        out = self.tree.parent / "rep.json"
        rc = R.main(["--tree", str(self.tree), "--root", str(self.syn["root"]), "--pin", str(self.syn["pin"]),
                     "--pdf-workers", "1", "--out", str(out)])
        self.assertEqual(rc, 2)
        self.assertTrue(out.is_file())


if __name__ == "__main__":
    unittest.main()
