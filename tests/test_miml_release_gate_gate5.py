"""Gate 5 (Codex review C2, C3): required-surface coverage refuses; finding-level 9-gram union across representations.

Synthetic adverse cases only: synthetic store (``miml_synthetic``), synthetic canary words, synthetic public text,
fixture archives and PDFs generated here. Never the real store, never manual text. Spec:
legal_knowledge/audit_work/V3-STREAM-A/V3A_FIXES/R2_GATE5_COVERAGE_AND_UNION.md."""
import gzip
import io
import sqlite3
import sys
import tarfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_miml_release_gate_pdf as T  # noqa: E402
from test_miml_release_gate_surrogates import with_utf16_title  # noqa: E402

R, M = T.R, T.M
SURF = R.miml_surfaces
FFFD = chr(0xFFFD)
BAD = b"\xed\xa0\x80"           # an encoded lone surrogate (CESU-8): invalid UTF-8


def zip_of(members: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in members.items():
            z.writestr(name, data)
    return buf.getvalue()


def nest_zip(inner_name: str, inner: bytes, levels: int) -> bytes:
    """``levels`` ZIPs around one member: l1.zip!l2.zip!...!<inner_name>."""
    data, name = inner, inner_name
    for i in range(levels, 0, -1):
        data, name = zip_of({name: data}), f"l{i}.zip"
    return data


def mark_encrypted(z: bytes) -> bytes:
    """Set the 'encrypted' general-purpose flag on every local and central header (a password-protected member)."""
    b = bytearray(z)
    for sig, off in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):
        i = b.find(sig)
        while i >= 0:
            b[i + off] |= 0x01
            i = b.find(sig, i + 4)
    return bytes(b)


class _Base(unittest.TestCase):
    setUp, tearDown = T.PdfGate.setUp, T.PdfGate.tearDown
    canary, clean, put, checks = T.PdfGate.canary, T.PdfGate.clean, T.PdfGate.put, T.PdfGate.checks

    def gate(self, **kw):
        return T.PdfGate.gate(self, **kw)

    def run_on(self, tree: Path) -> tuple[str, dict]:
        try:
            rep, code = R.run_gate(tree, store_root=self.syn["root"], pin=self.syn["pin"], pdf_workers=1), "PASS"
        except R.GateRefused as exc:
            rep, code = exc.report, exc.code
        return code, rep

    def assertGap(self, rep: dict, unit: str, reason: str) -> None:
        cov = rep["coverage"]
        self.assertGreater(len(cov["not_scanned"]), 0)
        self.assertIn(reason, R.REQUIRED_GAPS)
        self.assertIn(reason, cov["not_scanned_by_reason"])
        self.assertIn(unit, [g["unit"] for g in cov["not_scanned"] if g["reason"] == reason])
        self.assertFalse(cov["complete"])

    def assertCoverageRefusal(self, code: str, rep: dict, unit: str, reason: str) -> None:
        self.assertEqual(code, "MIML_GATE_UNVERIFIED")
        self.assertEqual(rep["gate"], "UNVERIFIED")
        self.assertGap(rep, unit, reason)
        for w in self.words:
            self.assertNotIn(w, str(rep))                   # coverage holds unit ids and reason codes only

    def f9(self, rep, path: str) -> list[dict]:
        return sorted((f for f in rep["findings"] if f["check"] == "MANUAL_PASSAGE_9GRAM" and f["path"] == path),
                      key=lambda f: f["detail"])


