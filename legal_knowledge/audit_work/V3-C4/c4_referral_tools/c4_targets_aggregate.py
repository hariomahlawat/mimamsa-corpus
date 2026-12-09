"""Aggregate the per-run instrument identities (c4_targets.py output, private) into the acquisition target list
(owner decision 3, 2026-12-09). Output: titles, years, probable sources, run counts and Manual locators only.
usage: MIMAMSA_MIML_STORE=<store> python -I c4_targets_aggregate.py <tools> <out.csv> <store>/c4review"""
import collections, csv, json, os, re, sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
import miml_store as S
store = S.PrivateTextStore(os.environ["MIMAMSA_MIML_STORE"])
PRIV = Path(sys.argv[3])
names = {e["rendition_id"]: e["filename"] for e in store.events() if e.get("kind") == "ADMIT_ORIGINAL"}
ml = {names[r]: [l.replace("\f", "") for l in store.read_text(r, role="ADMIN", purpose="LOCAL_BUILD").split("\n")] for r in store.renditions()}
AP = re.compile(r"^\s*APPENDIX\s+([IVXLC]+)\b")
T = json.load(open(PRIV / "targets.json", encoding="utf-8"))
R = [r for f in (PRIV / "runs2.json", PRIV.parent / (PRIV.name + "_short") / "runs2.json") for r in json.load(open(f, encoding="utf-8"))
     if r["fuzzy_token_coverage"] < 0.9 and r["manual_kind"] not in ("NOTES_COMMENTARY", "PART_I_COMMENTARY")]
assert len(R) == len(T)
EG = "egazette.gov.in (Gazette of India, S.R.O./G.S.R. notifications)"
IC = "indiacode.nic.in (Act text and subordinate legislation PDFs)"
MOD = "mod.gov.in (if published)"
TITLES = {  # keyword patterns over the machine-captured heading (identifiers only)
    r"DISPOSAL OF PRIVATE PROPERTY.*1953": ("Army and Air Force (Disposal of Private Property) Rules", "1953", IC + "; " + EG),
    r"INDIAN TOLLS.*1901": ("Indian Tolls (Army and Air Force) Act", "1901", IC),
    r"SOLDIERS .LITIGATION. ACT.*1925": ("Indian Soldiers (Litigation) Act", "1925", IC),
    r"^MODIFICATION OF ARMY": ("Notification(s) modifying the Army Rules (heading as reproduced; instrument number to confirm)", "to confirm", EG),
    r"SOLDIERS .LITIGATION. RULES.*1938": ("Indian Soldiers (Litigation) Rules", "1938", EG + "; " + IC),
    r"TERRITORIAL ARMY.*1948": ("Territorial Army Rules (under the Territorial Army Act 1948)", "1948", IC + "; " + EG + "; " + MOD),
    r"^RIFLES ACT, 1941": ('"... Rifles Act, 1941" (title partly captured; full title to confirm)', "1941", IC),
    r"^NO. IV. OFFICERS PRESCRIBED": ("Notification prescribing officers under s.8 of a reproduced Act (Vol 3 item No. IV; Act to confirm)", "to confirm", EG),
    r"DECLARATION FOR SUSPENSION": ("Army Rules 1954 - form of declaration for suspension of rules (appendix form)", "1954 + amendments", EG + "; " + IC),
    r"^APPENDICES TO": ("Army Rules 1954 appendices (as amended)", "1954 + amendments", EG + "; " + IC),
    r"EVIDENCE ACT, 1872": ("Indian Evidence Act 1872 - historical (pre-2024 / as-amended) text of the reproduced section", "1872", IC),
    r"CRIMINAL PROCEDURE .ACT II OF 1974": ("Code of Criminal Procedure 1973 (Act 2 of 1974) - historical text of the reproduced section", "1973", IC)}
