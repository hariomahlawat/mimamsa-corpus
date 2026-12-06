"""V3 Stream A: parser for the legal intelligence embedded in the owner's local collection nomenclature.

The owner's collection encodes curated legal classification in its folder hierarchy and filenames: statutory
instruments, chapters with provision ranges, sections/rules (often several per name), subjects and sub-subjects, and
case identity (parties, dates, courts, citations). This module reads names only (no document content, no OCR).

Principles:
- The original label is always kept verbatim; every interpretation is a separate, *proposed* field with a basis.
- An instrument is never guessed: it is EXPLICIT (named in the label), from ANCESTOR context (a parent folder names
  it), from a SIBLING_LABEL inference (the identical folder label sits under exactly one instrument elsewhere in the
  collection), or AMBIGUOUS (several candidates kept) / NONE.
- Bare "AFT" is the forum, not the AFT Act (owner decision recorded in the contract adapters). "AR" reads as Army
  Rules, 1954 (owner decision for this collection).
- Everything produced is a research candidate from human-curated navigation, never a legal finding.
"""
from __future__ import annotations

import re
import unicodedata

RULE = "V3A-NOMENCLATURE/1.0"

INSTRUMENTS = {
    "AA-1950": ("Army Act, 1950", "s"),
    "AR-1954": ("Army Rules, 1954", "r"),
    "AFA-1950": ("Air Force Act, 1950", "s"),
    "NA-1957": ("Navy Act, 1957", "s"),
    "AFT-2007": ("Armed Forces Tribunal Act, 2007", "s"),
    "IPC-1860": ("Indian Penal Code, 1860", "s"),
    "CRPC-1973": ("Code of Criminal Procedure, 1973", "s"),
    "IEA-1872": ("Indian Evidence Act, 1872", "s"),
    "RTI-2005": ("Right to Information Act, 2005", "s"),
    "COI-1950": ("Constitution of India", "art"),
}
# folder labels (casefolded, whitespace-normalised) that name an instrument context
INSTRUMENT_FOLDERS = {
    "army act": "AA-1950", "army rules": "AR-1954", "navy act": "NA-1957", "crpc": "CRPC-1973",
    "crpc judgments": "CRPC-1973", "ipc": "IPC-1860", "evidence law": "IEA-1872", "rti act": "RTI-2005",
    "constitution of india": "COI-1950",
}
# folders whose contents are, by their placement, about one instrument; recorded as ANCESTOR_CONTEXT_INFERRED
CONTEXT_FOLDERS = {
    "section wise case laws": "IEA-1872", "evidence compilation": "IEA-1872", "confession": "IEA-1872",
    "topic wise cases": "IPC-1860", "discipline": "AA-1950",
}
ABBR_PREFIX = {"AA": "AA-1950", "AR": "AR-1954", "AFA": "AFA-1950", "NA": "NA-1957"}
EXPLICIT_TOKENS = [(re.compile(r"\bipc\b", re.I), "IPC-1860"), (re.compile(r"\bcr\.?\s?p\.?\s?c\b", re.I), "CRPC-1973"),
                   (re.compile(r"\bevidence act\b", re.I), "IEA-1872"), (re.compile(r"\barmy act\b", re.I), "AA-1950"),
                   (re.compile(r"\barmy rules?\b", re.I), "AR-1954"), (re.compile(r"\bnavy act\b", re.I), "NA-1957")]
