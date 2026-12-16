"""Split the two owner-supplied typed volumes of the Regulations for the Army into paragraph records.

    python -I regs_paragraphs.py --source <dir with the two PDFs> --out <private dir> [--check]

Reads the PDFs, never changes them. Writes one page-marked text file and one JSONL of paragraph records per volume to a
PRIVATE output folder; only counts and hashes are printed. The text itself is never written into this repository.

Every paragraph number in a volume's range ends in exactly one state:
  text        a paragraph with its printed words
  blank       the number is printed with no text (the typed copy prints runs of unused numbers)
  not_found   the number was not found; it is reported, never invented
Words marked in the copy itself as a draft or proposed amendment are flagged on the paragraph (`draft_wording`).
"""
from __future__ import annotations
import argparse, bisect, hashlib, json, re, sys
from pathlib import Path

VOLUMES = {
    "regulations-army-1987-vol-1": dict(file="DSR vol 1.pdf", first=1, last=550,
        sha256="78e58832ce6be898a37b57346500b0da2f750b6e5d8a3d73980cc44ea3a81b81"),
    "regulations-army-1987-vol-2": dict(file="DSR vol 2-1.pdf", first=551, last=1405,
        sha256="49b207c08f26e88373fe4f8e9b54de939381977c806179bcc0c0caeee4318c89"),
}
NAV = re.compile(r"<<\s*Previous|Next\s*>>")                                   # navigation words left by the original viewer
ONLY_NUMBERS = re.compile(r"^[\s\d.,\-–]+$")
START = re.compile(r"^\s*\[?\s*(\d{1,4})\s*([A-Z](?![A-Za-z]))?\s*(\.?)\s*(?=\S)(.*)$")
TITLE = re.compile(r"^\s*(?:CHAPTER|SECTION|APPENDIX|PART)\b|^[^a-z]{6,}$")          # printed in capitals: a chapter or section title
ABOVE = re.compile(r"\(?The following Para", re.I)                             # "(The following Para N has been reconstructed by ...)"
DRAFT = re.compile(r"\bdraft\s+amendments?\b|\bproposed\s+amendments?\b", re.I)


def pages_of(pdf: Path) -> list[str]:
    import fitz
    with fitz.open(pdf) as d:
        return [p.get_text().replace("\r", "") for p in d]


def split(pages: list[str], first: int, last: int) -> tuple[list[dict], list[int], list[int]]:
    """-> paragraph records in order, blank numbers, numbers not found. A paragraph that starts in the middle of a line
    ("... Travel Regulations, 456.Witness ...") is put on its own line and the volume is split again."""
    recs, blank, missing = _split(pages, first, last)
    starts = {int(re.match(r"\d+", r["number"])[0]): r for r in recs}
    again = list(pages)
    for n in missing:
        before, after = [starts[k] for k in sorted(starts) if k < n][-1:], [starts[k] for k in sorted(starts) if k > n][:1]
        for pg in range(before[0]["page_start"] if before else 1, (after[0]["page_start"] if after else len(pages)) + 1):
            t = again[pg - 1]
            m = re.search(rf"(?<=[\s,.;)\]])(?<!para )(?<!paras )(?<!section )(?<!sections )\[?{n}\s*\.\s*(?=[A-Z][a-z]+[^\n]{{2,120}}?(?:\.|\u2014|\ufffd|-))", t, re.I)
            if m and t[:m.start()].rstrip(" ") and not t[:m.start()].endswith("\n"):
                again[pg - 1] = t[:m.start()].rstrip() + "\n" + t[m.start():]
                break
    return (recs, blank, missing) if again == list(pages) else _split(again, first, last)


