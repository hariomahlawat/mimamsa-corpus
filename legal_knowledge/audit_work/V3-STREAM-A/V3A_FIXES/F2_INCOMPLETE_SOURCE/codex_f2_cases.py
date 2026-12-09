"""Reproduce the independent assurance's three F-2 adverse cases (codex_pdf_assurance_verify.py synthetic(), cases dict)
against a given pdf_completeness.py, with Poppler pdfinfo as the opener. Read-only use of the assurance's case bytes."""
import importlib.util
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path


def load(path):
    spec = importlib.util.spec_from_file_location("pc_under_test", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def pdf(data: bytes) -> bytes:
    stream = b"q 16 0 0 16 0 0 cm /Im0 Do Q q 8 0 0 8 24 0 cm /Im0 Do Q"
    bodies = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
              b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 40 40] /Resources << /XObject << /Im0 4 0 R >> >> /Contents 5 0 R >>",
              b"<< /Type /XObject /Subtype /Image /Width 2 /Height 2 /BitsPerComponent 8 /ColorSpace /DeviceRGB /Filter /FlateDecode /Length " + str(len(data)).encode() + b" >>\nstream\n" + data + b"\nendstream",
              b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream"]
    out = b"%PDF-1.4\n%\xb5\xb6\xb7\xb8\n"
    offsets = []
    for i, body in enumerate(bodies, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 6\n0000000000 65535 f \n" + b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    return out + b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n" + str(xref).encode() + b"\n%%EOF\n"


pc = load(sys.argv[1])
valid = pdf(zlib.compress(b"\xff\x00\x00\x00\xff\x00\x00\x00\xff\xff\xff\xff"))
cases = {
    "valid": valid,
    "truncated update": valid + b"6 0 obj\n<< /Example",
    "truncated update after comment": valid + b"% first comment\n6 0 obj\n<< /Example",
    "truncated update with marker inside unterminated literal": valid + b"6 0 obj\n(%%EOF",
    "trailing ordinary data with PDF-like token": valid + b"xref optional sidecar metadata",
}
with tempfile.TemporaryDirectory() as d:
    p = Path(d) / "case.pdf"
    for label, data in cases.items():
        p.write_bytes(data)
        proc = subprocess.run(["pdfinfo", str(p)], capture_output=True)
        r = pc.classify(data)
        print(f"F2 | {label} | {r['class']} | follows={r.get('follows')} | opens in Poppler={proc.returncode == 0}")