# abbreviations and spellings seen in labels: original kept, reading proposed, alternatives listed
LEXICON = {
    "SCM": ("Summary Court Martial", []), "DSR": ("Defence Services Regulations", []),
    "AL CL": ("Annual Leave / Casual Leave", []), "HR": ("Human Rights", ["Human Resources"]),
    "GCM": ("General Court Martial", []), "COAS": ("Chief of the Army Staff", []), "UOI": ("Union of India", []),
    "U OF I": ("Union of India", []), "DOLLI INCAPAX": ("Doli incapax (spelling)", []),
    "CULAPABLE": ("culpable (spelling)", []), "CHARACHTER": ("character (spelling)", []),
    "PWRS": ("Powers", []), "EVID": ("evidence", []), "AFT PB": ("Armed Forces Tribunal, Principal Bench", []),
    "RED INK ENTRIES": ("adverse service record entries (red ink entries)", []),
}
TOOL_FOLDERS = re.compile(r"(?i)^ilovepdf-(pdf-to-word|word-to-pdf)$")
CONTAINERS = {"untitled folder", "law & judgments", "articles & judgments", "judgments wrt hr"}
COURTS = {"SC": "Supreme Court of India", "DELHC": "Delhi High Court", "PHHC": "Punjab and Haryana High Court",
          "ALLHC": "Allahabad High Court", "GUHC": "Gauhati High Court", "CALHC": "Calcutta High Court",
          "HPHC": "Himachal Pradesh High Court", "BOMHC": "Bombay High Court", "MADHC": "Madras High Court",
          "KARHC": "Karnataka High Court", "KERHC": "Kerala High Court", "JKHC": "Jammu and Kashmir High Court",
          "RAJHC": "Rajasthan High Court", "MPHC": "Madhya Pradesh High Court", "UTHC": "Uttarakhand High Court",
          "APHC": "Andhra Pradesh High Court", "ORIHC": "Orissa High Court", "PATHC": "Patna High Court",
          "AFT": "Armed Forces Tribunal", "AFT PB": "Armed Forces Tribunal, Principal Bench"}
MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                      "september", "october", "november", "december"], 1)}
MON3 = {m[:3]: i for m, i in MONTHS.items()}