# ===================================================================== C2: required coverage
@unittest.skipUnless(T.RUNTIME_OK, "the accepted MuPDF runtime is not installed")
class RequiredCoverage(_Base):
    def test_version(self):
        self.assertEqual(R.GATE_VERSION, "miml-release-gate-5")

    def test_clean_tree_passes_with_complete_coverage_and_zero_findings(self):
        self.put("originals/a.pdf", T.make_pdf([self.clean()]))
        # a PDF exactly AT the traversal limit (bundle.zip!l2.zip!l3.zip!x/a.pdf, container depth MAX_DEPTH) is scanned
        self.put("bundle.zip", nest_zip("x/a.pdf", T.make_pdf([self.clean()]), SURF.MAX_DEPTH))
        code, rep = self.gate()
        self.assertEqual(code, "PASS")
        self.assertEqual(rep["findings"], [])
        cov = rep["coverage"]
        self.assertTrue(cov["complete"])
        self.assertEqual((cov["root"], cov["not_scanned"], cov["not_scanned_by_reason"]), ("present", [], {}))
        self.assertEqual(cov["files_discovered"], 3)
        self.assertEqual((cov["pdf_units_classified"], cov["pdf_units_extracted"]), (2, 2))
        self.assertGreaterEqual(cov["units_scanned"], 6)

    def test_pdf_beyond_the_container_traversal_limit_refuses(self):
        """Codex C2 case: the PDF sits one container level past MAX_DEPTH. Gate 4: PASS, zero classified PDFs, empty
        unscanned. Gate 5: UNVERIFIED, the unexpanded container named with reason container_nesting_limit."""
        self.put("bundle.zip", nest_zip("x/a.pdf", T.make_pdf([self.canary()]), SURF.MAX_DEPTH + 1))
        code, rep = self.gate()
        self.assertCoverageRefusal(code, rep, "bundle.zip!l2.zip!l3.zip!l4.zip", "container_nesting_limit")
        self.assertEqual(rep["coverage"]["pdf_units_classified"], 0)   # the PDF was never reached, and that is now explicit
        self.assertEqual(rep["unscanned"].get("container_nesting_limit"), 1)

    def test_pdf_nested_in_pdfs_past_the_limit_is_a_coverage_gap(self):
        pdf = T.make_pdf([self.clean()])
        for _ in range(R.MAX_PDF_NESTING + 1):
            pdf = T.make_pdf([self.clean()], embed=[("inner.pdf", pdf)])
        self.put("originals/a.pdf", pdf)
        code, rep = self.gate()
        self.assertEqual(code, "MIML_GATE_UNVERIFIED")
        self.assertGap(rep, rep["pdf"]["failures"][0]["unit"], "pdf_extraction_failed")
        self.assertEqual([g["pdf_reason"] for g in rep["coverage"]["not_scanned"]], ["NESTING_TOO_DEEP"])

    def test_damaged_zip_refuses(self):
        good = zip_of({"data/x.txt": (self.clean() + "\n").encode()})
        self.put("truncated.zip", good[: len(good) // 2])
        code, rep = self.gate()
        self.assertCoverageRefusal(code, rep, "truncated.zip", "unreadable_zip")

    def test_zip_with_a_corrupt_member_refuses(self):
        z = bytearray(zip_of({"data/x.txt": (self.clean() * 3 + "\n").encode()}))
        i = z.find(b"PK\x03\x04") + 30 + len("data/x.txt") + 5       # inside the deflated member data
        z[i:i + 8] = b"\xff" * 8
        self.put("corrupt.zip", bytes(z))
        code, rep = self.gate()
        self.assertCoverageRefusal(code, rep, "corrupt.zip", "unreadable_zip")

    def test_encrypted_zip_member_refuses(self):
        self.put("locked.zip", mark_encrypted(zip_of({"data/x.txt": b"opaque\n"})))
        code, rep = self.gate()
        self.assertCoverageRefusal(code, rep, "locked.zip!data/x.txt", "encrypted_member")

    def test_truncated_gzip_and_tar_refuse(self):
        gz = gzip.compress((self.clean() * 20 + "\n").encode())
        self.put("logs/run.log.gz", gz[: len(gz) // 2])
        code, rep = self.gate()
        self.assertCoverageRefusal(code, rep, "logs/run.log.gz", "unreadable_gzip")
        (self.tree / "logs" / "run.log.gz").unlink()
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as tf:
            data = (self.clean() * 50 + "\n").encode()
            ti = tarfile.TarInfo("x.txt")
            ti.size = len(data)
            tf.addfile(ti, io.BytesIO(data))
        self.put("logs/b.tar.gz", buf.getvalue()[:-40])
        code, rep = self.gate()
        self.assertCoverageRefusal(code, rep, "logs/b.tar.gz", "unreadable_tar")

    def test_missing_root_refuses(self):
        code, rep = self.run_on(self.base / "no-such-release")
        self.assertCoverageRefusal(code, rep, ".", "missing_root")
        self.assertEqual(rep["coverage"]["root"], "missing")

    def test_root_that_is_a_file_refuses(self):
        f = self.base / "release.txt"
        f.write_text("x\n", encoding="utf-8")
        code, rep = self.run_on(f)
        self.assertCoverageRefusal(code, rep, ".", "root_not_a_directory")

    def test_empty_root_refuses(self):
        (self.base / "empty").mkdir()
        code, rep = self.run_on(self.base / "empty")
        self.assertCoverageRefusal(code, rep, ".", "empty_root")
        self.assertEqual(rep["coverage"]["files_discovered"], 0)

    def test_truncated_pdf_is_mirrored_in_coverage(self):
        good = T.make_pdf([self.clean(), self.clean(60, 120)])
        self.put("originals/t.pdf", good[: len(good) // 2])
        code, rep = self.gate()
        self.assertEqual(code, "MIML_GATE_UNVERIFIED")
        self.assertGap(rep, "originals/t.pdf", "pdf_extraction_failed")

    def test_unreadable_sqlite_and_opaque_virtual_table_refuse(self):
        def db(rel: str, row: str) -> None:
            p = self.tree / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            con = sqlite3.connect(p)
            con.execute("CREATE TABLE ok(a TEXT)")
            con.execute("INSERT INTO ok VALUES(?)", (self.clean(0, 5),))
            con.execute("PRAGMA writable_schema=ON")
            con.execute("INSERT INTO sqlite_master VALUES" + row)
            con.commit()
            con.close()
        db("db/virtual.sqlite", "('table','vt','vt',0,'CREATE VIRTUAL TABLE vt USING nosuchmodule(a)')")
        code, rep = self.gate()
        self.assertCoverageRefusal(code, rep, "db/virtual.sqlite!vt", "sqlite_virtual_table_unreadable")
        (self.tree / "db" / "virtual.sqlite").unlink()
        db("db/broken.sqlite", "('table','bad','bad',999,'CREATE TABLE bad(a TEXT)')")
        code, rep = self.gate()
        self.assertCoverageRefusal(code, rep, "db/broken.sqlite", "unreadable_sqlite")

    def test_over_size_text_file_and_member_refuse_but_binary_is_accounted(self):
        limit = SURF.MAX_MEMBER_BYTES
        SURF.MAX_MEMBER_BYTES = 4096
        self.addCleanup(setattr, SURF, "MAX_MEMBER_BYTES", limit)
        self.put("media/big.bin", b"\x00\x01" * 4096)                 # binary, not a text surface: accounted
        code, rep = self.gate()
        self.assertEqual(code, "PASS")
        self.assertEqual(rep["binary_types"], {".bin": 1})
        self.assertTrue(rep["coverage"]["complete"])
        self.put("data/big.jsonl", ('{"t": "' + self.clean() + '"}\n').encode() * 20)
        code, rep = self.gate()
        self.assertCoverageRefusal(code, rep, "data/big.jsonl", "too_large_text_file")
        (self.tree / "data" / "big.jsonl").unlink()
        self.put("bundle.zip", zip_of({"data/big.txt": (self.clean() + "\n").encode() * 20}))
        code, rep = self.gate()
        self.assertCoverageRefusal(code, rep, "bundle.zip!data/big.txt", "too_large_member")

    def test_finding_outranks_a_coverage_gap(self):
        (self.tree / "data" / "leak.txt").write_text(self.canary() + "\n", encoding="utf-8")
        self.put("truncated.zip", zip_of({"a.txt": b"x" * 100})[:30])
        code, rep = self.gate()
        self.assertEqual(code, "MIML_GATE_FAILED")
        self.assertGreater(len(rep["findings"]), 0)
        self.assertGap(rep, "truncated.zip", "unreadable_zip")

    def test_cli_exit_code_2_for_a_coverage_gap(self):
        self.put("truncated.zip", zip_of({"a.txt": b"x" * 100})[:30])
        out = self.base / "rep.json"
        rc = R.main(["--tree", str(self.tree), "--root", str(self.syn["root"]), "--pin", str(self.syn["pin"]),
                     "--pdf-workers", "1", "--out", str(out)])
        self.assertEqual(rc, 2)

    def test_other_callers_keep_their_behaviour_without_coverage(self):
        """miml_surfaces is shared with the disclosure check and the leak guard: without a coverage list nothing new
        is raised or dropped (a damaged ZIP is still only counted)."""
        good = zip_of({"a.txt": b"x" * 100})
        un: dict = {}
        self.assertEqual([n for n, _ in SURF.expand("t.zip", good[:30], 0, un)], ["t.zip"])
        self.assertEqual(un, {"unreadable_zip": 1})


# ===================================================================== C3: finding-level union
@unittest.skipUnless(T.RUNTIME_OK, "the accepted MuPDF runtime is not installed")
class FindingLevelUnion(_Base):
    def distinct_text(self) -> str:
        """One malformed unit: passage A (45 manual words) whose ONLY separator between words 30 and 31 is U+FFFD
        (replaced form: a 45-word run; deleted form: the two words join, runs of 30 and 14), then a public word, then
        passage B (55 manual words) with U+FFFD INSIDE word 28 (replaced form: two runs of 27; deleted form: 55)."""
        a, b = self.words[0:45], self.words[100:155]
        part_a = " ".join(a[:30]) + FFFD + " ".join(a[30:])
        mid = b[27][: len(b[27]) // 2] + FFFD + b[27][len(b[27]) // 2:]
        part_b = " ".join(b[:27] + [mid] + b[28:])
        return part_a + "\n" + self.public[0] + "\n" + part_b + "\n"

    def assertDistinct(self, rep: dict, path: str) -> None:
        f9 = self.f9(rep, path)
        self.assertGreater(len(f9), 0)
        self.assertEqual(len(f9), 2)
        by_len = {f["detail"].split(" words")[0]: f for f in f9}
        self.assertEqual(set(by_len), {"run of 45", "run of 55"})
        self.assertEqual(by_len["run of 45"]["representations"], ["replaced"])
        self.assertEqual(by_len["run of 55"]["representations"], ["deleted"])
        self.assertNotEqual(by_len["run of 45"]["detail"].split("hashes ")[1], by_len["run of 55"]["detail"].split("hashes ")[1])
        mt = rep["malformed_text"]
        self.assertGreaterEqual(mt["findings_only_in_replaced"], 1)
        self.assertGreaterEqual(mt["findings_only_in_deleted"], 1)

    def test_distinct_45_replaced_and_55_deleted_runs_are_both_kept_text_unit(self):
        (self.tree / "data" / "t.txt").write_text(self.distinct_text(), encoding="utf-8")
        code, rep = self.gate()
        self.assertEqual(code, "MIML_GATE_FAILED")
        self.assertDistinct(rep, "data/t.txt")

    def test_distinct_45_replaced_and_55_deleted_runs_are_both_kept_pdf_stream(self):
        title = self.distinct_text().replace(FFFD, "\x00").replace("\n", " ")
        self.put("originals/a.pdf", with_utf16_title(T.make_pdf([self.clean()]), title))
        code, rep = self.gate()
        self.assertEqual(code, "MIML_GATE_FAILED")
        self.assertDistinct(rep, "originals/a.pdf#meta")

    def test_identical_run_in_both_forms_is_one_finding_with_both_representations(self):
        w = self.words[100:150]                     # 50 manual words; an invalid byte after a space joins nothing
        data = " ".join(w[:25]).encode() + b" " + BAD + " ".join(w[25:]).encode() + b"\n"
        (self.tree / "data" / "t.txt").write_bytes(data)
        code, rep = self.gate()
        self.assertEqual(code, "MIML_GATE_FAILED")
        f9 = self.f9(rep, "data/t.txt")
        self.assertGreater(len(f9), 0)
        self.assertEqual(len(f9), 1)
        self.assertEqual(f9[0]["representations"], ["deleted", "replaced"])
        self.assertTrue(f9[0]["detail"].startswith("run of 50 words"))

    def test_thresholds_unchanged_39_words_in_either_form_is_not_a_finding(self):
        w = self.words[100:139]                     # 39 manual words, U+FFFD inside one word: deleted form 39 < 40
        mid = w[20][:3] + FFFD + w[20][3:]
        (self.tree / "data" / "t.txt").write_text(" ".join(w[:20] + [mid] + w[21:]) + "\n", encoding="utf-8")
        code, rep = self.gate()
        self.assertEqual(code, "MIML_GATE_FAILED")       # the 12-word residue still fires
        self.assertGreater(len(rep["findings"]), 0)
        self.assertEqual(self.f9(rep, "data/t.txt"), [])

    def test_clean_input_scanned_once_one_finding_per_unit(self):
        (self.tree / "data" / "p.txt").write_text(" ".join(self.words[150:200]) + "\n", encoding="utf-8")
        code, rep = self.gate()
        self.assertEqual(code, "MIML_GATE_FAILED")
        f9 = self.f9(rep, "data/p.txt")
        self.assertGreater(len(f9), 0)
        self.assertEqual(len(f9), 1)
        self.assertNotIn("representations", f9[0])
        self.assertEqual(rep["malformed_text"]["units_scanned_twice"], 0)


if __name__ == "__main__":
    unittest.main()
