"""PRIVATE helper: identify the instrument behind each R4 (statutory-location, unverified) run. Emits identifiers only:
appendix/form numbers, provision numbers, amending-instrument citations and instrument titles (all-caps headings that name an
Act/Rules/Regulations/Order/Notification). Never emits running text."""
import collections, json, os, re, sys
from pathlib import Path

TOOLS, OUT = Path(sys.argv[1]), Path(sys.argv[2])
RUNFILES = sys.argv[3:]
sys.path.insert(0, str(TOOLS))
import miml_store as S
store = S.PrivateTextStore(os.environ["MIMAMSA_MIML_STORE"])
names = {e["rendition_id"]: e["filename"] for e in store.events() if e.get("kind") == "ADMIT_ORIGINAL"}
ml = {}
for rid in store.renditions():
    ml[names[rid]] = [l.replace("\f", "") for l in store.read_text(rid, role="ADMIN", purpose="LOCAL_BUILD").split("\n")]

FORMHEAD = re.compile(r"^\s*(APPENDIX|FORM|SCHEDULE|PART)\s+([IVXLC]+|\d+[A-Z]?)\b\.?\s*$|^\s*(APPENDIX|SCHEDULE)\s+([IVXLC]+|\d+[A-Z]?)\b")
FORMNO = re.compile(r"^\s*(?:Form|FORM)\s+(?:No\.?\s*)?([IVXLC]+|\d+[A-Z]?)\b|^\s*\(?([A-Z]{1,3}[-\s]?\d{1,3})\)?\s*$")
TITLE = re.compile(r"^\s*(THE\s+)?[A-Z][A-Z0-9 ,.()'&\-]{6,120}\b(ACT|RULES|REGULATIONS|ORDER|ORDERS|NOTIFICATION|INSTRUCTIONS|CODE|SCHEDULE)\b[A-Z0-9 ,.()'&\-]{0,40}$")
YEAR = re.compile(r"\b(18|19|20)\d{2}\b")
PROV = re.compile(r"^\s{0,60}(?:\d{0,2}\s?\[)?\s?(\d{1,3}[A-Z]{0,2})\s?\.\s{0,3}[A-Z\[]")
AMEND = re.compile(r"(Act\s+(?:No\.\s*)?\d{1,3}\s+of\s+\d{4}|S\.\s?R\.\s?O\.\s?\d{1,4}(?:\s?\(E\))?|G\.\s?S\.\s?R\.\s?\d{1,4}(?:\s?\(E\))?)", re.I)


def back(rend, line, rx, limit):
    ls = ml[rend]
    for j in range(min(line, len(ls)) - 1, max(-1, line - limit), -1):
        m = rx.match(ls[j])
        if m:
            return re.sub(r"\s+", " ", m.group(0).strip()), j
    return None, None


rows = []
for rf in RUNFILES:
    for r in json.load(open(rf, encoding="utf-8")):
        cov, k = r["fuzzy_token_coverage"], r["manual_kind"]
        if cov >= 0.90 or k in ("NOTES_COMMENTARY", "PART_I_COMMENTARY"):
            continue
        rend, line = r["rendition"], r["manual_line"]
        ident = {"kind": k, "rendition": rend, "page": r["manual_page"]}
        if k == "APPENDIX_FORMS":
            ident["appendix"] = back(rend, line, FORMHEAD, 6000)[0]
            ident["form"] = back(rend, line, FORMNO, 300)[0]
        elif k in ("VOL3_REPRODUCED_OTHER_INSTRUMENT", "UNPLACED"):
            t, _ = back(rend, line, TITLE, 20000)
            ident["title"] = t
        elif k == "REPRODUCED_LEGAL_TEXT":
            m, _ = back(rend, line, PROV, 1500)
            ident["provision"] = PROV.match(m).group(1) if m else None
        elif k == "AMENDMENT_FOOTNOTE":
            ls = ml[rend]
            ident["amending"] = sorted({re.sub(r"\s+", " ", x) for x in AMEND.findall(" ".join(ls[max(0, line - 2):line + 1]))})
        ident["undoc_c5_overlap"] = bool(r.get("exact_12_in_undocumented_c5") or r.get("near_undocumented_c5_6gram_frac", 0) >= 0.8)
        ident["path"] = r["path"]
        rows.append(ident)
json.dump(rows, open(OUT, "w", encoding="utf-8"), indent=1)
print(len(rows))