# a provision token: digits, an optional uppercase suffix ('15A', '304 B') and optional sub-clauses ('2(q)', '13 (1) (e)')
TOK = r"\d{1,3}(?:[A-Z]{1,2}(?![a-z])|\s[A-Z](?=\s*(?:$|[-,)&–—])))?(?:\s?\([0-9a-zA-Z]{1,3}\))*"
SEP = r"(?:\s*(?:,|&|(?i:\band\b|\bto\b)|[-\u2013\u2014_](?=\s*\d))\s*|\s+(?=\d{1,3}(?![\da-z])))"
PROV_LIST = rf"{TOK}(?:{SEP}{TOK})*"
CHAPTER = re.compile(r"(?i)^chapter\s+(?P<n>\d+)\s*-\s*\((?P<kind>sec|AR)\s*(?P<a>\d+)\s*-\s*(?P<b>\d+)\)\s*(?P<title>.+)$")
FOLDER_PROV = re.compile(rf"^(?P<kw>(?i:army\s+rule|rule|AR|sec(?:tion)?|s|art))\s*\.?\s*(?P<list>{PROV_LIST})(?P<rest>(?:[\s_]+.*)?)$")
FILE_PREFIX = re.compile(rf"^(?P<abbr>(?i:AA|AR|AFA|NA))\s*(?:(?i:sec(?:tion)?|rule|s|r)\b\.?\s*)?(?P<list>{PROV_LIST})(?P<rest>(?:\s*[-–—]?\s*(?=[^\d\s]|\d+[a-z]).*)?)$")
TRUNCATED = re.compile(r"~\d+$")
COPY = re.compile(r"(?:\s*-\s*Copy(?:\s*\(\d+\))?|\s*\(\d+\))+$", re.I)
TP_SCC = re.compile(r"(?i)^TP_(?P<y>\d{4})_(?P<v>\d+)_scc_(?P<p>\d+)(?:_\d+)?_(?P<rest>.+)$")
SCI_DL = re.compile(r"^(?P<diary>\d+)_(?P<dy>\d{4})_\d+_\d+_\d+_Judgement_(?P<d>\d{1,2})-(?P<m>[A-Za-z]{3})-(?P<y>\d{4})$")
KANOON = re.compile(r"^(?P<name>.+?)_on_(?P<d>\d{1,2})_(?P<m>[A-Za-z]+)_(?P<y>\d{4})(?P<tail>.*)$")
KANOON_SPACED = re.compile(r"(?i)^(?P<name>.+?)\s+On\s+(?P<d>\d{1,2})\s+(?P<m>[A-Za-z]+),?\s+(?P<y>\d{4})\s*(?:-\s*(?P<site>[A-Za-z ]+))?(?P<tail>)$")
SCI_ORDER = re.compile(r"^(?P<diary>\d+)_(?P<dy>\d{4})_\d+_\d+_\d+_(?P<kind>Order|Judgement)_(?P<d>\d{1,2})-(?P<m>[A-Za-z]{3})-(?P<y>\d{4})$")
CASE_NO_DATE = re.compile(r"^(?P<kind>OA|TA|MA|RA|WP|CWP|CA)\s*(?P<no>\d+)[-/](?P<yr>(?:19|20)\d{2})(?:[-/](?P<d>\d{2})[-/](?P<m>\d{2})[-/](?P<y>\d{4}))?(?P<tail>.*)$", re.I)
CASE_NUMBER_ANY = re.compile(r"(?i)\b(?P<kind>OA|TA|MA|RA|CWP|CRWP|LPA|SLP|W\.?P\.?\s?\(C\)|WP|CA|CRM-M)\s*(?:No\.?\s*)?(?P<no>\d{1,6})\s*[-/]\s*(?P<yr>(?:19|20)\d{2})\b")
CASE_YEAR_NOTE =re.compile(r"^(?P<name>.+?)\s*\((?P<y>(?:19|20)\d{2})\)\s*(?P<note>.*)$")
RANKS = r"(?:Ex\.?\s+)?(?:Sep|Nk|L\s?Nk|Hav|Nb\s?Sub|Sub|Sub\s?Maj|Maj|Capt|Col|Lt\s?Col|Lt|Brig|Gen|Sgt|Cpl|LAC|Wg\s?Cdr|Gp\s?Capt|Sqn\s?Ldr|Flt\s?Lt|Cdr|Smt|Gnr|Sapper|Rect)\b\.?"
PERSON_NOTE = re.compile(rf"(?i)^(?P<person>{RANKS}\s*[A-Za-z. ]+?)\s*(?:-|_|\.\.\.)\s*(?P<note>.+)$")
MANU = re.compile(r"^(?P<name>.+?)\s*\((?P<d>\d{2})\.(?P<m>\d{2})\.(?P<y>\d{4})\s*-\s*(?P<court>[A-Za-z ]+?)\)\s*(?P<tail>.*)$")
PARTY_SPLIT = re.compile(r"(?i)(?:\s+|\.)(?:vs?\.?|versus)\s+|_vs?_")
CITES = [
    ("SCC", re.compile(r"(?i)\(?(?P<y>(?:19|20)\d{2})\)?[\s_]+(?P<v>\d{1,2}|supp)[\s_]+scc[\s_]+(?P<p>\d{1,4})")),
    ("SCC_ONLINE", re.compile(r"(?i)(?P<y>(?:19|20)\d{2})\s+SCC\s+OnLine\s+(?P<c>[A-Za-z]+)\s+(?P<p>\d+)")),
    ("ILR", re.compile(r"(?i)ilr[\s_]+(?P<y>(?:19|20)\d{2})[\s_]+\(?(?P<v>\d+)\)?[\s_]+(?P<c>del|p&h|all|kar)[\s_]+(?P<p>\d+)")),
    ("AIR", re.compile(r"(?i)\bAIR[\s_]+(?P<y>(?:19|20)\d{2})[\s_]+(?P<c>SC|[A-Z][a-z]+)[\s_]+(?P<p>\d+)")),
    ("INSC", re.compile(r"(?i)\b(?P<y>20\d{2})\s+INSC\s+(?P<p>\d+)")),
]
CITE_COURT = {"SCC": "SC", "INSC": "SC"}
EMBEDDED_SEC = re.compile(r"(?i)\b(?P<unit>sec(?:tion)?|rule|regulation|para)\.?\s*(?P<n>\d{1,3}\s?[A-Z]?)\b(?P<sub>(?:\s?\([0-9a-z]{1,3}\))*)"
                          r"(?:\s*(?:of\s+(?:the\s+)?)?(?P<inst>ipc|cr\.?p\.?c|evidence act|army act|navy act|air force act|"
                          r"[A-Z][A-Za-z]{0,6}\s+Act))?")


