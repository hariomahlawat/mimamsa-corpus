"""V3A-11: work-identity CANDIDATE matcher (review leads, never identity decisions).

Links an item to at most one corpus record when recorded metadata or the item's own text carries the same work
identifiers, and refuses when the evidence is ambiguous. It replaces the type/number/date/party tests of
validate_against_generation.py, whose blind spots are reproduced in test_work_identity.py:
  * case types: printed abbreviations and spelled-out forms map to one canonical code ('O.A.' = 'Original
    Application' = OA; 'W.P.(C)' = 'Writ Petition (Civil)' = WPC); 'No.'/'Nos.' are not part of a type; an unknown
    type is compared by letters, never discarded in favour of a looser match;
  * numbers and dates: any Unicode decimal digit (Devanagari and other scripts) reads as its value; leading zeros,
    '/', '-', ' of ' separators; dates in ISO, D.M.Y, D/M/Y, D-M-Y (Indian order) and '5th February 2025' forms;
  * parties: Unicode letters folded (accents removed, so an accented initial is not a token boundary), any script,
    two-letter tokens kept, either party order;
  * ambiguity: more than one record on the strongest basis, a case-number match whose recorded date conflicts with
    the item's date, or two bases pointing at different records are REFUSED with a reason, not resolved.
Evidence basis is enforced: only fields whose provenance is recorded metadata (rule, crawler, human) or the item's
own text are used. Filename-derived or LLM-derived fields are refused (FIELD_BASIS_NOT_ALLOWED): the matcher never
infers identity from a file name. A link is CANDIDATE_FOR_REVIEW only; nothing is applied to a record.
"""
from __future__ import annotations

import collections
import re
import unicodedata
from dataclasses import dataclass, field

ALLOWED_BASIS = {"rule", "crawler", "human", "recorded", "own_text"}
REFUSED_BASIS = {"filename", "llm", "path"}

# canonical code -> normalised (letters only, upper case) spellings
CASE_TYPES = {
    "WPC": ["WPC", "WRITPETITIONCIVIL", "WRITPETITIONC", "WPCIVIL", "CWPC"],
    "WPCRL": ["WPCRL", "WPCRIMINAL", "WRITPETITIONCRIMINAL", "WRITPETITIONCRL"],
    "CWP": ["CWP", "CIVILWRITPETITION"],
    "CRWP": ["CRWP", "CRIMINALWRITPETITION"],
    "SWP": ["SWP", "SERVICEWRITPETITION"],
    "WRIA": ["WRIA", "WRITA", "WRITAPETITION"],
    "WRIC": ["WRIC", "WRITC"],
    "OA": ["OA", "ORIGINALAPPLICATION"],
    "MA": ["MA", "MISCAPPLICATION", "MISCELLANEOUSAPPLICATION"],
    "TA": ["TA", "TRANSFERREDAPPLICATION", "TRANSFERAPPLICATION"],
    "RA": ["RA", "REVIEWAPPLICATION"],
    "CA": ["CA", "CIVILAPPEAL"],
    "CRLA": ["CRLA", "CRLAPPEAL", "CRIMINALAPPEAL"],
    "SLPC": ["SLPC", "SLPCIVIL", "SPECIALLEAVEPETITIONCIVIL", "SPECIALLEAVEPETITIONC"],
    "SLPCRL": ["SLPCRL", "SLPCRIMINAL", "SPECIALLEAVEPETITIONCRIMINAL", "SPECIALLEAVEPETITIONCRL"],
    "LPA": ["LPA", "LETTERSPATENTAPPEAL"],
    "RSA": ["RSA", "REGULARSECONDAPPEAL"],
    "CONTCASC": ["CONTCASC", "CONTEMPTCASECIVIL", "CONTCASCIVIL"],
}
TYPE_OF = {v: k for k, vs in CASE_TYPES.items() for v in vs}
LONG_FORM = {"WPC": "Writ Petition (Civil)", "WPCRL": "Writ Petition (Criminal)", "CWP": "Civil Writ Petition",
             "CRWP": "Criminal Writ Petition", "SWP": "Service Writ Petition", "WRIA": "WRIT - A", "WRIC": "WRIT - C",
             "OA": "Original Application", "MA": "Miscellaneous Application", "TA": "Transferred Application",
             "RA": "Review Application", "CA": "Civil Appeal", "CRLA": "Criminal Appeal",
             "SLPC": "Special Leave Petition (Civil)", "SLPCRL": "Special Leave Petition (Criminal)",
             "LPA": "Letters Patent Appeal", "RSA": "Regular Second Appeal", "CONTCASC": "Contempt Case (Civil)"}