def _split(pages: list[str], first: int, last: int) -> tuple[list[dict], list[int], list[int]]:
    lines = [(p, ln) for p, t in enumerate(pages, 1) for ln in t.split("\n")]
    cand, numeric = [], []          # (key, line index, number, suffix) ; (number, line index)
    for i, (_, ln) in enumerate(lines):
        if ONLY_NUMBERS.match(ln) and re.search(r"\d", ln):
            nums = re.findall(r"\d{1,4}", ln)
            # a number alone on its line with words below it is that paragraph; with nothing, another number or a
            # chapter or section title below it, the number is blank
            below = next((t for _, t in lines[i + 1:i + 4] if t.strip()), "")
            if len(nums) == 1 and first <= int(nums[0]) <= last and not ONLY_NUMBERS.match(below) and re.match(r"\s*\.?\s*[\[(]?[A-Za-z(]", below) \
                    and not TITLE.match(below) and not START.match(below):
                cand.append((float(nums[0]), i, int(nums[0]), ""))
            else:
                numeric += [(int(n), i) for n in nums]
            continue
        # several numbers run together before a heading ("1290. 1291. 1292. Title"): all but the last are blank
        m0 = re.match(r"^\s*((?:\d{1,4}\s*\.\s*)+)(\d{1,4}\s*\..*)$", ln)
        if m0:
            numeric += [(int(n), i) for n in re.findall(r"\d{1,4}", m0[1])]
            ln = m0[2]
        m = START.match(ln)
        if not m or not first <= int(m[1]) <= last:
            continue
        rest = m[4]
        strong = bool(m[3])
        # without a full stop only a printed heading counts ("57 Appointments to ... .-Permanent")
        if not strong and not re.match(r"[A-Z(\[].{2,160}?(?:\.|\u2014|\u2013|-)", rest + " " + (lines[i + 1][1] if i + 1 < len(lines) else "")):
            continue
        cand.append((int(m[1]) + (ord(m[2]) - 64) / 100 if m[2] else float(m[1]), i, int(m[1]), m[2] or ""))
    tails, idx, prev = [], [], [-1] * len(cand)                                 # longest increasing run
    for j, c in enumerate(cand):
        k = bisect.bisect_left(tails, c[0])
        if k == len(tails): tails.append(c[0]); idx.append(j)
        else: tails[k] = c[0]; idx[k] = j
        prev[j] = idx[k - 1] if k else -1
    j, run = (idx[-1] if idx else -1), []
    while j >= 0: run.append(cand[j]); j = prev[j]
    run.reverse()
    have = {c[2] for c in run}
    at = [(c[2], c[1]) for c in run]
    def between(n, i):                                                          # printed where the number belongs
        k = bisect.bisect_left([a for a, _ in at], n)
        lo = at[k - 1][1] if k else -1
        hi = at[k][1] if k < len(at) else len(lines)
        return lo <= i <= hi
    blank = sorted({n for n, i in numeric if first <= n <= last and n not in have and between(n, i)})
    recs = []
    prev_end = 0
    for o, (key, i, n, suf) in enumerate(run, 1):
        end = run[o][1] if o < len(run) else len(lines)
        if o < len(run) and (cut := next((k for k in range(max(i + 1, end - 8), end) if ABOVE.search(lines[k][1])), None)):
            end = cut
        body = [(p, "" if NAV.search(t) else t) for p, t in lines[i:end]]
        while body and (not body[-1][1].strip() or ONLY_NUMBERS.match(body[-1][1])): body.pop()
        text = re.sub(r"\n{3,}", "\n\n", "\n".join(t.rstrip() for _, t in body)).strip()
        flat = re.sub(r"\s+", " ", text)
        h = re.match(r"^\[?\s*\d{1,4}\s*(?:[A-Z](?![A-Za-z]))?\s*\.?\s*(.{3,200}?)\s*(?:\.\s*[\u2014\u2013\-\ufffd]|[\u2014\u2013\ufffd]|\.(?=\s*\(a\)|\s+[A-Z])|-\s*(?=\(?[A-Z]))", flat)
        before = "\n".join(t for _, t in lines[max(prev_end, i - 8):i])                # the copy prints such notes just above the paragraph
        prev_end = end
        if len(re.sub(r"[\W\d]+", "", text)) < 3:
            blank.append(n); continue
        recs.append(dict(number=f"{n}{suf}", order=len(recs) + 1, heading=h[1].strip() if h else None, text=text,
                         page_start=lines[i][0], page_end=body[-1][0] if body else lines[i][0],
                         draft_wording=bool(DRAFT.search(text) or (ABOVE.search(before) and DRAFT.search(before)))))
    got = {int(re.match(r"\d+", r["number"])[0]) for r in recs}
    blank = sorted(set(blank) - got)
    return recs, blank, [n for n in range(first, last + 1) if n not in got and n not in set(blank)]


def build(source: Path) -> dict[str, dict]:
    out = {}
    for doc, v in VOLUMES.items():
        pdf = source / v["file"]
        if hashlib.sha256(pdf.read_bytes()).hexdigest() != v["sha256"]:
            sys.exit(f"{v['file']}: not the file the owner supplied (SHA-256 differs)")
        pages = pages_of(pdf)
        recs, blank, missing = split(pages, v["first"], v["last"])
        out[doc] = dict(pages=pages, recs=recs, blank=blank, missing=missing,
                        text="".join(f"[[page {i}]]\n{t.rstrip()}\n" for i, t in enumerate(pages, 1)))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--source", type=Path, required=True); ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--check", action="store_true"); a = ap.parse_args()
    bad = 0
    for doc, d in build(a.source).items():
        files = {f"{doc}.txt": d["text"].encode("utf-8"),
                 f"{doc}.paragraphs.jsonl": "".join(json.dumps(dict(doc_id=doc, **r), ensure_ascii=False) + "\n" for r in d["recs"]).encode("utf-8")}
        for n, b in files.items():
            p = a.out / n
            if a.check: same = p.is_file() and p.read_bytes() == b; bad += not same
            else: a.out.mkdir(parents=True, exist_ok=True); p.write_bytes(b)
        print(json.dumps(dict(doc=doc, pages=len(d["pages"]), with_text=len({re.match(r'\d+', r['number'])[0] for r in d["recs"]}), lettered=sum(r["number"][-1].isalpha() for r in d["recs"]),
              blank=len(d["blank"]), not_found=d["missing"], no_heading=sum(not r["heading"] for r in d["recs"]),
              draft=[r["number"] for r in d["recs"] if r["draft_wording"]], sha256={n: hashlib.sha256(b).hexdigest() for n, b in files.items()})))
    if a.check: print("check:", "identical" if not bad else f"{bad} file(s) differ"); sys.exit(bool(bad))


if __name__ == "__main__":
    main()
