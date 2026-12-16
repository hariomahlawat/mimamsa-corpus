"""R2-P4: the MIML release gate scans PDF text layers directly (tools/legal_audit/miml_release_gate.py).

Synthetic store and synthetic canary words only (``miml_synthetic``); fixture PDFs are generated here with PyMuPDF
from synthetic words. Never the real store, never manual text. Planted negatives: every case below names the exit
code the gate must give (spec and table: legal_knowledge/audit_work/V3-STREAM-A/V3A_FIXES/R2_P4_GATE_PDF_SCAN.md)."""
import hashlib
import json
import os
import sys
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "legal_audit"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import miml_release_gate as R  # noqa: E402
import miml_synthetic as M  # noqa: E402
from test_miml_store import outside_git_tempdir  # noqa: E402

fitz = R._fitz()
S, P = R.miml_store, R.P
RUNTIME_OK = fitz is not None and R.mupdf_runtime()[1] is None


def make_pdf(pages: list[str], *, encrypt: str | None = None, annot: str | None = None, widget: str | None = None,
             embed: list[tuple[str, bytes]] = (), attach: tuple[str, bytes] | None = None, image_only: bool = False,
             off_page: str | None = None) -> bytes:
    doc = fitz.open()
    for text in pages:
        page = doc.new_page(width=595, height=842)
        if text:
            rc = page.insert_textbox(fitz.Rect(40, 40, 555, 800), text, fontsize=8)
            assert rc >= 0, "fixture text does not fit"
    if image_only:
        page = doc.new_page(width=595, height=842)
        pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 16, 16), False)
        pix.clear_with(200)
        page.insert_image(fitz.Rect(50, 50, 250, 250), pixmap=pix)
    first = doc[0]
    if annot:
        first.add_text_annot((60, 60), annot)
    if widget:
        w = fitz.Widget()
        w.field_type, w.field_name, w.field_value = fitz.PDF_WIDGET_TYPE_TEXT, "f1", widget
        w.rect = fitz.Rect(40, 700, 555, 760)
        first.add_widget(w)
    if attach:
        first.add_file_annot((80, 80), attach[1], attach[0])
    if off_page:
        first.insert_text((40, 900), off_page, fontsize=8)        # below the 842-pt MediaBox
        first.insert_text((-400, 100), off_page, fontsize=8)      # left of it
    for name, data in embed:
        doc.embfile_add(name, data)
    kw = {}
    if encrypt == "user":
        kw = {"encryption": fitz.PDF_ENCRYPT_AES_256, "user_pw": "synthetic-user", "owner_pw": "synthetic-owner"}
    elif encrypt == "owner":
        kw = {"encryption": fitz.PDF_ENCRYPT_AES_256, "owner_pw": "synthetic-owner", "permissions": 0}
    out = doc.tobytes(deflate=True, **kw)
    doc.close()
    return out