def norm(label: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", label).split())


def key(label: str) -> str:
    return norm(label).casefold()


def split_provisions(raw: str) -> tuple[list[str], list[dict], list[str]]:
    """'71, 72 &73' -> numbers; '95 to 97' -> range; returns (numbers, ranges, flags). Small ranges are expanded with
    a flag; the raw range is always kept."""
    numbers, ranges, flags = [], [], []
    s = re.sub(r"\s+", " ", raw.strip(" ,&-_"))
    if "_" in s:
        flags.append("UNDERSCORE_READ_AS_LIST_SEPARATOR")
    s = re.sub(r"(?i)(\d{1,3})\s*(?:-|–|—|\bto\b)\s*(\d{1,3})", r"\1-\2", s)
    if re.search(r"\d\s+\d", s):
        flags.append("SPACE_READ_AS_LIST_SEPARATOR")
    parts = re.split(r"\s*(?:,|&|\band\b|_)\s*|\s+(?=\d)", s)
    for part in parts:
        part = part.strip()
        if not part:
            continue
        m = re.fullmatch(r"(\d{1,3})\s*(?:-|–|—|to)\s*(\d{1,3})", part, re.I)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            ranges.append({"raw": part, "from": str(a), "to": str(b)})
            if 0 < b - a <= 10:
                numbers.extend(str(i) for i in range(a, b + 1))
                flags.append("RANGE_EXPANDED")
            else:
                flags.append("RANGE_NOT_EXPANDED")
            continue
        m = re.fullmatch(r"(\d{1,3})\s?([A-Z]{0,2})((?:\s?\([0-9A-Za-z]{1,3}\))*)", part)
        if m:
            numbers.append(m.group(1) + m.group(2).upper() + re.sub(r"\s", "", m.group(3)))
        else:
            flags.append("UNPARSED_PROVISION_TOKEN")
    return numbers, ranges, flags


def lexicon_hits(label: str) -> list[dict]:
    up = f" {norm(label).upper()} "
    return [{"abbreviation": k, "reading": v[0], "alternatives": v[1], "status": "PROPOSED"}
            for k, v in LEXICON.items() if re.search(rf"(?<![A-Z]){re.escape(k)}(?![A-Z])", up)]


def parse_folder_segment(label: str) -> dict:
    """Classify one folder label in isolation (context is applied later by the collection pass)."""
    k = key(label)
    out = {"original_label": label, "kind": "SUBJECT", "instrument": None, "instrument_basis": None,
           "chapter": None, "provisions": [], "ranges": [], "subject_label": norm(label), "flags": [],
           "lexicon": lexicon_hits(label)}
    if TOOL_FOLDERS.match(label.strip()):
        out.update(kind="TOOL_ARTEFACT", subject_label=None, flags=["CONVERSION_TOOL_FOLDER_NOT_A_SUBJECT"])
        return out
    if k in CONTAINERS:
        out.update(kind="CONTAINER")
        return out
    if k in INSTRUMENT_FOLDERS:
        out.update(kind="INSTRUMENT", instrument=INSTRUMENT_FOLDERS[k], instrument_basis="EXPLICIT_LABEL")
        return out
    m = CHAPTER.match(norm(label))
    if m:
        kind = m["kind"].upper()
        out.update(kind="CHAPTER", chapter={"number": int(m["n"]), "title": m["title"].strip(),
                                            "range": {"from": m["a"], "to": m["b"], "unit": "rule" if kind == "AR" else "section"}},
                   subject_label=m["title"].strip())
        if kind == "AR":
            out.update(instrument="AR-1954", instrument_basis="EXPLICIT_LABEL")
        return out
    m = FOLDER_PROV.match(norm(label))
    if m and not re.fullmatch(r"(?i)s", m["kw"].strip()) or (m and re.match(r"(?i)s\s+\d", norm(label))):
        nums, ranges, flags = split_provisions(m["list"])
        if nums or ranges:
            kw = m["kw"].casefold().replace(" ", "")
            out.update(kind="PROVISION", provisions=nums, ranges=ranges, flags=flags,
                       subject_label=(m["rest"] or "").strip(" -_") or None)
            if kw in ("armyrule", "ar"):
                out.update(instrument="AR-1954", instrument_basis="EXPLICIT_LABEL")
            elif kw == "art":
                out.update(instrument="COI-1950", instrument_basis="EXPLICIT_LABEL")
            for rx, code in EXPLICIT_TOKENS:
                if rx.search(m["rest"] or ""):
                    out.update(instrument=code, instrument_basis="EXPLICIT_LABEL")
                    out["subject_label"] = (rx.sub("", out["subject_label"] or "").strip(" -_") or None)
            out["provision_unit"] = "rule" if kw in ("armyrule", "ar", "rule") else ("article" if kw == "art" else "section")
            return out
    m = re.search(r"\b(\d{2,3}[A-Z]?)$", norm(label))
    if m and not re.search(r"(?i)cases?$", norm(label)):
        out["embedded_provision_candidate"] = m.group(1)
        out["flags"].append("TRAILING_NUMBER_IN_SUBJECT_LABEL")
    return out


def _date(d, m, y) -> str | None:
    try:
        mm = int(m) if str(m).isdigit() else MONTHS.get(str(m).casefold()) or MON3.get(str(m).casefold()[:3])
        if not mm:
            return None
        return f"{int(y):04d}-{mm:02d}-{int(d):02d}"
    except (TypeError, ValueError):
        return None


def parties_of(name: str) -> dict | None:
    s = re.sub(r"_+", " ", name).strip(" ,.-")
    bits = PARTY_SPLIT.split(f" {s} ".replace("_vs_", " vs ").replace("_v_", " v "), maxsplit=1)
    if len(bits) == 2 and bits[0].strip() and bits[1].strip():
        return {"petitioner": bits[0].strip(" ,.-"), "respondent": bits[1].strip(" ,.-")}
    return None


def citations_in(text: str) -> list[dict]:
    out, t = [], text.replace("_", " ")
    for kind, rx in CITES:
        for m in rx.finditer(t):
            g = m.groupdict()
            out.append({"kind": kind, "raw": m.group(0).strip(), "year": g.get("y"), "volume": g.get("v"),
                        "page": g.get("p"), "court_code": g.get("c") or CITE_COURT.get(kind)})
    return out


def parse_filename(filename: str) -> dict:
    stem = re.sub(r"\.(pdf|docx?|txt|rtf)$", "", filename, flags=re.I)
    out = {"original_filename": filename, "stem": stem, "pattern": None, "copy_marker": None, "provisions": [],
           "ranges": [], "instrument": None, "instrument_basis": None, "case_name": None, "parties": None,
           "judgment_date": None, "year_only": None, "court": None, "citations": [], "case_numbers": [],
           "curator_note": None, "flags": [], "contains_personal_identifier": False, "lexicon": lexicon_hits(stem)}
    m = COPY.search(stem)
    if m:
        out["copy_marker"] = m.group(0).strip()
        stem = stem[:m.start()].rstrip()
    if TRUNCATED.search(stem):
        out.update(pattern="TRUNCATED_8_3_NAME", flags=["TRUNCATED_SHORT_NAME_UNRESOLVABLE"])
        return out
    m = TP_SCC.match(stem)
    if m:
        out.update(pattern="SCC_DOWNLOAD_TP", contains_personal_identifier=bool(re.search(r"(?i)(gmail|yahoo|com_)", m["rest"])),
                   citations=[{"kind": "SCC", "raw": f"({m['y']}) {m['v']} SCC {m['p']}", "year": m["y"], "volume": m["v"],
                               "page": m["p"], "court_code": "SC"}],
                   court={"code": "SC", "name": COURTS["SC"], "basis": "CITATION_REPORTER"})
        out["stem"] = f"TP_{m['y']}_{m['v']}_scc_{m['p']}_<redacted>"
        return out
    m = SCI_ORDER.match(stem)
    if m:
        out.update(pattern="SCI_JUDGMENT_DOWNLOAD" if m["kind"] == "Judgement" else "SCI_ORDER_DOWNLOAD",
                   judgment_date=_date(m["d"], m["m"], m["y"]),
                   case_numbers=[{"kind": "DIARY_CANDIDATE", "raw": f"{m['diary']}/{m['dy']}"}],
                   court={"code": "SC", "name": COURTS["SC"], "basis": "DOWNLOAD_NAME_PATTERN_CANDIDATE"})
        return out
    m = CASE_NO_DATE.match(stem)
    if m and not (m["tail"] or "").strip():
        out.update(pattern="CASE_NUMBER_DATE", case_numbers=[{"kind": m["kind"].upper(), "raw": f"{m['kind'].upper()} {m['no']}/{m['yr']}"}],
                   judgment_date=_date(m["d"], m["m"], m["y"]) if m["d"] else None)
        return out
    rest = re.sub(r"^((?i:AA|AR|AFA|NA))\s*-\s*(?=\d)", r"\1 ", stem)
    m = FILE_PREFIX.match(rest)
    if m and not re.match(r"(?i)^AFT\b", stem):
        nums, ranges, flags = split_provisions(m["list"])
        out.update(pattern="PROVISION_PREFIX", provisions=nums, ranges=ranges, flags=flags,
                   instrument=ABBR_PREFIX[m["abbr"].upper()], instrument_basis="EXPLICIT_ABBREVIATION")
        rest = (m["rest"] or "").strip(" -–—")
    elif re.match(r"(?i)^AFT\s+\d", stem):
        out["flags"].append("BARE_AFT_IS_FORUM_NOT_ACT")
    mk = KANOON.match(rest) or KANOON_SPACED.match(rest)
    mm = MANU.match(rest)
    if mk:
        if mk.groupdict().get("site"):
            out["curator_note"] = f"source site label: {mk['site'].strip()}"
        out["pattern"] = out["pattern"] or "KANOON_STYLE"
        out["case_name"] = re.sub(r"_+", " ", mk["name"]).strip()
        out["judgment_date"] = _date(mk["d"], mk["m"], mk["y"])
        tail = mk["tail"]
    elif mm:
        out["pattern"] = out["pattern"] or "REPORTER_DATE_COURT"
        out["case_name"] = mm["name"].strip()
        out["judgment_date"] = _date(mm["d"], mm["m"], mm["y"])
        code = re.sub(r"\s+", " ", mm["court"].strip().upper())
        out["court"] = {"code": code, "name": COURTS.get(code), "basis": "FILENAME_COURT_CODE"}
        if code not in COURTS:
            out["flags"].append("UNKNOWN_COURT_CODE")
        tail = mm["tail"]
    else:
        tail = ""
        name = rest
        if "_ " in name and PARTY_SPLIT.search(name.split("_ ", 1)[0] + " "):
            name, note = name.split("_ ", 1)
            out["curator_note"] = re.sub(r"[_\s]+", " ", note).strip() or None
        cy = CASE_YEAR_NOTE.match(name.replace("_", " "))
        if cy and PARTY_SPLIT.search(f" {cy['name']} ") and not citations_in(name):
            name = cy["name"]
            out["year_only"] = cy["y"]
            out["curator_note"] = cy["note"].strip() or out["curator_note"]
        cites = citations_in(name)
        for c in cites:
            name = name.replace(c["raw"], " ").replace(c["raw"].replace(" ", "_"), " ")
        name = re.sub(r"[_\s]+", " ", name).strip(" ,_-")
        if "," in name and PARTY_SPLIT.search(name):
            segs = [x.strip() for x in name.split(",") if x.strip()]
            case = next((x for x in segs if PARTY_SPLIT.search(f" {x} ")), None)
            note = ", ".join(x for x in segs if x is not case)
            out["case_name"], out["curator_note"] = case, note or None
            out["pattern"] = out["pattern"] or "CURATOR_NOTE_WITH_CASE"
        elif PARTY_SPLIT.search(f" {name} "):
            out["case_name"] = name
            out["pattern"] = out["pattern"] or "CASE_NAME_ONLY"
        elif PERSON_NOTE.match(rest.replace("_", " ").strip()):
            pn = PERSON_NOTE.match(rest.replace("_", " ").strip())
            out["parties"] = {"petitioner": pn["person"].strip(), "respondent": None}
            out["curator_note"] = pn["note"].strip()
            out["pattern"] = out["pattern"] or "PERSON_WITH_CURATOR_NOTE"
            out["flags"].append("SINGLE_PARTY_ONLY")
        elif name:
            out["curator_note"] = name
            out["pattern"] = out["pattern"] or "DESCRIPTIVE_OR_NON_JUDGMENT"
        m2 = re.search(r"\b(?:AFT\s*PB|AFT)\b", name)
        if m2 and not out["court"]:
            code = "AFT PB" if "PB" in m2.group(0).upper() else "AFT"
            out["court"] = {"code": code, "name": COURTS[code], "basis": "FILENAME_FORUM_TOKEN"}
        if re.search(r"\bSC\b(?=\s*(?:$|CM\b|Aquittal|Acquittal))", name) and not out["court"]:
            out["court"] = {"code": "SC", "name": COURTS["SC"], "basis": "FILENAME_FORUM_TOKEN"}
        y = re.search(r"\(?\b((?:19|20)\d{2})\b\)?\s*$|\(((?:19|20)\d{2})\)", name)
        if y:
            out["year_only"] = y.group(1) or y.group(2)
    out["citations"] = out["citations"] or citations_in(stem)
    if not out["case_numbers"]:
        for cm in CASE_NUMBER_ANY.finditer(stem.replace("_", " ")):
            out["case_numbers"].append({"kind": re.sub(r"[\s.]", "", cm["kind"]).upper(), "raw": cm.group(0).strip()})
    if out["citations"] and not out["court"]:
        cc = out["citations"][0]["court_code"]
        cmap = {"SC": "SC", "AFT": "AFT", "del": "DELHC", "DEL": "DELHC"}
        if cc in cmap:
            out["court"] = {"code": cmap[cc], "name": COURTS[cmap[cc]], "basis": "CITATION_REPORTER"}
    if out["case_name"]:
        cn = out["case_name"]
        for c in citations_in(cn):
            cn = cn.replace(c["raw"], "")
        cn = re.sub(r"\s+", " ", cn.replace("_", " ")).strip(" ,_-")
        if re.search(r"(?i)\b(?:scc|air|ilr)\s*$", cn):
            out["flags"].append("INCOMPLETE_CITATION_TEXT")
            cn = re.sub(r"(?i)\s*(?:(?:19|20)\d{2}\s*)?(?:scc|air|ilr)\s*$", "", cn)
        ty = re.search(r"\s\(?((?:19|20)\d{2})\)?$", cn)
        if ty:
            out["year_only"] = out["year_only"] or ty.group(1)
            cn = cn[:ty.start()]
        if out["citations"] and re.search(r"\s\d{1,4}$", cn):
            out["flags"].append("CITATION_PINPOINT_RESIDUE_REMOVED")
            cn = re.sub(r"\s\d{1,4}$", "", cn)
        out["case_name"] = cn.strip(" ,_-") or None
        out["parties"] = parties_of(out["case_name"]) if out["case_name"] else None
    # embedded statutory references in free text ('(2000) sec 494 ipc', 'Sec 498A')
    if not out["provisions"]:
        for em in EMBEDDED_SEC.finditer(stem.replace("_", " ")):
            inst = None
            if em["inst"]:
                inst = next((code for rx, code in EXPLICIT_TOKENS if rx.search(em["inst"])), None)
            out.setdefault("embedded_provisions", []).append({"number": re.sub(r"\s", "", em["n"]).upper() + re.sub(r"\s", "", em["sub"] or ""),
                                                              "unit": em["unit"].casefold().rstrip("tion").replace("sec", "section"),
                                                              "instrument": inst, "raw_instrument_label": em["inst"],
                                                              "instrument_basis": "EXPLICIT_LABEL" if inst else
                                                              ("UNKNOWN_INSTRUMENT_LABEL" if em["inst"] else None)})
    if tail.strip():
        out["flags"].append("UNPARSED_TRAILING_TEXT")
    return out


def file_status(f: dict) -> str:
    has_identity = bool(f["parties"] or f["citations"] or f["case_numbers"])
    elements = has_identity or f["provisions"] or f.get("embedded_provisions") or f["judgment_date"]
    bad = {"TRUNCATED_SHORT_NAME_UNRESOLVABLE", "UNPARSED_PROVISION_TOKEN", "UNKNOWN_COURT_CODE", "UNPARSED_TRAILING_TEXT"}
    if not elements:
        return "UNRESOLVED"
    if bad & set(f["flags"]) or not has_identity:
        return "PARTIAL"
    return "FULL"