COURTS = {
    "SC": "SC", "SUPREMECOURTOFINDIA": "SC", "SUPREMECOURT": "SC",
    "AFT": "AFT", "AFTPB": "AFT", "ARMEDFORCESTRIBUNAL": "AFT",
    "DELHC": "DELHC", "HIGHCOURTOFDELHI": "DELHC", "DELHIHIGHCOURT": "DELHC",
    "PHHC": "PHHC", "HIGHCOURTOFPUNJABANDHARYANA": "PHHC", "PUNJABANDHARYANAHIGHCOURT": "PHHC",
    "ALLHC": "ALLHC", "ALLAHABADHIGHCOURT": "ALLHC", "HIGHCOURTOFJUDICATUREATALLAHABAD": "ALLHC",
    "JKHC": "JKHC", "HIGHCOURTOFJAMMUANDKASHMIR": "JKHC", "HIGHCOURTOFJAMMUANDKASHMIRANDLADAKH": "JKHC",
}
STOP = {"union", "india", "uoi", "others", "ors", "anr", "another", "state", "versus", "vs", "through", "secretary",
        "ministry", "defence", "chief", "army", "staff", "officer", "commanding", "commandant", "general",
        "lieutenant", "colonel", "major", "captain", "naik", "havildar", "sepoy", "lance", "subedar", "signalman",
        "gunner", "sowar", "rifleman", "craftsman", "nursing", "flight", "wing", "commander", "squadron", "leader",
        "group", "petitioner", "respondent", "appellant", "applicant", "petitioners", "respondents", "appellants",
        "applicants", "shri", "smt", "late", "retd", "retired", "force", "navy", "court", "martial", "other", "with",
        "and", "the", "of", "ex", "no", "lt", "col", "maj", "capt", "hav", "sep", "nk", "sub", "cdr", "sqn", "ldr",
        "wg", "gp", "air", "mr", "mrs", "ms", "dr", "sh", "km", "kumari", "lnk", "hony", "anr", "etc", "ltd", "co"}
MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                      "september", "october", "november", "december"], 1)}
MONTHS.update({k[:3]: v for k, v in list(MONTHS.items())})
MONTHS["sept"] = 9


def ascii_digits(s: str) -> str:
    """Every Unicode decimal digit (Nd) as its ASCII value; other characters unchanged."""
    return "".join(str(unicodedata.decimal(c)) if unicodedata.category(c) == "Nd" else c for c in s)


def fold(s: str) -> str:
    """NFKD, combining marks removed, case-folded; letters of any script are kept."""
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c)).casefold()


def letters_upper(s: str) -> str:
    return re.sub(r"[^A-Z]", "", fold(s).upper())


def canon_type(raw: str | None) -> tuple[str | None, bool]:
    """(code, known). Strips a trailing No./Nos.; tries the longest known suffix of the word sequence."""
    if not raw:
        return None, False
    words = [w for w in re.split(r"[\s/\-]+", raw.strip()) if letters_upper(w)]
    while words and letters_upper(words[-1]) in ("NO", "NOS", "NUMBER"):
        words.pop()
    if not words:
        return None, False
    for k in range(len(words)):
        cand = letters_upper("".join(words[k:]))
        if cand in TYPE_OF:
            return TYPE_OF[cand], True
    joined = letters_upper("".join(words[-3:]))
    return (joined or None), False


def types_compatible(a: tuple, b: tuple) -> bool:
    (ta, ka), (tb, kb) = a, b
    if ta is None or tb is None:
        return True
    if ka and kb:
        return ta == tb
    if ta == tb:
        return True
    # an unknown type is compared by its letters: equal, or one a >=3-letter suffix of the other ('COMM'/'OMPCOMM')
    short, long_ = sorted((ta, tb), key=len)
    return not (ka and kb) and len(short) >= 3 and long_.endswith(short)


CASE_RE = re.compile(r"(?P<type>(?:[(\[]?[^\W\d_][^\s\d]*[\s/.\-]*){0,6}?)(?:\bnos?\b\.?\s*)?(?P<num>\d{1,7})"
                     r"(?:\s*\([A-Za-z]\))?\s*(?:/|-|\bof\b)\s*(?P<year>(?:19|20)\d\d)(?!\d)", re.I)


