"""V3 roadmap C1: rule-level records for the Army Rules 1954, from the held India Code document.

Input (read-only):
  --pdf   the held raw PDF of `rules-army-rules-1954` (sha256 48f52219...; any copy, it is hash-checked)
  --text  the held extracted text `data/text/rules-army-rules-1954.txt` (sha256 94b46401...; hash-checked)
Output:
  --out   a directory; records go to <out>/rules-army-rules-1954/r<key>.json, plus build_report.json
          and manifest.csv. Nothing is written anywhere else. The output directory must not be a
          corpus directory (data/sections of a corpus checkout): this is a research-candidate build.

How the document is read
  The held text was produced by pipeline/extract.py from pymupdf's line stream. This script
  rebuilds that same stream span by span and refuses to continue unless the rebuilt text is
  byte-identical to the held text. Every field cut from the document (rule text, heading,
  explanatory notes, amendment notes) is therefore an exact slice of the held text, and each
  record carries the character offsets of its slices so a quote can be machine-verified.

  Layout of this document (India Code typesetting, one body size, 11 pt Calibri):
    * a rule starts with a bold number at the left margin ("13-A.", "84", "172 to 176."),
      followed by its bold heading, then the rule text in regular type;
    * explanatory notes follow a rule under a centred "NOTES" / "NOTE" line, items numbered
      "1.", "2." at the indented margin, never bold;
    * an editorial note may be printed at the left margin as "NOTE : ..." (e.g. r.147A);
    * authority lines "(Authority: SRO ...)" are printed inside the rule text;
    * omitted rules are printed as "25. Omitted vide SRO 17.E dated 6.12.93.".
  A bold number is accepted as a rule start only if it is the next rule in sequence (the next
  integer, a lettered rule after its base, or a printed range starting at the next integer).
  Anything else in bold at the margin is reported and kept as text (e.g. a heading that wraps
  onto a line beginning "52.").

Rules followed (roadmap standing rules)
  * Explanatory notes are never put in the rule-text field: they go to `explanatory_notes`.
  * Nothing is guessed. A publication date is never used as an effective date. An authority line
    that names an instrument without saying what it changed is recorded as `authority_cited`,
    not as an amendment of a particular kind.
  * The status of every record is the state as printed in the held compilation. The amendment
    chain to the present (roadmap C6) is not resolved here.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

PARENT = "rules-army-rules-1954"
SCHEMA_VERSION = "0.3.0"
BUILDER = "V3-C1/build_army_rule_records.py"
BUILDER_VERSION = "1"
PDF_SHA256 = "48f52219121bf74d070bc832e4573f2f512b239e0a0441ba96b1daca2983a727"
TEXT_SHA256 = "94b464018d4c36fd62d1713bee6adbf48b4d711e04098125085c1da2904d5976"
NOTES_LABEL = "notes printed in the official publication; not rule text"
EDITORIAL_LABEL = "editorial note printed with the rule in the official publication; not rule text"
APPENDED_LABEL = "material printed after the rule in the official publication; not rule text"
STATUS_BASIS = ("State as printed in the held India Code compilation (status read 2026-11-21). "
                "Amendment chain to the present not verified (roadmap C6).")

LEFT_X = 72.0           # rule numbers and rule text margin
INDENT_X = 108.0        # note items and sub-rule numbers
CENTRE_MIN_X = 200.0    # NOTES / NOTE / CHAPTER captions are centred
CAPTION_MIN_X = 140.0   # group headings before a rule start at least this far in
X_TOL = 3.0

RULE_NUM_PREFIX = re.compile(r"^\s*(\d{1,3})(?:-?([A-Z]))?(?:\s+to\s+(\d{1,3}))?\s*\.?(?=\s|$)")
SECTION_CAPTION = re.compile(r"^\s*SECTION\s+([IVX]+|\d+)\b")
APPENDED_CAPTION = re.compile(r"^\s*ORDER\s*$")
CHAPTER = re.compile(r"^\s*CHAPTER\s+([IVXLC]+)\s*$")
NOTES_CAPTION = re.compile(r"^\s*NOTES?\s*$")
EDITORIAL_NOTE = re.compile(r"^\s*NOTE\s*:\s*")
NOTE_ITEM = re.compile(r"^\s*(\d{1,2})\s*\.?\s*$")
AUTHORITY = re.compile(r"\(\s*Authority\s*:?\s*(?P<by>[^)]*?)\s*\)\s*\.?", re.S)
SRO_REF = re.compile(r"^\s*\((?P<by>SRO\s*[0-9]+\s*/\s*[0-9]+)\)\s*\.?\s*$")
GONE = re.compile(r"^\s*(?P<verb>Omitted|Cancelled|Deleted|Rep(?:ealed|\.))\s+(?:vide|by)\s+(?P<by>.+?)\s*\.?\s*$", re.S)
DEEMED_INSERT = re.compile(r"deemed\s+always\s+to\s+have\s+been\s+inserted", re.I)
INSTRUMENT_IN_NOTE = re.compile(r"(Ministry of Defence\s+Gazette\s+Notification\s+No\.?\s*[A-Z0-9-]+\s+dated\s+[^.\n]+?\d{4})", re.S)
PAGE_MARK = re.compile(r"\[\[page (\d+)\]\]")


# ---------------------------------------------------------------- the span stream

@dataclass
class Span:
    start: int          # offset in the held text
    end: int
    page: int
    line: int           # global line index
    x: float            # x of the line the span sits on
    bold: bool
    text: str


@dataclass
class Line:
    idx: int
    page: int
    x: float
    start: int
    end: int
    text: str
    spans: list          # list[Span], non-blank only

    @property
    def first_bold(self) -> bool:
        return bool(self.spans) and self.spans[0].bold


def read_stream(pdf_path: Path) -> tuple[str, list[Line]]:
    """Rebuild pipeline/extract.py's text with per-span offsets and style. Same rules as
    extract.page_text: diagonal lines (watermark) dropped, blank lines dropped, lines rstripped,
    lines joined by '\\n' within a block, blocks by '\\n\\n', pages wrapped in [[page n]] markers."""
    import pymupdf  # imported here so the record logic can be tested without it

    out = io.StringIO()
    pos = 0
    lines: list[Line] = []

    def emit(s: str) -> None:
        nonlocal pos
        out.write(s)
        pos += len(s)

    with pymupdf.open(pdf_path) as pdf:
        for pno, page in enumerate(pdf, 1):
            if pno > 1:
                emit("\n")
            emit(f"[[page {pno}]]\n")
            first_block = True
            for block in page.get_text("dict").get("blocks", []):
                kept = []
                for ln in block.get("lines", []):
                    dx, dy = ln["dir"]
                    if abs(dy) > 0.2 and abs(dx) > 0.2:
                        continue
                    text = "".join(s["text"] for s in ln["spans"])
                    if text.strip():
                        kept.append(ln)
                if not kept:
                    continue
                if not first_block:
                    emit("\n\n")
                first_block = False
                for k, ln in enumerate(kept):
                    if k:
                        emit("\n")
                    line_start = pos
                    full = "".join(s["text"] for s in ln["spans"]).rstrip()
                    spans, cursor = [], 0
                    for s in ln["spans"]:
                        t = s["text"]
                        a, b = cursor, min(cursor + len(t), len(full))
                        cursor += len(t)
                        if a >= len(full) or not t.strip():
                            continue
                        seg = full[a:b]
                        spans.append(Span(line_start + a, line_start + b, pno, len(lines),
                                          ln["bbox"][0], bool(s["flags"] & 16), seg))
                    emit(full)
                    lines.append(Line(len(lines), pno, ln["bbox"][0], line_start, pos, full, spans))
            emit("\n")
    return out.getvalue(), lines


# ---------------------------------------------------------------- structure

def _near(x: float, target: float) -> bool:
    return abs(x - target) <= X_TOL


def _num_key(base: int, letter: str | None) -> tuple[int, str]:
    return (base, letter or "")


def rule_start(line: Line, expected_next: int, last: tuple[int, str] | None):
    """(numbers, printed, prefix_len) if the line starts a rule in sequence, else None.
    numbers: list of (int, letter) the line covers ('172 to 176' -> five). prefix_len: characters
    of the first span taken by the number (the rest of a span like '147A. Copy of ...' is heading)."""
    if not line.first_bold or not _near(line.x, LEFT_X):
        return None
    m = RULE_NUM_PREFIX.match(line.spans[0].text)
    if not m:
        return None
    base, letter, upto = int(m.group(1)), m.group(2), m.group(3)
    printed = m.group(0).strip()
    if upto:
        if base != expected_next or int(upto) <= base:
            return None
        return [(n, None) for n in range(base, int(upto) + 1)], printed, m.end()
    if letter:
        if last is None or base != last[0] or letter <= (last[1] or ""):
            return None
        return [(base, letter)], printed, m.end()
    if base != expected_next:
        return None
    return [(base, None)], printed, m.end()


def _caption_like(ln: Line) -> bool:
    t = ln.text.strip()
    if not ln.spans or ln.x < CAPTION_MIN_X or len(t) > 100 or NOTES_CAPTION.match(t) or NOTE_ITEM.match(t)             or GONE.match(t):
        return False
    return all(s.bold for s in ln.spans) or (t.upper() == t and any(c.isalpha() for c in t)) \
        or bool(SECTION_CAPTION.match(t))


def segment(full: str, lines: list[Line]) -> tuple[list[dict], dict]:
    """Cut the line stream into rule units.

    Pass 1 finds rule starts in sequence. Pass 2 attaches the centred captions printed just before a
    rule (chapter caption and title, 'SECTION n - ...', group headings such as 'Framing Charges') to
    that rule, so they end the previous unit and never fall into its text or notes. Inside a unit,
    a centred NOTES/NOTE caption starts the explanatory notes; a margin 'NOTE :' line starts an
    editorial note; a centred 'ORDER' caption starts material appended after the rule."""
    diag = {"out_of_sequence_bold_numbers": [], "editorial_notes": [], "appended_material": [],
            "chapters": [], "group_headings": []}
    starts = []
    expected, last = 1, None
    for ln in lines:
        st = rule_start(ln, expected, last)
        if st is None:
            if ln.first_bold and _near(ln.x, LEFT_X) and RULE_NUM_PREFIX.match(ln.spans[0].text):
                diag["out_of_sequence_bold_numbers"].append(
                    {"printed": ln.spans[0].text.strip(), "page": ln.page, "expected_next": expected,
                     "kept_as": "text of the current unit"})
            continue
        starts.append((ln.idx, st))
        last = st[0][-1]
        expected = last[0] + 1

    units: list[dict] = []
    chapter, section_caption, group = None, None, None
    prev_end = 0
    for k, (i, (numbers, printed, prefix_len)) in enumerate(starts):
        j = i
        while j - 1 >= prev_end and _caption_like(lines[j - 1]):
            j -= 1
        if units:
            units[-1]["end_line"] = j
        caps = [lines[x] for x in range(j, i)]
        ch_at = [n for n, c in enumerate(caps) if CHAPTER.match(c.text.strip())]
        if ch_at and ch_at[0] > 0 and not units:
            diag["captions_in_preamble"] = [c.text.strip() for c in caps[:ch_at[0]]]
            caps = caps[ch_at[0]:]
        x = 0
        while x < len(caps):
            t = caps[x].text.strip()
            m = CHAPTER.match(t)
            if m:
                title = caps[x + 1].text.strip() if x + 1 < len(caps) else None
                chapter = {"number": m.group(1), "title": title}
                section_caption, group = None, None
                diag["chapters"].append({"number": m.group(1), "title": title, "page": caps[x].page})
                x += 2
                continue
            if SECTION_CAPTION.match(t):
                section_caption, group = t, None
            else:
                group = t if group is None or x == 0 or not caps[x - 1].text.strip() else group + " " + t
            diag["group_headings"].append({"text": t, "page": caps[x].page, "before_rule": printed})
            x += 1
        units.append({"numbers": numbers, "printed": printed, "prefix_len": prefix_len,
                      "chapter": dict(chapter) if chapter else None,
                      "group_headings": {"section": section_caption, "heading": group},
                      "start_line": i, "end_line": len(lines)})
        prev_end = i + 1
    first_rule_line = starts[0][0] if starts else 0
    diag["preamble"] = {"end_offset": lines[first_rule_line].start if starts else 0}

    for u in units:
        mode = "body"
        u["notes_line"], u["editorial_lines"], u["appended_line"] = None, [], None
        for ln in lines[u["start_line"] + 1:u["end_line"]]:
            t = ln.text.strip()
            if NOTES_CAPTION.match(t) and ln.x >= CENTRE_MIN_X and mode != "notes":
                u["notes_line"] = ln.idx
                mode = "notes"
            elif mode == "body" and EDITORIAL_NOTE.match(t):
                u["editorial_lines"].append(ln.idx)
                diag["editorial_notes"].append({"page": ln.page, "rule": u["printed"]})
                mode = "editorial"
            elif mode == "editorial":
                u["editorial_lines"].append(ln.idx)
            elif mode == "body" and ln.x >= CENTRE_MIN_X and APPENDED_CAPTION.match(t):
                u["appended_line"] = ln.idx
                diag["appended_material"].append({"page": ln.page, "rule": u["printed"], "caption": t})
                mode = "appended"
    return units, diag


# ---------------------------------------------------------------- record fields

def _trim(full: str, a: int, b: int) -> tuple[int, int]:
    """Shrink [a, b) to drop surrounding whitespace and dangling page markers."""
    while True:
        old = (a, b)
        while a < b and full[a].isspace():
            a += 1
        while b > a and full[b - 1].isspace():
            b -= 1
        m = re.search(r"\[\[page \d+\]\]$", full[a:b])
        if m:
            b = a + m.start()
        m = re.match(r"^\[\[page \d+\]\]", full[a:b])
        if m:
            a += m.end()
        if (a, b) == old:
            return a, b


def _pages(full: str, a: int, b: int, start_page: int) -> tuple[int, int]:
    marks = [int(p) for p in PAGE_MARK.findall(full[a:b])]
    return start_page, (marks[-1] if marks else start_page)


def _slice(full: str, a: int, b: int) -> dict | None:
    a, b = _trim(full, a, b)
    if a >= b:
        return None
    return {"text": full[a:b], "start": a, "end": b}


def split_notes(full: str, lines: list[Line], first: int, last: int, caption_printed: bool = True) -> list[dict]:
    """Items of one NOTES block, lines[first:last] (caption excluded)."""
    items: list[dict] = []
    cur = None
    for ln in lines[first:last]:
        m = NOTE_ITEM.match(ln.text)
        if m and not ln.first_bold:
            cur = {"number": m.group(1), "page": ln.page, "a": ln.end, "b": ln.end}
            items.append(cur)
            continue
        if cur is None:
            cur = {"number": None, "page": ln.page, "a": ln.start, "b": ln.end}
            items.append(cur)
        cur["b"] = ln.end
    out = []
    for it in items:
        s = _slice(full, it["a"], it["b"])
        if s is None:
            continue
        out.append({"label": NOTES_LABEL, "number": it["number"], "text": s["text"], "page": it["page"],
                    "caption_printed": caption_printed,
                    "source_char_start": s["start"], "source_char_end": s["end"]})
    return out


NOTES_STYLE = re.compile(r"notes?\s+thereto|\bsee\s+(?:AR|AA)\b|\bAA\.?\s*ss?\.\s*\d|\bRegs\.?\s+Army\b|\bAR\s+\d", re.I)
BARE_ITEM_ONE = re.compile(r"(?m)^1\.\s*\n(?=[A-Z])")


def notes_style_suspects(text: str | None) -> list[str]:
    """Signs that explanatory-note wording sits in a rule-text field: the abbreviations the notes
    use (AR, AA.s, 'notes thereto', Regs Army) which the rules themselves do not, or a bare '1.'
    item line (rules number sub-rules '(1)')."""
    if not text:
        return []
    hits = [m.group(0) for m in NOTES_STYLE.finditer(text)]
    if BARE_ITEM_ONE.search(text):
        hits.append("bare item '1.'")
    return hits


def _history(action, by, note_text, origin):
    return {"action": action, "by_ref_raw": by, "by_doc_id": None, "effective_date": None,
            "effective_date_raw": None, "footnote_text": note_text, "confidence": "extracted",
            "origin": origin}


def build_records(full: str, lines: list[Line], units: list[dict], provenance: dict,
                  uncaptioned: dict | None = None) -> list[dict]:
    """uncaptioned: {rule number: held-text offset where captionless notes start} (reviewed list)."""
    records = []
    by_start = {ln.start: ln.idx for ln in lines}
    for u in units:
        start_ln = lines[u["start_line"]]
        u.setdefault("notes_caption_printed", True)
        off = (uncaptioned or {}).get(u["printed"].rstrip(". "))
        if off is not None:
            idx = by_start.get(off)
            if idx is None or not (u["start_line"] < idx < u["end_line"]) or u["notes_line"] is not None:
                raise ValueError(f"uncaptioned-notes entry for rule {u['printed']} does not fit the text")
            u["notes_line"], u["notes_caption_printed"], u["notes_first"] = idx, False, idx
        cuts = [u["end_line"]]
        for c in (u["notes_line"], u["appended_line"], (u["editorial_lines"] or [None])[0]):
            if c is not None:
                cuts.append(c)
        body_end_line = min(cuts)
        body_end = lines[body_end_line].start if body_end_line < len(lines) else len(full)
        unit_end = lines[u["end_line"]].start if u["end_line"] < len(lines) else len(full)

        # heading = bold text right after the number; text = from the first regular span
        spans = [s for ln in lines[u["start_line"]:body_end_line] for s in ln.spans]
        num_span = spans[0]
        head_parts: list[tuple[int, int]] = []
        if num_span.start + u["prefix_len"] < num_span.end and num_span.text[u["prefix_len"]:].strip():
            head_parts.append((num_span.start + u["prefix_len"], num_span.end))
        rest_start = None
        for s in spans[1:]:
            if s.bold and rest_start is None:
                head_parts.append((s.start, s.end))
                continue
            rest_start = s.start
            break
        h = _slice(full, head_parts[0][0], head_parts[-1][1]) if head_parts else None
        heading = (re.sub(r"\s+", " ", h["text"]).strip().rstrip(".").strip() + ".") if h else None
        a = rest_start if rest_start is not None else (head_parts[-1][1] if head_parts else num_span.end)
        while a < body_end and full[a] in " .\t":       # the full stop closing the heading
            a += 1
        body = _slice(full, a, body_end)
        text = body["text"] if body else None
        if text is None and h and GONE.match(h["text"]):
            # '172 to 176. Cancelled vide ...' is printed in bold: it is the omission, not a heading
            body, text, heading = h, h["text"], None

        history: list[dict] = []
        status, status_note = "in_force", STATUS_BASIS
        gone = GONE.match(text or "")
        if gone:
            history.append(_history("omitted", gone.group("by").strip(), text, "inline"))
            status = "omitted"
            status_note = f"Printed in the held compilation as: '{text}'. " + STATUS_BASIS
        for m in AUTHORITY.finditer(text or ""):
            history.append(_history("authority_cited", re.sub(r"\s+", " ", m.group("by")).strip(),
                                    m.group(0), "inline"))
        for raw in (text or "").splitlines():
            m = SRO_REF.match(raw)
            if m:
                history.append(_history("authority_cited", re.sub(r"\s+", " ", m.group("by")), raw.strip(),
                                        "inline"))
        editorial = []
        if u["editorial_lines"]:
            e_end = lines[u["notes_line"]].start if u["notes_line"] is not None else unit_end
            e = _slice(full, lines[u["editorial_lines"][0]].start, e_end)
            if e:
                editorial.append(e)
                inst = INSTRUMENT_IN_NOTE.search(e["text"])
                by = re.sub(r"\s+", " ", inst.group(1)) if inst else None
                if DEEMED_INSERT.search(e["text"]):
                    history.append(_history("inserted", by, e["text"], "inline"))
                    if status == "in_force":
                        status = "amended"
                        status_note = ("Editorial note in the held compilation records insertion, deemed "
                                       "always to have been inserted. " + STATUS_BASIS)
        appended = []
        if u["appended_line"] is not None:
            a_end = lines[u["notes_line"]].start if (u["notes_line"] or -1) > u["appended_line"] else unit_end
            ap = _slice(full, lines[u["appended_line"]].start, a_end)
            if ap:
                appended.append({"label": APPENDED_LABEL, "text": ap["text"], "page": lines[u["appended_line"]].page,
                                 "source_char_start": ap["start"], "source_char_end": ap["end"]})
        notes = []
        if u["notes_line"] is not None:
            first = u.get("notes_first", u["notes_line"] + 1)
            notes = split_notes(full, lines, first, u["end_line"], u["notes_caption_printed"])

        page_start, page_end = _pages(full, start_ln.start, (body or {"end": start_ln.end})["end"], start_ln.page)
        if notes:
            page_end = max(page_end, max(n["page"] for n in notes),
                           _pages(full, notes[-1]["source_char_start"], notes[-1]["source_char_end"],
                                  notes[-1]["page"])[1])
        for base, letter in u["numbers"]:
            number = f"{base}{letter or ''}"
            key = "r" + number.lower()
            rec = {
                "schema_version": SCHEMA_VERSION,
                "section_id": f"{PARENT}#{key}",
                "parent_doc_id": PARENT,
                "unit": "rule",
                "number": number,
                "number_as_printed": u["printed"],
                "heading": heading,
                "chapter": dict(u["chapter"]) if u["chapter"] else None,
                "order": len(records) + 1,
                "text": text,
                "page_start": page_start,
                "page_end": page_end,
                "status": status,
                "status_note": status_note,
                "amendment_history": [dict(h) for h in history],
                "explanatory_notes": [dict(n) for n in notes],
                "editorial_notes": [{"label": EDITORIAL_LABEL, "text": e["text"], "source_char_start": e["start"],
                                     "source_char_end": e["end"]} for e in editorial],
                "appended_material": [dict(x) for x in appended],
                "group_headings": dict(u["group_headings"]),
                "notes": [],
                "source_record": provenance["source_record"],
                "source_provenance": {
                    "source_doc_id": PARENT,
                    "source_sha256": PDF_SHA256,
                    "text_sha256": TEXT_SHA256,
                    "text_path": f"data/text/{PARENT}.txt",
                    "source_url": provenance["source_url"],
                    "retrieved_at": provenance["retrieved_at"],
                    "text_char_start": body["start"] if body else None,
                    "text_char_end": body["end"] if body else None,
                    "unit_char_start": start_ln.start,
                    "unit_char_end": _trim(full, start_ln.start, unit_end)[1],
                    "builder": BUILDER,
                    "builder_version": BUILDER_VERSION,
                },
                "field_provenance": {"text": "rule", "heading": "rule", "chapter": "rule", "status": "rule",
                                     "amendment_history": "rule", "explanatory_notes": "rule",
                                     "editorial_notes": "rule", "appended_material": "rule",
                                     "group_headings": "rule"},
            }
            records.append(rec)
    return records


# ---------------------------------------------------------------- run

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def manual_coverage(records: list[dict], manual_ids: list[str], reasons: dict) -> list[dict]:
    have = {r["number"].lower() for r in records}
    rows = []
    for pid in manual_ids:
        n = pid.split(".", 1)[1].lower()
        if n in have:
            rows.append({"provision": pid, "state": "RECORD_HELD", "section_id": f"{PARENT}#r{n}", "reason": ""})
        else:
            rows.append({"provision": pid, "state": "NO_RECORD_REASON_RECORDED" if pid in reasons else "NO_RECORD_NO_REASON",
                         "section_id": "", "reason": reasons.get(pid, "")})
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pdf", required=True, type=Path)
    ap.add_argument("--text", required=True, type=Path)
    ap.add_argument("--meta", required=True, type=Path, help="held data/meta/rules-army-rules-1954.json")
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)

    if (a.out / "data" / "meta").exists() or a.out.name == "sections":
        print("refusing: --out looks like a corpus directory", file=sys.stderr)
        return 2
    if sha256_file(a.pdf) != PDF_SHA256:
        print("refusing: PDF hash does not match the held document", file=sys.stderr)
        return 2
    if sha256_file(a.text) != TEXT_SHA256:
        print("refusing: text hash does not match the held text", file=sys.stderr)
        return 2
    meta = json.loads(a.meta.read_text(encoding="utf-8"))
    if meta.get("doc_id") != PARENT or meta.get("sha256") != PDF_SHA256:
        print("refusing: metadata is not the held record for this document", file=sys.stderr)
        return 2
    held = a.text.read_bytes().decode("utf-8")
    full, lines = read_stream(a.pdf)
    if full != held:
        i = next((k for k in range(min(len(full), len(held))) if full[k] != held[k]), min(len(full), len(held)))
        print(f"refusing: rebuilt text differs from the held text at offset {i}", file=sys.stderr)
        return 3
    here = Path(__file__).resolve().parent
    units, diag = segment(full, lines)
    sr = meta.get("source_record") or {}
    provenance = {"source_url": meta["source_url"], "retrieved_at": meta["retrieved_at"],
                  "source_record": {"system": sr.get("system"), "record_id": sr.get("record_id"),
                                    "handle": sr.get("handle"), "listing_raw_path": sr.get("listing_raw_path")}}
    unc = json.loads((here / "uncaptioned_notes.json").read_text(encoding="utf-8"))
    if unc["text_sha256"] != TEXT_SHA256:
        print("refusing: uncaptioned_notes.json was reviewed against a different text", file=sys.stderr)
        return 2
    records = build_records(full, lines, units, provenance,
                            {i["rule"]: i["notes_start_offset"] for i in unc["items"]})

    out_dir = a.out / PARENT
    out_dir.mkdir(parents=True, exist_ok=True)
    stale = {p.name for p in out_dir.glob("*.json")}
    manifest = []
    for r in records:
        name = r["section_id"].split("#")[1] + ".json"
        data = (json.dumps(r, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        (out_dir / name).write_bytes(data)
        stale.discard(name)
        manifest.append({"section_id": r["section_id"], "number": r["number"],
                         "number_as_printed": r["number_as_printed"], "status": r["status"],
                         "page_start": r["page_start"], "page_end": r["page_end"],
                         "amendment_entries": len(r["amendment_history"]),
                         "amendment_actions": ";".join(h["action"] for h in r["amendment_history"]),
                         "explanatory_note_items": len(r["explanatory_notes"]),
                         "editorial_notes": len(r["editorial_notes"]),
                         "text_chars": len(r["text"] or ""),
                         "text_char_start": r["source_provenance"]["text_char_start"],
                         "text_char_end": r["source_provenance"]["text_char_end"],
                         "record_sha256": hashlib.sha256(data).hexdigest()})
    if stale:
        print(f"note: {len(stale)} file(s) in the output directory were not produced by this run "
              f"and were left in place: {sorted(stale)[:5]}", file=sys.stderr)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(manifest[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(manifest)
    (a.out / "manifest.csv").write_text(buf.getvalue(), encoding="utf-8")

    manual_ids = json.loads((here / "manual_provision_rule_ids.json").read_text(encoding="utf-8"))
    reasons = json.loads((here / "no_record_reasons.json").read_text(encoding="utf-8"))
    cov = manual_coverage(records, manual_ids["ids"], reasons["reasons"])
    report = {
        "builder": BUILDER, "builder_version": BUILDER_VERSION, "schema_version": SCHEMA_VERSION,
        "source_sha256": PDF_SHA256, "text_sha256": TEXT_SHA256, "rebuilt_text_identical": True,
        "units": len(units), "records": len(records),
        "status_counts": _count(r["status"] for r in records),
        "records_with_explanatory_notes": sum(1 for r in records if r["explanatory_notes"]),
        "explanatory_note_items": sum(len(r["explanatory_notes"]) for r in records),
        "records_with_amendment_history": sum(1 for r in records if r["amendment_history"]),
        "amendment_actions": _count(h["action"] for r in records for h in r["amendment_history"]),
        "records_with_editorial_notes": [r["section_id"] for r in records if r["editorial_notes"]],
        "records_with_appended_material": [r["section_id"] for r in records if r["appended_material"]],
        "group_headings": diag["group_headings"],
        "records_without_heading": [r["section_id"] for r in records if not r["heading"]],
        "records_with_uncaptioned_notes": [r["section_id"] for r in records
                                           if any(not n["caption_printed"] for n in r["explanatory_notes"])],
        "notes_style_suspects_in_rule_text": {r["section_id"]: notes_style_suspects(r["text"]) for r in records
                                              if notes_style_suspects(r["text"])},
        "chapters": diag["chapters"],
        "out_of_sequence_bold_numbers": diag["out_of_sequence_bold_numbers"],
        "preamble_chars_not_in_any_record": diag["preamble"]["end_offset"],
        "captions_in_preamble": diag.get("captions_in_preamble", []),
        "manual_index": {"ids": len(manual_ids["ids"]), "source": manual_ids["source"],
                         "states": _count(c["state"] for c in cov),
                         "no_record": [c for c in cov if c["state"] != "RECORD_HELD"]},
        "records_not_in_manual_index": sorted(
            {r["section_id"] for r in records} - {c["section_id"] for c in cov if c["section_id"]}),
        "manifest_sha256": hashlib.sha256(buf.getvalue().encode("utf-8")).hexdigest(),
    }
    (a.out / "build_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                             encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("units", "records", "status_counts", "explanatory_note_items",
                                             "amendment_actions")}, ensure_ascii=False))
    return 0


def _count(it) -> dict:
    out: dict = {}
    for k in it:
        out[k] = out.get(k, 0) + 1
    return dict(sorted(out.items()))


if __name__ == "__main__":
    sys.exit(main())
