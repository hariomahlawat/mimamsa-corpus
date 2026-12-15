"""Rules-only cover-page metadata for judgments and orders (brief, pipeline step 4; P2 design section 3).

Only what is printed is taken. Nothing comes from a file name or a URL. A field the rules cannot fill stays null or
empty, and every result carries the reason codes that explain gaps, so a reviewer can audit each record.
"""
from __future__ import annotations

import re
from datetime import date

_WS = re.compile(r"[ \t ]+")
_GARBAGE = re.compile(r"^[\W_\d]*")                      # leading dots, dashes, numbering and mojibake
_DATE = r"(\d{1,2})\s*[./-]\s*(\d{1,2})\s*[./-]\s*(\d{4}|\d{2})"

CASE = re.compile(
    r"(?<![A-Za-z])("
    r"O\s?\.?\s?A|T\s?\.?\s?A|M\s?\.?\s?A|R\s?\.?\s?A|C\s?\.?\s?A|E\s?\.?\s?A|C\s?\.?\s?P"
    r"|Original\s+Application|Transfer(?:red)?\s+Application|Misc(?:ellaneous|\.)?\s+Application"
    r"|Review\s+Application|Execution\s+Application|Contempt\s+(?:Application|Petition|Case)"
    r")[\s.\-–:�]{0,4}(?:\((?:[A-Za-z]{1,4})\)\s*)?(?:No\.?\s*)?[-–:�]?\s*(\d{1,4})\s*(\([A-Z]\))?\s*(?:/|-|–|\s+of\s+)\s*(\d{4}|\d{2})(?!\d)",
    re.I)
HEADING = re.compile(r"ARMED\s+FORCES\s+TRIBUNAL[\s,]*(?:\(?\s*(PRINCIPAL|REGIONAL)\s+BENCH\s*\)?)?[\s,:-]*([A-Z][A-Za-z]+)?", re.I)
JUDGE = re.compile(r"HON\W{0,3}BLE\s+(.{3,160}?)[\s,]*(MEMBER\s*\(\s*[JA]\s*\)|CHAIRPERSON)", re.I | re.S)
ORDER_HEAD = re.compile(r"^\s*(?:\d{1,2}[./-]\d{1,2}[./-]\d{2,4}\s*\.?\s*)?(?:COMMON\s+)?(?:J\s?U\s?D\s?G\s?E?\s?M\s?E\s?N\s?T|O\s?R\s?D\s?E\s?R|JUDGMENT\s*(?:&|AND)\s*ORDER)\s*:?\s*$", re.I | re.M)
DATE_LABEL = re.compile(r"Date\s+of\s+(?:the\s+)?(?:Judgment|Judgement|Order|Decision|Pronouncement)[^:\n]{0,30}:?\s*" + _DATE, re.I)
DATE_LINE = re.compile(r"^\s*(?:Dated?\s*:?\s*)?" + _DATE + r"\s*\.?\s*(?:(?:COMMON\s+)?ORDER\s*)?$", re.I | re.M)
APPLICANT = re.compile(r"\b(Applicants?|Petitioners?|Appellants?)\b\.?", re.I)
VERSUS = re.compile(r"^\W*(?:versus|vs\.?|v/s)\W*$", re.I)
RESPONDENT = re.compile(r"\b(Respondents?|Opposite\s+Part(?:y|ies))\b\.?", re.I)
OUTCOME = re.compile(
    r"\b(?:O\.?\s?A|T\.?\s?A|M\.?\s?A|R\.?\s?A|C\.?\s?A|application|petition|appeal)s?\b[^.;]{0,90}?\b(?:is|are|stands?)\s+"
    r"(?:hereby\s+|accordingly\s+|therefore\s+|thus\s+)?(partly\s+allowed|partially\s+allowed|allowed|dismissed|disposed\s+of|disposed|remanded)",
    re.I)
RANK_TAIL = re.compile(r"\b(?:Ex|Sep|Rfn|Gnr|Spr|Sigmn|Nk|L/?Nk|Lnk|Hav|Nb\s*Sub|Sub|Sub\s*Maj|Sgt|Cpl|Cdr|Capt|Maj|Col|No\.?\s*[\dA-Z-]+)(?:\s*\([A-Z]{1,4}\))?[\s.,-]*$", re.I)
# long forms are written in the tribunal's own abbreviation so that one case number appears once
LONG_FORMS = (("original", "OA"), ("transfer", "TA"), ("misc", "MA"), ("review", "RA"), ("execution", "EA"),
              ("contempt application", "CA"), ("contempt petition", "CP"), ("contempt case", "CA"))