def case_keys(raw: str) -> set[tuple]:
    """{(type, known, number, year)} from one printed case-number string."""
    out = set()
    s = ascii_digits(raw or "")
    for m in CASE_RE.finditer(s):
        t, known = canon_type(m.group("type"))
        out.add((t, known, int(m.group("num")), int(m.group("year"))))
    return out


DATE_PATTERNS = [
    (re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})$"), ("y", "m", "d")),
    (re.compile(r"^(\d{1,2})[./\-](\d{1,2})[./\-](\d{4})$"), ("d", "m", "y")),
]


def norm_date(raw: str | None) -> str | None:
    if not raw:
        return None
    s = ascii_digits(raw).strip()
    for rx, order in DATE_PATTERNS:
        m = rx.match(s)
        if m:
            v = dict(zip(order, map(int, m.groups())))
            break
    else:
        m = re.match(r"^(\d{1,2})(?:st|nd|rd|th)?\s+(?:day\s+of\s+)?([A-Za-z]+),?\s+(\d{4})$", s, re.I) or None
        if m:
            v = {"d": int(m.group(1)), "m": MONTHS.get(m.group(2).lower()), "y": int(m.group(3))}
        else:
            m = re.match(r"^([A-Za-z]+)\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})$", s, re.I)
            if not m:
                return None
            v = {"d": int(m.group(2)), "m": MONTHS.get(m.group(1).lower()), "y": int(m.group(3))}
    if not v.get("m") or not (1 <= v["m"] <= 12 and 1 <= v["d"] <= 31):
        return None
    return f"{v['y']:04d}-{v['m']:02d}-{v['d']:02d}"


def court_code(raw: str | None) -> str | None:
    if not raw:
        return None
    k = letters_upper(raw)
    return COURTS.get(k, k)


def party_tokens(x) -> set[str]:
    if x is None:
        return set()
    if isinstance(x, dict):
        return set().union(*(party_tokens(v) for v in x.values())) if x else set()
    if isinstance(x, (list, tuple)):
        return set().union(*(party_tokens(v) for v in x)) if x else set()
    return {w for w in re.findall(r"[^\W\d_]+", fold(str(x))) if len(w) >= 2 and w not in STOP}


def distinctive(ts: set[str]) -> bool:
    return bool(ts) and any(len(t) >= 3 for t in ts) and sum(map(len, ts)) >= 5


class BasisRefused(ValueError):
    pass


@dataclass
class Item:
    """One side of a comparison. `provenance` maps field -> basis (rule, crawler, human, own_text, filename, llm)."""
    item_id: str
    court: str | None = None
    case_numbers: list = field(default_factory=list)
    dates: list = field(default_factory=list)
    petitioner: object = None
    respondent: object = None
    provenance: dict = field(default_factory=dict)

    def checked(self, name: str):
        basis = (self.provenance.get(name) or "").lower()
        value = getattr(self, name)
        if not value:
            return value
        if basis in REFUSED_BASIS or any(b in basis for b in REFUSED_BASIS):
            raise BasisRefused(f"FIELD_BASIS_NOT_ALLOWED {name}={basis}")
        if basis not in ALLOWED_BASIS:
            raise BasisRefused(f"FIELD_BASIS_UNKNOWN {name}={basis or 'none'}")
        return value


@dataclass
class Prepared:
    item_id: str
    court: str | None
    keys: set
    dates: set
    pet: set
    res: set


def prepare(it: Item) -> Prepared:
    keys = set().union(*(case_keys(c) for c in it.checked("case_numbers") or [])) if it.case_numbers else set()
    dates = {d for d in (norm_date(x) for x in (it.checked("dates") or [])) if d}
    pet = party_tokens(it.checked("petitioner")) if it.petitioner else set()
    res = party_tokens(it.checked("respondent")) if it.respondent else set()
    return Prepared(it.item_id, court_code(it.checked("court")) if it.court else None, keys, dates, pet, res)


class Index:
    def __init__(self, records: list[Item]):
        self.recs = {}
        self.by_num = collections.defaultdict(list)
        self.by_date = collections.defaultdict(list)
        for r in records:
            if r.item_id in self.recs:
                raise ValueError(f"DUPLICATE_RECORD_ID {r.item_id}")
            p = prepare(r)
            self.recs[r.item_id] = p
            for t, k, n, y in p.keys:
                self.by_num[(n, y)].append((t, k, p))
            for d in p.dates:
                self.by_date[d].append(p)


