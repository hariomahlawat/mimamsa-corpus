"""Reproduce Codex's V3A-01/06/14 adverse cases (read-only use of codex_pdf_assurance_verify.py @ 97af4ec9) against
the base and the fixed importer. The Codex script is read with `git show` and only its builder/check functions
(`pdf`, `jpeg_mask`) are executed, with `load_pinned_module` redirected to the module under test, exactly as Codex
substitutes its own pinned module. Nothing under V3-INDEPENDENT-ASSURANCE is modified.

usage: python codex_repro.py <REPO> <importer dir under test> <label> [<BUILD>]
  <BUILD>: optional; the build holding S8/bundle/originals, for the one held /Matte PDF Codex names (read only).
"""
import ast, collections, glob, hashlib, importlib, json, pathlib, subprocess, sys, types, zlib

repo, imp_dir, label = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path[:0] = [imp_dir, str(pathlib.Path(imp_dir).parent / "contract")]
from mimamsa_importer import pdf_images, c16  # noqa: E402

src = subprocess.check_output(["git", "-C", repo, "show",
                               "97af4ec9:legal_knowledge/audit_work/V3-INDEPENDENT-ASSURANCE/codex_pdf_assurance_verify.py"])
tree = ast.parse(src)
fns = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in {"pdf", "jpeg_mask"}]
env = {"load_pinned_module": lambda name, path: pdf_images, "subprocess": subprocess, "hashlib": hashlib,
       "pathlib": pathlib, "zlib": zlib, "json": json, "collections": collections, "sys": sys}
exec(compile(ast.Module(body=fns, type_ignores=[]), "codex_pdf_assurance_verify.py", "exec"), env)

print("==", label, "importer:", imp_dir)
print("-- Codex jpeg_mask (V3A-14), Codex's own print-out with the module under test:")
env["jpeg_mask"]()

print("-- Codex synthetic (V3A-01/06): one XObject drawn twice, identity declares no images")
valid = env["pdf"](b"\xff\x00\x00\x00\xff\x00\x00\x00\xff\xff\xff\xff")
sha = hashlib.sha256(valid).hexdigest()
rec = {"source_copy": {"sha256": sha}, "doc_id": "synthetic", "embedded_images": []}
print("image_hashes:", None if pdf_images.image_hashes(valid) is None else len(pdf_images.image_hashes(valid)))
has_analyse = hasattr(pdf_images, "analyse")
if has_analyse:
    a = pdf_images.analyse(valid)
    print("membership", len(a["membership"]), "rendered", len(a["census"]), "reasons", a["reasons"])
    print("image_issues(empty declared list):", c16.image_issues(rec, valid))
else:
    print("image_issues: (absent at base: the empty declared list is never checked)")
args = dict(original=valid, derivative=None, derivatives={}, register=None, exclusion_register=None, ledger=0,
            anchors=[], relationships=[], admissions=[], exchange_issue_count=0)
c16.record_issues = lambda *a, **k: []     # as Codex substitutes: identity validation is not under test here
facts = c16.site_facts(rec, **args)
print("site_facts IMAGE_ACCOUNTING occurrences for the empty declared list:",
      len(facts[(sha, "IMAGE_ACCOUNTING")]["occurrences"]))

print("-- actual held /Matte PDF (Codex's cc1422f940098*): existing quarantine kept")
m = glob.glob(sys.argv[4] + "/S8/bundle/originals/cc1422f940098*.pdf") if len(sys.argv) > 4 else []
if m:
    data = pathlib.Path(m[0]).read_bytes()
    print("image_hashes is None:", pdf_images.image_hashes(data) is None,
          "reasons:", pdf_images.analyse(data, hashes=False)["reasons"] if has_analyse else "(n/a at base)")