G = collections.defaultdict(lambda: {"runs": 0, "undoc": 0, "files": set(), "loc": collections.Counter(), "kinds": collections.Counter()})
for r, t in zip(R, T):
    k, rend, pg = t["kind"], t["rendition"], t["page"]
    if k == "APPENDIX_FORMS":
        ls = ml[rend]
        a = next((m.group(1) for j in range(r["manual_line"] - 1, -1, -1) if (m := AP.match(ls[j]))), None)
        key = (f"Army Rules 1954 - Appendix {a} forms as amended after 1954 (substituted/amended forms; the 1954 facsimile is already held)",
               "1954 + amendment years to establish", EG + "; " + IC, "ACQUIRABLE")
    elif k in ("VOL3_REPRODUCED_OTHER_INSTRUMENT", "UNPLACED"):
        ti = t.get("title")
        hit = next((v for k_, v in TITLES.items() if ti and re.search(k_, ti)), None) if ti else None
        key = (*hit, "ACQUIRABLE") if hit else (
            "UNIDENTIFIED Vol 3 instrument (heading not machine-identified; reviewer lookup by locator)", "unknown", "unknown", "IDENTIFY_FIRST")
    elif k == "REPRODUCED_LEGAL_TEXT":
        p = t.get("provision")
        if rend.startswith("MML vol 2(AR)"):
            key = ("Army Rules 1954 - historical/as-amended rule text (provision attribution in the unpaginated .doc rendition unclear)",
                   "1954 + amendments", EG + "; " + IC, "IDENTIFY_FIRST")
        elif rend == "MML 2.pdf" and pg is not None and pg < 124:
            key = (f"Army Act 1950 s.{p} - historical (as-enacted or pre-amendment) text and its amending Acts", "1950 + amending Acts", IC + " (amending Acts)", "ACQUIRABLE")
        else:
            key = (f"Army Rules 1954 r.{p} - historical/as-amended text and the amendment notification(s)", "1954 + amendments", EG + "; " + IC, "ACQUIRABLE")
    else:  # AMENDMENT_FOOTNOTE
        if t.get("amending"):
            key = ("Army (Amendment) Act 37 of 1992 (already held as C5 DOCUMENTED_PRIMARY; footnote wording itself is Manual editorial)", "1992", "already held", "HELD_FOOTNOTE_IS_EDITORIAL")
        elif rend.startswith("MML vol 2(AA)"):
            key = ("Army Act 1950 amending instruments cited in footnotes (instrument not machine-identified)", "to confirm", IC, "IDENTIFY_FIRST")
        else:
            key = ("Army Rules 1954 amendment notifications cited in footnotes (instrument not machine-identified)", "to confirm", EG, "IDENTIFY_FIRST")
    g = G[key]
    g["runs"] += 1; g["undoc"] += t["undoc_c5_overlap"]; g["files"].add(t["path"]); g["kinds"][k] += 1
    g["loc"][f"{rend} (unpaginated)" if rend.endswith(".doc") else f"{rend} p.{pg}"] += 1
rows = []
for i, (key, g) in enumerate(sorted(G.items(), key=lambda x: -x[1]["runs"]), 1):
    pages = sorted(g["loc"])
    rows.append({"target_id": f"T{i:02d}", "instrument_or_form": key[0], "year": key[1], "probable_authoritative_source": key[2],
                 "acquirability": key[3], "runs_covered_of_401": g["runs"], "files_affected": len(g["files"]),
                 "runs_also_in_undocumented_C5_copies": g["undoc"], "manual_region": ";".join(f"{k} {v}" for k, v in g["kinds"].items()),
                 "manual_locators": " ".join(pages[:6]) + (f" ... ({len(pages)} locators)" if len(pages) > 6 else "")})
assert sum(r["runs_covered_of_401"] for r in rows) == len(R)
with open(sys.argv[2], "w", encoding="utf-8", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n"); w.writeheader(); w.writerows(rows)
print(len(rows), sum(r["runs_covered_of_401"] for r in rows))