NEUTRAL = re.compile(r"\b(\d{4})\s+INSC\s+(\d{1,5})\b")


def _clean(line: str) -> str:
    s = _GARBAGE.sub("", _WS.sub(" ", line.replace("�", " "))).strip(" ,;:-–")
    return re.sub(r"[^\w).]+$", "", s)


def _iso(d: str, m: str, y: str) -> str | None:
    yy = int(y) + (2000 if len(y) == 2 else 0)
    try:
        return date(yy, int(m), int(d)).isoformat()
    except ValueError:
        return None


def _pages(text: str) -> list[str]:
    parts = re.split(r"^\[\[page \d+\]\]\n", text, flags=re.M)
    return [p for p in parts[1:]] if len(parts) > 1 else [text]


def aft_cover(text: str) -> dict:
    """Cover-page fields of an AFT judgment or order from its page-format text."""
    pages = _pages(text)
    head = "\n".join(pages[:2])
    lines = [l for l in head.split("\n")]
    flags: list[str] = []

    # end of the cover: the order or judgment heading, else the first numbered paragraph
    m_end = ORDER_HEAD.search(head)
    after = max([0] + [x.end() for x in RESPONDENT.finditer(head[:m_end.start() if m_end else len(head)])]
                + [x.end() for x in JUDGE.finditer(head[:m_end.start() if m_end else len(head)])])
    m_par = re.compile(r"^\s*1\s*\.\s+\S", re.M).search(head, after)
    end = min([x.start() for x in (m_end, m_par) if x] or [len(head)])
    cover = head[:end]

    h = HEADING.search(head)
    court = "Armed Forces Tribunal" if h else None
    bench = None
    if h and h.group(1):
        place = (h.group(2) or "").strip()
        bench = f"AFT {h.group(1).title()} Bench" + (f" {place.title()}" if place and place.lower() not in ("at",) else "")
    if not h:
        flags.append("NO_PRINTED_TRIBUNAL_HEADING")

    cases, seen = [], set()
    for c in CASE.finditer(cover):
        g = _WS.sub(" ", c.group(1)).lower()
        pref = re.sub(r"[\s.]", "", c.group(1)).upper() if len(g) <= 7 else next(
            (ab for key, ab in LONG_FORMS if g.startswith(key)), g.title())
        yr = c.group(4) if len(c.group(4)) == 4 else f"20{c.group(4)}"
        val = f"{pref} {int(c.group(2))}{c.group(3) or ''}/{yr}"
        if val not in seen:
            seen.add(val)
            cases.append(val)
    if not cases:
        flags.append("NO_CASE_NUMBER_ON_COVER")

    judges = []
    for j in JUDGE.finditer(cover if JUDGE.search(cover) else head):
        name = re.sub(r"[\s,]*\bOFFICIATING$", "", _WS.sub(" ", j.group(1).replace("\n", " ")).strip(" ,")).strip(" ,")
        if name and name not in judges and len(name) < 120:
            judges.append(name)
    if not judges:
        flags.append("NO_CORAM_ON_COVER")

    # parties: the first line of the block that ends at the applicant marker, and the first line after "Versus"
    pet = resp = None
    cl = cover.split("\n")
    ai = next((i for i, l in enumerate(cl) if APPLICANT.search(l) and not re.search(r"practitioner|counsel|advocate|for\s+the", l, re.I)), None)
    vi = next((i for i, l in enumerate(cl) if VERSUS.match(l.strip()) or re.match(r"^\W*versus\W*$", l.strip(), re.I)), None)
    if ai is not None:
        start = 0
        for i in range(ai - 1, -1, -1):
            l = cl[i]
            if CASE.search(l) or HEADING.search(l) or re.search(r"MEMBER\s*\(|P\s*R\s*E\s*S\s*E\s*N\s*T|BENCH|GUWAHATI|Registry|Notes of the Orders|^\W*\(\s*(?:in\s+)?[A-Z]{1,3}\b", l, re.I):
                start = i + 1
                break
        block = [_clean(l) for l in cl[start:ai + 1]]
        block = [b for b in block if b and not APPLICANT.fullmatch(b.strip(". "))]
        if block:
            first = block[0]
            # a service number and rank printed on their own line continue with the name on the next line
            if len(block) > 1 and RANK_TAIL.search(first) and not APPLICANT.search(first):
                first = f"{first} {block[1]}"
            pet = _clean(APPLICANT.sub("", first)).strip(" .,") or None
    if vi is not None:
        for l in cl[vi + 1:vi + 6]:
            b = _clean(l)
            if b:
                resp = _clean(RESPONDENT.sub("", b)).strip(" .,") or None
                break
    if not pet or not resp:
        flags.append("PARTIES_NOT_PARSED")

    issue, basis = None, None
    lab = DATE_LABEL.search(head)
    if lab:
        issue, basis = _iso(*lab.groups()), "DATE_LABEL"
    else:
        ds = sorted({x for x in (_iso(*d.groups()) for d in DATE_LINE.finditer(text)) if x})
        if len(ds) == 1:
            issue, basis = ds[0], "SINGLE_ORDER_DATE_LINE"
        elif len(ds) > 1:
            flags.append(f"MULTIPLE_ORDER_DATES:{len(ds)}")
        else:
            flags.append("NO_PRINTED_DATE")
    if issue and not ("2008-01-01" <= issue <= "2026-12-31"):
        flags.append("DATE_OUT_OF_RANGE")
        issue, basis = None, None

    tail = re.sub(r"\s+", " ", "\n".join(pages[-1:]))[-2500:]
    outs = [o.group(1).lower() for o in OUTCOME.finditer(tail)]
    outcome = None
    if outs:
        last = outs[-1]
        outcome = ("partly_allowed" if "part" in last else "disposed" if last.startswith("disposed")
                   else {"allowed": "allowed", "dismissed": "dismissed", "remanded": "remanded"}[last])
    heading = "judgment" if re.search(r"J\s?U\s?D\s?G\s?E?\s?M\s?E\s?N\s?T", (m_end.group(0) if m_end else "") + head[:end + 400], re.I) else "order"
    return {"court": court, "bench": bench, "case_numbers": cases, "judges": judges,
            "parties": {"petitioner": [pet] if pet else [], "respondent": [resp] if resp else []},
            "issue_date": issue, "issue_date_basis": basis, "outcome": outcome, "printed_heading": heading, "flags": flags}