@unittest.skipUnless(RUNTIME_OK, "the accepted MuPDF runtime is not installed")
class PdfGate(unittest.TestCase):
    def setUp(self):
        self.td = outside_git_tempdir()
        self.base = Path(self.td.name)
        self.words = M.uniq_words(51, 240, prefix=M.CANARY_PREFIX)
        self.public = M.uniq_words(7, 300)
        self.syn = M.make_store(self.base, self.words)
        self.tree = self.base / "release"
        (self.tree / "data").mkdir(parents=True)
        (self.tree / "originals").mkdir()
        (self.tree / "data" / "documents.jsonl").write_text('{"text": "public synthetic words"}\n', encoding="utf-8")
        self.env = {k: os.environ.pop(k, None) for k in (S.STORE_ENV, P.PIN_ENV)}

    def tearDown(self):
        for k, v in self.env.items():
            if v is not None:
                os.environ[k] = v
        self.td.cleanup()

    # helpers
    def canary(self, a=10, b=24) -> str:
        return " ".join(self.words[a:b])                      # 14 synthetic manual words: >= one 12-word shingle

    def clean(self, a=0, b=60) -> str:
        return " ".join(self.public[a:b])

    def put(self, rel: str, data: bytes) -> Path:
        p = self.tree / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        return p

    def gate(self, **kw) -> tuple[str, dict]:
        kw.setdefault("pdf_workers", 1)
        try:
            rep = R.run_gate(self.tree, store_root=self.syn["root"], pin=self.syn["pin"], **kw)
            code = "PASS"
        except R.GateRefused as exc:
            rep, code = exc.report, exc.code
        blob = json.dumps(rep)
        for w in self.words[10:24] + self.words[100:150]:
            self.assertNotIn(w, blob)                         # never words in the report
        return code, rep

    def checks(self, rep) -> set:
        return {(f["path"], f["check"]) for f in rep["findings"]}

    # ---------------------------------------------------------------- PASS cases
    def test_clean_pdf_passes_and_is_not_unscanned(self):
        self.put("originals/a.pdf", make_pdf([self.clean(), self.clean(60, 120)]))
        code, rep = self.gate()
        self.assertEqual(code, "PASS")
        self.assertEqual(rep["gate"], "PASS")
        self.assertEqual((rep["pdf"]["units"], rep["pdf"]["extracted"], rep["pdf"]["pages"]), (1, 1, 2))
        self.assertEqual(rep["pdf"]["page_units_with_text"], 2)
        self.assertNotIn("binary.pdf", rep["unscanned"])
        self.assertEqual(rep["pdf"]["failures"], [])
        self.assertEqual(rep["pdf"]["runtime"], ["1.26.6", "1.26.11"])

    def test_image_only_page_passes_with_no_text_layer_count(self):
        self.put("originals/a.pdf", make_pdf([self.clean()], image_only=True))
        self.put("originals/b.pdf", make_pdf([""]))           # a blank page: no text layer, no image
        code, rep = self.gate()
        self.assertEqual(code, "PASS")
        self.assertEqual(rep["pdf"]["no_text_layer_pages"], 2)
        self.assertEqual(rep["pdf"]["no_text_layer_pages_with_images"], 1)
        self.assertEqual(rep["pdf"]["no_text_layer_files"], 1)

    def test_non_pdf_binaries_listed_by_type(self):
        self.put("media/x.png", b"\x89PNG\r\n\x1a\n\x00\x00" + b"\x01" * 64)
        self.put("media/y.bin", b"\x00\x01\x02" * 50)
        code, rep = self.gate()
        self.assertEqual(code, "PASS")
        self.assertEqual(rep["binary_types"], {".bin": 1, ".png": 1})
        self.assertEqual(rep["pdf"]["units"], 0)

    def test_text_file_mentioning_a_pdf_header_is_scanned_as_text_only(self):
        self.put("docs/note.md", ("Some notes. " * 3 + "%PDF-1.7 appears in this text.\n" + self.clean()).encode())
        code, rep = self.gate()
        self.assertEqual(code, "PASS")
        self.assertEqual((rep["pdf"]["lenient_candidates"], rep["pdf"]["lenient_not_openable"]), (1, 1))

    def test_no_pdf_tree_needs_no_runtime(self):
        R_acc = R.ACCEPTED_MUPDF
        R.ACCEPTED_MUPDF = frozenset({("0.0.0", "0.0.0")})
        try:
            code, rep = self.gate()
        finally:
            R.ACCEPTED_MUPDF = R_acc
        self.assertEqual(code, "PASS")
        self.assertIsNone(rep["pdf"]["runtime"])

    # ---------------------------------------------------------------- FAIL cases
    def test_planted_shingle_in_text_layer_fails(self):
        self.put("originals/a.pdf", make_pdf([self.clean(), self.clean(60, 80) + " " + self.canary()]))
        code, rep = self.gate()
        self.assertEqual(code, "MIML_GATE_FAILED")
        self.assertIn(("originals/a.pdf#p2", "MANUAL_SHINGLE"), self.checks(rep))
        self.assertNotIn("originals/a.pdf#p1", {p for p, _ in self.checks(rep)})

    def test_shingle_across_a_page_break_fails(self):
        self.put("originals/a.pdf", make_pdf([self.clean(0, 30) + " " + " ".join(self.words[10:17]),
                                              " ".join(self.words[17:24]) + " " + self.clean(30, 60)]))
        code, rep = self.gate()
        self.assertEqual(code, "MIML_GATE_FAILED")
        self.assertIn(("originals/a.pdf#p1", "MANUAL_SHINGLE"), self.checks(rep))

    def test_passage_of_40_words_trips_the_9gram_gate(self):
        self.put("originals/a.pdf", make_pdf([" ".join(self.words[100:150])]))
        code, rep = self.gate()
        self.assertEqual(code, "MIML_GATE_FAILED")
        self.assertIn(("originals/a.pdf#p1", "MANUAL_PASSAGE_9GRAM"), self.checks(rep))
        self.assertIn(("originals/a.pdf#p1", "MANUAL_SHINGLE"), self.checks(rep))

    def test_text_outside_the_mediabox_fails(self):
        self.put("originals/a.pdf", make_pdf([self.clean()], off_page=self.canary()))
        code, rep = self.gate()
        self.assertEqual(code, "MIML_GATE_FAILED")
        self.assertIn(("originals/a.pdf#p1", "MANUAL_SHINGLE"), self.checks(rep))

    def test_annotation_and_form_text_fail(self):
        self.put("originals/a.pdf", make_pdf([self.clean()], annot=self.canary()))
        self.put("originals/b.pdf", make_pdf([self.clean()], widget=self.canary(30, 44)))
        code, rep = self.gate()
        self.assertEqual(code, "MIML_GATE_FAILED")
        c = self.checks(rep)
        self.assertIn(("originals/a.pdf#p1!annot", "MANUAL_SHINGLE"), c)
        self.assertIn(("originals/b.pdf#p1!annot", "MANUAL_SHINGLE"), c)

    def test_embedded_text_file_and_embedded_pdf_fail(self):
        inner = make_pdf([self.canary(40, 54)])
        self.put("originals/a.pdf", make_pdf([self.clean()], embed=[("notes.txt", self.canary().encode())]))
        self.put("originals/b.pdf", make_pdf([self.clean()], embed=[("inner.pdf", inner)]))
        self.put("originals/c.pdf", make_pdf([self.clean()], attach=("att.txt", self.canary(60, 74).encode())))
        code, rep = self.gate()
        self.assertEqual(code, "MIML_GATE_FAILED")
        c = self.checks(rep)
        self.assertIn(("originals/a.pdf!embedded[0]", "MANUAL_SHINGLE"), c)
        self.assertIn(("originals/b.pdf!embedded[0]#p1", "MANUAL_SHINGLE"), c)
        self.assertIn(("originals/c.pdf#p1!attachment[0]", "MANUAL_SHINGLE"), c)
        self.assertEqual(rep["pdf"]["embedded_files"], 3)

    def test_pdf_inside_a_zip_fails(self):
        with zipfile.ZipFile(self.tree / "bundle.zip", "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("x/a.pdf", make_pdf([self.canary()]))
        code, rep = self.gate()
        self.assertEqual(code, "MIML_GATE_FAILED")
        self.assertIn(("bundle.zip!x/a.pdf#p1", "MANUAL_SHINGLE"), self.checks(rep))

    def test_owner_password_only_pdf_is_extracted_and_fails(self):
        self.put("originals/a.pdf", make_pdf([self.canary()], encrypt="owner"))
        code, rep = self.gate()
        self.assertEqual(code, "MIML_GATE_FAILED")
        self.assertEqual(rep["pdf"]["encrypted_open_without_password"], 1)
        self.assertIn(("originals/a.pdf#p1", "MANUAL_SHINGLE"), self.checks(rep))

    def test_pdf_named_otherwise_is_still_a_pdf(self):
        self.put("blobs/0123abcd", make_pdf([self.canary()]))
        code, rep = self.gate()
        self.assertEqual(code, "MIML_GATE_FAILED")
        self.assertIn(("blobs/0123abcd#p1", "MANUAL_SHINGLE"), self.checks(rep))

    def test_derived_text_missing_the_finding_fails_and_is_reported(self):
        pdf = make_pdf([self.clean(), self.canary()])
        sha = hashlib.sha256(pdf).hexdigest()
        self.put(f"originals/{sha}.pdf", pdf)
        self.put("text/syn-a.txt", ("[[page 1]]\n" + self.clean() + "\n[[page 2]]\n" + self.clean(60, 80)).encode())
        self.put("data/derived_text.jsonl", (json.dumps({"source_copy_sha256": sha, "doc_id": "syn-a",
                                                         "text_path": "text/syn-a.txt"}) + "\n").encode())
        code, rep = self.gate()
        self.assertEqual(code, "MIML_GATE_FAILED")
        self.assertIn((f"originals/{sha}.pdf#p2", "MANUAL_SHINGLE"), self.checks(rep))
        d = rep["pdf"]["discrepancy"]
        self.assertEqual(d["pdfs_with_derived_text"], 1)
        self.assertEqual((d["only_in_pdf_layer"]["pdfs"], d["only_in_derived_text"]["pdfs"]), (1, 0))
        self.assertGreaterEqual(d["only_in_pdf_layer"]["fingerprints"], 3)
        self.assertEqual(d["only_in_pdf_layer"]["units"], [f"originals/{sha}.pdf (derived: text/syn-a.txt)"])

    def test_finding_only_in_derived_text_of_an_alternate_copy_is_reported(self):
        pdf = make_pdf([self.clean()])
        sha = hashlib.sha256(pdf).hexdigest()
        self.put(f"originals/{sha}.pdf", pdf)
        self.put("text/syn-b.txt", self.canary().encode())
        self.put("data/derived_text.jsonl", (json.dumps({"source_copy_sha256": "0" * 64, "doc_id": "syn-b",
                                                         "text_path": "text/syn-b.txt"}) + "\n").encode())
        self.put("data/documents.jsonl", (json.dumps({"doc_id": "syn-b", "alternate_copy_sha256": [sha]}) + "\n").encode())
        code, rep = self.gate()
        self.assertEqual(code, "MIML_GATE_FAILED")
        self.assertIn(("text/syn-b.txt", "MANUAL_SHINGLE"), self.checks(rep))
        d = rep["pdf"]["discrepancy"]
        self.assertEqual((d["only_in_pdf_layer"]["pdfs"], d["only_in_derived_text"]["pdfs"]), (0, 1))
        self.assertEqual(d["only_in_derived_text"]["units"], [f"text/syn-b.txt (pdf: originals/{sha}.pdf)"])

    def test_agreeing_pdf_and_derived_text_report_no_discrepancy_but_fail(self):
        pdf = make_pdf([self.canary()])
        sha = hashlib.sha256(pdf).hexdigest()
        self.put(f"originals/{sha}.pdf", pdf)
        self.put("text/syn-c.txt", self.canary().encode())
        self.put("data/derived_text.jsonl", (json.dumps({"source_copy_sha256": sha, "doc_id": "syn-c",
                                                         "text_path": "text/syn-c.txt"}) + "\n").encode())
        code, rep = self.gate()
        self.assertEqual(code, "MIML_GATE_FAILED")
        d = rep["pdf"]["discrepancy"]
        self.assertEqual((d["pdfs_with_derived_text"], d["only_in_pdf_layer"]["pdfs"], d["only_in_derived_text"]["pdfs"]), (1, 0, 0))

    def test_missing_derived_file_is_reported(self):
        pdf = make_pdf([self.clean()])
        sha = hashlib.sha256(pdf).hexdigest()
        self.put(f"originals/{sha}.pdf", pdf)
        self.put("data/derived_text.jsonl", (json.dumps({"source_copy_sha256": sha, "text_path": "text/gone.txt"}) + "\n").encode())
        code, rep = self.gate()
        self.assertEqual(code, "PASS")
        self.assertEqual(rep["pdf"]["discrepancy"]["derived_text_missing"], [f"originals/{sha}.pdf -> text/gone.txt"])

    def test_finding_outranks_an_extraction_failure(self):
        self.put("originals/a.pdf", make_pdf([self.canary()]))
        self.put("originals/b.pdf", make_pdf([self.clean()], encrypt="user"))
        code, rep = self.gate()
        self.assertEqual(code, "MIML_GATE_FAILED")
        self.assertEqual(rep["pdf"]["failures"], [{"unit": "originals/b.pdf", "reason": "ENCRYPTED_NEEDS_PASSWORD"}])

    # ---------------------------------------------------------------- UNVERIFIED cases
    def assertUnverified(self, reason: str | set, **kw) -> dict:
        code, rep = self.gate(**kw)
        self.assertEqual(code, "MIML_GATE_UNVERIFIED")
        self.assertEqual(rep["gate"], "UNVERIFIED")
        self.assertTrue(rep["pdf"]["failures"])
        got = {f["reason"] for f in rep["pdf"]["failures"]}
        self.assertTrue(got <= (reason if isinstance(reason, set) else {reason}), got)
        return rep

    def test_password_encrypted_pdf_is_unverified(self):
        self.put("originals/a.pdf", make_pdf([self.clean()], encrypt="user"))
        self.assertUnverified("ENCRYPTED_NEEDS_PASSWORD")

    def test_corrupt_pdfs_are_unverified(self):
        good = make_pdf([self.clean(), self.clean(60, 120)])
        self.put("originals/garbage.pdf", b"%PDF-1.7\n" + bytes(range(256)) * 8)
        self.put("originals/truncated.pdf", good[: len(good) // 2])
        self.put("originals/notapdf.pdf", b"this is not a pdf at all\n")
        rep = self.assertUnverified({"OPEN_FAILED", "REPAIRED_XREF", "NO_PAGES"})
        self.assertEqual(sorted(f["unit"] for f in rep["pdf"]["failures"]),
                         ["originals/garbage.pdf", "originals/notapdf.pdf", "originals/truncated.pdf"])

    def test_wrong_runtime_is_unverified(self):
        self.put("originals/a.pdf", make_pdf([self.clean()]))
        acc = R.ACCEPTED_MUPDF
        R.ACCEPTED_MUPDF = frozenset({("0.0.0", "0.0.0")})
        try:
            rep = self.assertUnverified("RUNTIME_NOT_ACCEPTED")
        finally:
            R.ACCEPTED_MUPDF = acc
        self.assertEqual(rep["pdf"]["runtime"], ["1.26.6", "1.26.11"])

    def test_timeout_is_unverified(self):
        self.put("originals/a.pdf", make_pdf([self.clean()]))
        self.assertUnverified("TIMEOUT", pdf_timeout_s=0.001)

    def test_memory_limit_is_unverified(self):
        self.put("originals/a.pdf", make_pdf([self.clean()]))
        self.assertUnverified({"MEMORY_LIMIT"}, pdf_worker_mem_mib=1)

    def test_nesting_too_deep_is_unverified(self):
        pdf = make_pdf([self.clean()])
        for _ in range(R.MAX_PDF_NESTING + 1):
            pdf = make_pdf([self.clean()], embed=[("inner.pdf", pdf)])
        self.put("originals/a.pdf", pdf)
        rep = self.assertUnverified("NESTING_TOO_DEEP")
        self.assertEqual(len(rep["pdf"]["failures"]), 1)

    def test_cli_exit_codes(self):
        out = self.base / "rep.json"
        args = ["--tree", str(self.tree), "--pin", str(self.syn["pin"]), "--root", str(self.syn["root"]),
                "--out", str(out), "--pdf-workers", "1"]
        self.put("originals/a.pdf", make_pdf([self.clean()]))
        self.assertEqual(R.main(args + ["--measure"]), 0)
        m = json.loads(out.read_text(encoding="utf-8"))["pdf"]["measured"]
        self.assertEqual(m["jobs"], 1)
        self.put("originals/b.pdf", make_pdf([self.clean()], encrypt="user"))
        self.assertEqual(R.main(args), 2)
        self.put("originals/c.pdf", make_pdf([self.canary()]))
        self.assertEqual(R.main(args), 1)
        self.assertNotIn(self.words[15], out.read_text(encoding="utf-8"))

    def test_parallel_workers_give_the_same_report(self):
        for i in range(6):
            self.put(f"originals/{i}.pdf", make_pdf([self.clean(i, i + 40)] + ([self.canary()] if i == 3 else [])))
        _, one = self.gate(pdf_workers=1)
        _, three = self.gate(pdf_workers=3)
        self.assertEqual(three["pdf"].pop("limits")["workers"], 3)
        one["pdf"].pop("limits")
        self.assertEqual(one, three)
        self.assertEqual(one["pdf"]["extracted"], 6)


class Limits(unittest.TestCase):
    def test_resource_limits_validated(self):
        for kw in ({"pdf_workers": 0}, {"pdf_workers": 17}, {"pdf_timeout_s": 0}, {"pdf_worker_mem_mib": 0},
                   {"pdf_workers": 4, "pdf_worker_mem_mib": 1024}):
            with self.assertRaises(ValueError, msg=kw):
                R.run_gate(Path("."), **kw)

    def test_accepted_runtime_matches_the_producer_pin(self):
        sys.path.insert(0, str(ROOT / "app" / "kbuild"))
        from mimamsa_kbuild import pdf_completeness
        self.assertEqual(R.ACCEPTED_MUPDF, pdf_completeness.ACCEPTED_MUPDF)

    def test_pdf_kind(self):
        self.assertEqual(R.pdf_kind("a/x.PDF", b"anything"), "pdf")
        self.assertEqual(R.pdf_kind("blob", b"\n%PDF-1.4\n"), "pdf")
        self.assertEqual(R.pdf_kind("blob", b"junk\x00" + b"%PDF-1.4"), "pdf")
        self.assertEqual(R.pdf_kind("note.md", b"text then %PDF-1.4"), "lenient")
        self.assertIsNone(R.pdf_kind("note.md", b"x" * 1100 + b"%PDF-1.4"))
        self.assertIsNone(R.pdf_kind("a.zip!x.txt", b"plain"))


if __name__ == "__main__":
    unittest.main()