def courts_ok(a: str | None, b: str | None) -> bool:
    return a is None or b is None or a == b


def parties_ok(q: Prepared, r: Prepared) -> bool:
    """Every query side with distinctive tokens is contained in one record side, the two sides consistently
    (straight or swapped); at least one query side must be distinctive."""
    sides = [s for s in (q.pet, q.res) if s]
    if not sides or not any(distinctive(s) for s in sides):
        return False
    straight = (not q.pet or q.pet <= r.pet) and (not q.res or q.res <= r.res)
    swapped = (not q.pet or q.pet <= r.res) and (not q.res or q.res <= r.pet)
    return straight or swapped


def match(query: Item, idx: Index, exclude_self: bool = False) -> dict:
    """{'decision': LINK|NO_LINK|AMBIGUOUS_REFUSED|DATE_CONFLICT_REFUSED, 'target', 'basis', 'reason', 'targets'}"""
    q = prepare(query)
    skip = {q.item_id} if exclude_self else set()
    case_hits = {}
    for t, k, n, y in q.keys:
        for t2, k2, r in idx.by_num.get((n, y), []):
            if r.item_id in skip or not courts_ok(q.court, r.court) or not types_compatible((t, k), (t2, k2)):
                continue
            case_hits[r.item_id] = r
    case_link = None
    if case_hits:
        if q.dates:
            same = [r for r in case_hits.values() if r.dates & q.dates]
            undated = [r for r in case_hits.values() if not r.dates]
            if len(same) == 1:
                case_link = ("CASE_NUMBER_DATE", same[0].item_id)
            elif len(same) > 1:
                return {"decision": "AMBIGUOUS_REFUSED", "basis": "CASE_NUMBER_DATE", "reason": "MULTIPLE_RECORDS",
                        "targets": sorted(r.item_id for r in same)}
            elif len(undated) == 1 and len(case_hits) == 1:
                case_link = ("CASE_NUMBER_RECORD_UNDATED", undated[0].item_id)
            else:
                return {"decision": "DATE_CONFLICT_REFUSED", "basis": "CASE_NUMBER", "reason":
                        "SAME_CASE_NUMBER_DIFFERENT_DATE (a different order or judgment in the same case)",
                        "targets": sorted(case_hits)}
        elif len(case_hits) == 1:
            case_link = ("CASE_NUMBER", next(iter(case_hits)))
        else:
            return {"decision": "AMBIGUOUS_REFUSED", "basis": "CASE_NUMBER", "reason": "MULTIPLE_RECORDS_NO_DATE",
                    "targets": sorted(case_hits)}
    party_hits, number_conflicts = [], 0
    if q.dates and (q.pet or q.res):
        seen = set()
        for d in q.dates:
            for r in idx.by_date.get(d, []):
                if r.item_id in skip or r.item_id in seen or not courts_ok(q.court, r.court):
                    continue
                seen.add(r.item_id)
                if parties_ok(q, r):
                    if q.keys and r.keys and r.item_id not in case_hits:
                        number_conflicts += 1     # same parties and date, different printed case numbers:
                        continue                  # connected or batch matters, not evidence of one work
                    party_hits.append(r.item_id)
    if case_link:
        if party_hits and case_link[1] not in party_hits:
            return {"decision": "AMBIGUOUS_REFUSED", "basis": case_link[0] + "+PARTIES_DATE",
                    "reason": "BASES_POINT_TO_DIFFERENT_RECORDS", "targets": sorted({case_link[1], *party_hits})}
        return {"decision": "LINK", "basis": case_link[0] + ("+PARTIES" if case_link[1] in party_hits else ""),
                "target": case_link[1], "state": "CANDIDATE_FOR_REVIEW",
                "siblings_same_parties_date_other_case_number": number_conflicts}
    if len(party_hits) == 1:
        return {"decision": "LINK", "basis": "PARTIES_DATE", "target": party_hits[0], "state": "CANDIDATE_FOR_REVIEW"}
    if len(party_hits) > 1:
        return {"decision": "AMBIGUOUS_REFUSED", "basis": "PARTIES_DATE", "reason": "MULTIPLE_RECORDS",
                "targets": sorted(party_hits)}
    if number_conflicts:
        return {"decision": "NO_LINK", "reason": "PARTIES_DATE_AGREE_BUT_CASE_NUMBERS_DIFFER"}
    return {"decision": "NO_LINK"}