def ecourts_index_fields(title: str, url: str, is_sc: bool) -> dict:
    """Case numbers, parties and source record from the source system's own index title (eCourts / e-SCR, via the AWS
    Open Data mirror): 'CWP/123/2024 of A Vs B' (HC) or 'A versus B' (SC). The CNR and bench come from the object key."""
    stem = re.sub(r"\.pdf$", "", url.rsplit("/", 1)[-1], flags=re.I)
    if is_sc:
        m = re.split(r"\s+versus\s+", title, maxsplit=1, flags=re.I)
        parties = {"petitioner": [m[0].strip()], "respondent": [m[1].strip()]} if len(m) == 2 else {"petitioner": [], "respondent": []}
        return {"case_numbers": [], "parties": parties, "key_date": None,
                "source_record": {"system": "aws-open-data:indian-supreme-court-judgments", "record_id": stem,
                                  "collection": None, "act_id": None, "handle": None, "listing_raw_path": None}}
    m = re.match(r"^\s*([A-Za-z.() -]{1,25}/\d+/\d{4})\s+of\s+(.*)$", title, re.S)
    case_no = m.group(1).strip() if m else None
    sides = re.split(r"\s+V[sS]\.?\s+", m.group(2) if m else title, maxsplit=1)
    parties = ({"petitioner": [sides[0].strip()], "respondent": [sides[1].strip()]} if len(sides) == 2
               else {"petitioner": [], "respondent": []})
    bm = re.search(r"/bench=([^/]+)/", url)
    kd = re.search(r"_(\d{4}-\d{2}-\d{2})$", stem)
    return {"case_numbers": [case_no] if case_no else [], "parties": parties, "key_date": kd.group(1) if kd else None,
            "source_record": {"system": "aws-open-data:indian-high-court-judgments", "record_id": stem.split("_")[0],
                              "collection": bm.group(1) if bm else None, "act_id": None, "handle": None, "listing_raw_path": None}}


INDEX_DESCRIPTION = re.compile(r"^(Supreme Court of India|High Court of [A-Za-z&. ]+?|Allahabad High Court)\s+(\d{4}-\d{2}-\d{2})\s+(.+)$", re.S)


def neutral_citation(text: str) -> str | None:
    m = NEUTRAL.search("\n".join(_pages(text)[:1]))
    return f"{m.group(1)} INSC {m.group(2)}" if m else None
