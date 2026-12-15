"""Identity / integrity inspection of stored raw PDFs (read-only; raw files are opened, never written).

    python -I inspect_pdf.py <raw.pdf> [--chars N] [--grep REGEX]
Prints: sha256 recomputed, size, %%EOF present, page count, pages with a text layer, access-marking scan of every
page (restricted / confidential / for official use only / secret), and the first N characters of page 1 text
(for the operator's identity check; not written anywhere). --grep prints matching lines (with page numbers).
"""
import argparse, hashlib, pathlib, re, sys
import fitz

MARK = re.compile(r"\b(restricted|for official use only|confidential|secret|not for publication)\b", re.I)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf", type=pathlib.Path)
    ap.add_argument("--chars", type=int, default=900)
    ap.add_argument("--grep", default="")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    b =a.pdf.read_bytes()
    print("sha256", hashlib.sha256(b).hexdigest(), "size", len(b), "eof", b"%%EOF" in b[-2048:], "name", a.pdf.name)
    doc = fitz.open(stream=b, filetype="pdf")
    texts = [p.get_text() for p in doc]
    print("pages", len(texts), "pages_with_text", sum(1 for t in texts if len(t.strip()) > 40))
    marks = [(i + 1, m.group(0)) for i, t in enumerate(texts) for m in MARK.finditer(t)]
    print("marking_terms", marks[:20])
    print("--- page 1 ---")
    print(re.sub(r"[ \t]+", " ", texts[0])[:a.chars] if texts else "")
    if a.grep:
        rx = re.compile(a.grep, re.I)
        for i, t in enumerate(texts):
            for line in t.splitlines():
                if rx.search(line):
                    print(f"  p{i+1}: {line.strip()[:200]}")


if __name__ == "__main__":
    main()
