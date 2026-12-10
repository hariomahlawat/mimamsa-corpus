"""Independent oracles for the V3A-01/06/14 fixtures: PyMuPDF (producer method) membership + hashes, Poppler census.
Usage: python oracle.py <worktree>/app/importer  (reads the fixtures from the test module; writes JSON to stdout)."""
import hashlib, json, subprocess, sys, tempfile, pathlib
sys.path[:0] = [sys.argv[1], sys.argv[1] + "/tests"]
import fitz
import test_c16_pdf_images as t

out = {"pymupdf": fitz.VersionBind, "mupdf": fitz.VersionFitz}
cases = dict(t.OCC)
cases["MIXED"] = t.MIXED
cases["MIXED_INLINE"] = t.MIXED_INLINE
cases["MIXED_SMASK"] = t.MIXED_SMASK          # B2 (2026-12-10): the pre-B2 MIXED, object 16 with its SMask
cases["MIXED_OBJSTM"] = t.MIXED_OBJSTM
with tempfile.TemporaryDirectory() as tmp:
    for name, data in sorted(cases.items()):
        doc = fitz.open(stream=data, filetype="pdf")
        mem = [x[0] for page in doc for x in page.get_images(full=True)]
        hashes = []
        for x in mem:
            try:
                hashes.append(hashlib.sha256(doc.extract_image(x)["image"]).hexdigest())
            except Exception as e:  # noqa: BLE001
                hashes.append("ERR:" + type(e).__name__)
        p = pathlib.Path(tmp) / "x.pdf"
        p.write_bytes(data)
        pr = subprocess.run(["pdfimages", "-list", str(p)], capture_output=True, text=True)
        rows = [l.split() for l in pr.stdout.splitlines()[2:] if l.strip()]
        out[name] = {"pymupdf_membership": mem, "pymupdf_hashes": hashes,
                     "poppler_types": [r[2] for r in rows],
                     "poppler_rendered": sum(r[2] in ("image", "stencil") for r in rows),
                     "poppler_inline": sum(r[2] in ("image", "stencil") and r[10] == "[inline]" for r in rows),
                     "poppler_rc": pr.returncode}
print(json.dumps(out, indent=1))
