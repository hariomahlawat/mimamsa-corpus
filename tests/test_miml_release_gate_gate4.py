"""Gate 4 (owner approval 2026-12-10): units with malformed characters are scanned in two representations
(malformed characters replaced by U+FFFD, and deleted) and the findings are the union.

Synthetic adverse cases only: synthetic store (``miml_synthetic``), synthetic canary words, synthetic public text.
Never the real store, never manual text. PDF fixtures carry a NUL inside a UTF-16 /Title, which MuPDF + PyMuPDF turn
into two lone surrogates (the mkr2e corpus case); text fixtures carry invalid UTF-8 bytes or U+FFFD."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_miml_release_gate_pdf as T  # noqa: E402
from test_miml_release_gate_surrogates import with_utf16_title  # noqa: E402

R, M = T.R, T.M
FFFD = chr(0xFFFD)
BAD = b"\xed\xa0\x80"           # an encoded lone surrogate (CESU-8): invalid UTF-8


class _Base(unittest.TestCase):
    setUp, tearDown = T.PdfGate.setUp, T.PdfGate.tearDown
    canary, clean, put, checks = T.PdfGate.canary, T.PdfGate.clean, T.PdfGate.put, T.PdfGate.checks

    def gate(self, **kw):
        return T.PdfGate.gate(self, **kw)

    def w(self, a=10, b=24) -> list[str]:
        return self.words[a:b]

    def title_pdf(self, title: str) -> bytes:
        return with_utf16_title(T.make_pdf([self.clean()]), title)

    def hits(self, rep, path, check="MANUAL_SHINGLE") -> list[dict]:
        return [f for f in rep["findings"] if (f["path"], f["check"]) == (path, check)]

    @staticmethod
    def split(word: str, sep: str) -> str:
        return word[: len(word) // 2] + sep + word[len(word) // 2:]


@unittest.skipUnless(T.RUNTIME_OK, "the accepted MuPDF runtime is not installed")
class TwoRepresentations(_Base):
    def test_version(self):     # gate 5 (Codex C2, C3) keeps every gate 4 behaviour tested here
        self.assertEqual(R.GATE_VERSION, "miml-release-gate-5")

    # ---------------------------------------------------------------- PDF (lone surrogates)
    def test_in_word_surrogate_splitting_a_shingle_is_now_caught(self):
        w = self.w()
        self.put("originals/a.pdf", self.title_pdf(" ".join(w[:7] + [self.split(w[7], "\x00")] + w[8:])))
        code, rep = self.gate()
        self.assertEqual(code, "MIML_GATE_FAILED")
        hit = self.hits(rep, "originals/a.pdf#meta")
        self.assertGreater(len(hit), 0)
        self.assertTrue(all(f["representations"] == ["deleted"] for f in hit))
        mt = rep["malformed_text"]
        self.assertEqual((mt["units_scanned_twice"], mt["pdf_streams_malformed"]), (1, 1))
        self.assertEqual(mt["findings_only_in_deleted"], len(hit))

    def test_surrogate_after_whitespace_never_joins_words_and_is_not_double_counted(self):
        """'word<sp><surr>word': the deleted form is 'word word' (two words), so both forms carry the same windows;
        the shingle is reported ONCE, with both representations."""
        w = self.w()
        self.put("originals/a.pdf", self.title_pdf(" ".join(w[:7]) + " \x00" + " ".join(w[7:])))
        code, rep = self.gate()
        self.assertEqual(code, "MIML_GATE_FAILED")
        hit = self.hits(rep, "originals/a.pdf#meta")
        self.assertEqual(len(hit), 1)
        self.assertEqual(hit[0]["representations"], ["deleted", "replaced"])
        self.assertEqual((rep["malformed_text"]["findings_in_both"], rep["malformed_text"]["findings_only_in_deleted"]), (1, 0))

    def test_surrogate_used_as_the_only_separator_is_still_caught_by_the_replaced_form(self):
        """'word<surr>word' with no space: the deleted form joins the two words, but the union keeps the replaced
        form's finding, so the second representation can never relax gate 3."""
        w = self.w()
        self.put("originals/a.pdf", self.title_pdf(" ".join(w[:7]) + "\x00" + " ".join(w[7:])))
        code, rep = self.gate()
        self.assertEqual(code, "MIML_GATE_FAILED")
        hit = self.hits(rep, "originals/a.pdf#meta")
        self.assertGreater(len(hit), 0)
        self.assertTrue(all("replaced" in f["representations"] for f in hit))

    # ---------------------------------------------------------------- text units (invalid UTF-8 / U+FFFD)
    def text_case(self, data: bytes):
        (self.tree / "data" / "t.txt").write_bytes(data)
        return self.gate()

    def test_text_unit_invalid_utf8_inside_a_word_is_caught_by_the_deleted_form(self):
        w = self.w()
        mid = w[7][: len(w[7]) // 2].encode() + BAD + w[7][len(w[7]) // 2:].encode()
        code, rep = self.text_case(" ".join(w[:7]).encode() + b" " + mid + b" " + " ".join(w[8:]).encode() + b"\n")
        self.assertEqual(code, "MIML_GATE_FAILED")
        hit = self.hits(rep, "data/t.txt")
        self.assertGreater(len(hit), 0)
        self.assertTrue(all(f["representations"] == ["deleted"] for f in hit))
        self.assertEqual(rep["malformed_text"]["text_units_malformed"], 1)

    def test_text_unit_with_a_genuine_fffd_inside_a_word_is_caught(self):
        w = self.w()
        code, rep = self.text_case(" ".join(w[:7] + [self.split(w[7], FFFD)] + w[8:]).encode("utf-8") + b"\n")
        self.assertEqual(code, "MIML_GATE_FAILED")
        hit = self.hits(rep, "data/t.txt")
        self.assertGreater(len(hit), 0)                      # gate 5: never vacuous
        self.assertTrue(all(f["representations"] == ["deleted"] for f in hit))

    def test_text_unit_between_word_invalid_byte_after_space_once_in_both(self):
        w = self.w()
        code, rep = self.text_case(" ".join(w[:7]).encode() + b" " + BAD + " ".join(w[7:]).encode() + b"\n")
        self.assertEqual(code, "MIML_GATE_FAILED")
        hit = self.hits(rep, "data/t.txt")
        self.assertEqual(len(hit), 1)
        self.assertEqual(hit[0]["representations"], ["deleted", "replaced"])

    def test_nine_gram_passage_split_in_a_word_fails_by_the_deleted_form(self):
        w = self.words[100:150]                                   # 50 synthetic manual words: a PASSAGE when intact
        data = (" ".join(w[:25]) + " " + self.split(w[25], FFFD) + " " + " ".join(w[26:]) + "\n").encode("utf-8")
        code, rep = self.text_case(data)
        self.assertEqual(code, "MIML_GATE_FAILED")
        f9 = self.hits(rep, "data/t.txt", "MANUAL_PASSAGE_9GRAM")
        self.assertEqual(len(f9), 1)
        self.assertEqual(f9[0]["representations"], ["deleted"])  # the replaced form has two runs, each < 40 words

    # ---------------------------------------------------------------- unchanged behaviour
    def test_genuine_separators_behave_as_before_scanned_once(self):
        w = self.w()
        for sep in ("\t", " ", " - ", "—", "  "):
            with self.subTest(sep=repr(sep)):
                code, rep = self.text_case((w[0] + sep + " ".join(w[1:])).encode("utf-8") + b"\n")
                self.assertEqual(code, "MIML_GATE_FAILED")
                self.assertTrue(self.hits(rep, "data/t.txt"))
                self.assertTrue(all("representations" not in f for f in rep["findings"]))
                self.assertEqual(rep["malformed_text"]["units_scanned_twice"], 0)

    def test_split_by_a_genuine_space_is_not_rejoined(self):
        w = self.w()
        code, rep = self.text_case(" ".join(w[:7] + [self.split(w[7], " ")] + w[8:]).encode() + b"\n")
        self.assertEqual(code, "PASS")
        self.assertEqual(rep["malformed_text"]["units_scanned_twice"], 0)

    def test_clean_input_is_scanned_once_and_reports_no_representations(self):
        self.put("originals/a.pdf", T.make_pdf([self.clean(), self.clean(60, 120)]))
        (self.tree / "data" / "leak.txt").write_text(" ".join(self.w()) + "\n", encoding="utf-8")
        code, rep = self.gate()
        self.assertEqual(code, "MIML_GATE_FAILED")
        self.assertTrue(all("representations" not in f for f in rep["findings"]))
        self.assertEqual(rep["malformed_text"], dict.fromkeys(rep["malformed_text"], 0))
        self.assertEqual(rep["pdf"]["lone_surrogates_replaced"], 0)

    def test_nine_gram_classes_unchanged_for_clean_input(self):
        for name, (a, b) in {"short.txt": (100, 112), "sentence.txt": (120, 140), "passage.txt": (150, 200)}.items():
            (self.tree / "data" / name).write_text(" ".join(self.words[a:b]) + "\n", encoding="utf-8")
        code, rep = self.gate()
        self.assertEqual(code, "MIML_GATE_FAILED")
        self.assertEqual(rep["diagnostic"]["by_class"], {"SHORT": 1, "SENTENCE": 1, "PASSAGE": 1})
        f9 = [f for f in rep["findings"] if f["check"] == "MANUAL_PASSAGE_9GRAM"]
        self.assertEqual([f["path"] for f in f9], ["data/passage.txt"])
        self.assertNotIn("representations", f9[0])


@unittest.skipUnless(T.RUNTIME_OK, "the accepted MuPDF runtime is not installed")
class PublicSubtraction(_Base):
    """Words 150-169 are ALSO public text: subtracted from both private artifacts at index build. A public passage split
    by a malformed character must stay subtracted in both representations; a manual-only passage must still fail."""

    def setUp(self):
        T.PdfGate.setUp(self)
        base = self.base / "pubstore"
        base.mkdir()
        self.syn = M.make_store(base, self.words, public_texts={"act-synthetic.txt": " ".join(self.words[150:170])})

    def test_public_passage_split_in_a_word_stays_subtracted_in_both_forms(self):
        pub = self.words[150:170]
        self.put("originals/a.pdf", self.title_pdf(" ".join(pub[:10] + [self.split(pub[10], "\x00")] + pub[11:])))
        (self.tree / "data" / "t.txt").write_bytes(
            " ".join(pub[:10]).encode() + b" " + pub[10][:3].encode() + BAD + pub[10][3:].encode() + b" "
            + " ".join(pub[11:]).encode() + b"\n")
        code, rep = self.gate()
        self.assertEqual(code, "PASS")
        self.assertEqual(rep["malformed_text"]["units_scanned_twice"], 2)

    def test_public_passage_split_between_words_stays_subtracted(self):
        pub = self.words[150:170]
        self.put("originals/a.pdf", self.title_pdf(" ".join(pub[:10]) + " \x00" + " ".join(pub[10:])))
        code, rep = self.gate()
        self.assertEqual(code, "PASS")

    def test_control_manual_only_passage_in_the_same_store_still_fails(self):
        w = self.w()
        self.put("originals/a.pdf", self.title_pdf(" ".join(w[:7] + [self.split(w[7], "\x00")] + w[8:])))
        code, rep = self.gate()
        self.assertEqual(code, "MIML_GATE_FAILED")
        hit = self.hits(rep, "originals/a.pdf#meta")
        self.assertGreater(len(hit), 0)                      # gate 5: never vacuous
        self.assertTrue(all(f["representations"] == ["deleted"] for f in hit))


if __name__ == "__main__":
    unittest.main()
