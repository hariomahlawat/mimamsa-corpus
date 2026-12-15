"""Build the sanitised R4 acquisition record from the run's provenance JSON + request log + the operator's identity
findings (IDENTITY below, written after reading each stored file with inspect_pdf.py).

    python -I build_record.py --root <DATA>/v3-fable/acquisition/miml-r4-2026-12-09 --targets ../../C4_ACQUISITION_TARGETS_R4_2026-12-09.csv --out ..
    python -I build_record.py ... --check      # re-hash every stored raw file and compare with FILES_R4.csv

Writes ACQUISITION_RECORD_R4.csv (one row per target), FILES_R4.csv (one row per stored document) and
REQUEST_LOG_R4.csv (the run's full request log; stored paths already use <DATA>). No document text is written.
"""
import argparse, csv, hashlib, json, pathlib, sys

# Held-copy sha256 values (from committed registers): C9 rawdata_statutory_holdings.csv, C10 primary_source_status_c10.csv,
# C13 ACQUISITION_MANIFEST_C13.csv.
HELD = {
    "48f52219121bf74d070bc832e4573f2f512b239e0a0441ba96b1daca2983a727": "held (C9 rawdata holdings: Army Rules,1954, India Code)",
    "d969593bbb689144e39a406cab3d6fa806216438871ddf6321ba084e24c9b203": "held (C9 rawdata holdings: DPP Rules 1953, India Code)",
    "b1deca270440059fe967c551c0d737e6fdef5434db69abb9bc10358759992ec0": "held (C10 ST-AA-ACT19-1955, C5 working store only; provenance undocumented until this run)",
    "06729a1f84e186ae953798766696a736c344dcbd94da2b0cc2a474e7859378ce": "held (C9 rawdata holdings: IEA 1872 repealed record)",
    "865cc3e1989536882c97d58cd16581e3409745ad53e6f359853bf7472709194b": "held (C9 rawdata holdings: CrPC 1973 repealed record)",
}

# sha256 -> (identity evidence from the document's own text, access-marking finding)
IDENTITY = {
    "48f52219121bf74d070bc832e4573f2f512b239e0a0441ba96b1daca2983a727": (
        "p.1: Ministry of Defence notification, New Delhi 27 Nov 1954, S.R.O. 484 under s.191 Army Act 1950 (Army Rules, 1954); 214 pp",
        "scan hits 'secret' p.127 = body text, not a marking"),
    "e0c8604b04d421b93b2f43d662a4c8dc0c5661e118b8ab7d3471578ca1336ae6": (
        "p.1 title 'THE INDIAN TOLLS (ARMY AND AIR FORCE) ACT, 1901'; p.2 'ACT NO. 2 OF 1901'; India Code consolidated English text (s.8 and Schedule shown repealed)",
        "none"),
    "735c285a28ec375e9ab5b04c60eae09688d9d1a57ba52fbd7582f43af2fba42a": (
        "p.1 Hindi title of the Indian Tolls (Army and Air Force) Act, 1901 ('1901 ka adhiniyam sankhyank 2', 22 Feb 1901); Hindi-language text",
        "none"),
    "255883477d7531d9e64c7813081d56e380a99b83c5eef30b0c8d2a2a05d4bb22": (
        "p.1 title 'THE INDIAN SOLDIERS (LITIGATION) ACT, 1925 (Modified as on 19th November, 2018)'; p.2 'ACT NO. 4 OF 1925'",
        "none"),
    "10a09d37f8fe9e8cf5994b5468d389fc205d65f2633edca3bc6fdd800359ff53": (
        "p.1 Hindi title of the Indian Soldiers (Litigation) Act, 1925 ('1925 ka adhiniyam sankhyank 4', 26 Feb 1925); Hindi-language text",
        "none"),
    "a45b0478b7e274ea5ed580e852693bfdaf318bfdc73b5c81fd4b4419cd7e2d7b": (
        "p.1 heading 'APPENDIX II THE TERRITORIAL ARMY ACT RULES 1948', made under s.14 TA Act 1948, but r.1 short title reads "
        "'Territorial Army (Amendment) Rules, 1964'; filed on India Code under the record 'Territorial Army (Amendment) Rules, 1964'; "
        "no notification number or date printed; Schedules II/II-A (pp.34-35) 'Modification of Army Rules' / 'Modification of the Army Act 1950'. "
        "A compilation whose instrument identity is internally inconsistent",
        "none"),
    "d969593bbb689144e39a406cab3d6fa806216438871ddf6321ba084e24c9b203": (
        "p.1 'THE ARMY AND AIR FORCE (DISPOSAL OF PRIVATE PROPERTY) RULES, 1953', MoD notification New Delhi 11 Jul 1953, S.R.O. 308 under s.16 of Act XL of 1950; "
        "bracketed amendment notes cite S.R.O. 350/1959, 18/1960, 110/1962, 133/1962, 271/1964, 94/1965",
        "none"),
    "b1deca270440059fe967c551c0d737e6fdef5434db69abb9bc10358759992ec0": (
        "p.1 'THE COMMANDERS-IN-CHIEF (CHANGE IN DESIGNATION) ACT, 1955, ACT NO. 19 OF 1955 [3rd May, 1955]'; s.2 (the amendments) shown "
        "'Rep. by the Repealing and Amending Act, 58 of 1960'; the Schedule of amendments is not reproduced (1 page)",
        "none"),
    "c2603ca0f7d4020acc8fd0ff036a56133646b7bab07cbb5b7d5189bbd7fb4009": (
        "p.1 'The Gazette of India EXTRAORDINARY PART II-Section 1 No. 16, New Delhi, Saturday, March 29, 1975'; 'THE AIR FORCE AND ARMY LAWS "
        "(AMENDMENT) ACT, 1975 No. 13 OF 1975'; p.2 s.3 amends Army Act 1950 s.3 cl.(viii) and (xxv); validation by reference to 25th day [Jan 1975]",
        "none"),
    "50a2e1d6227191a822e05dfb07aa1d3a5f8122c8e8609480c0e0ca4888f46979": (
        "p.1 'THE AIR FORCE AND ARMY LAWS (AMENDMENT) No. 13 OF 1975 [29th March, 1975]' (India Code repealed-record copy, OCR text)",
        "none"),
    "06729a1f84e186ae953798766696a736c344dcbd94da2b0cc2a474e7859378ce": (
        "p.1 'THE INDIAN EVIDENCE ACT, 1872 ARRANGEMENT OF SECTIONS' (India Code repealed record: consolidated text as before repeal by Act 47 of 2023)",
        "scan hits 'Confidential'/'secret' pp.6,53,59 = body text (e.g. confidential communications), not markings"),
    "865cc3e1989536882c97d58cd16581e3409745ad53e6f359853bf7472709194b": (
        "p.1 'THE CODE OF CRIMINAL PROCEDURE, 1973 ARRANGEMENT OF SECTIONS' (India Code repealed record 1974-2.pdf)",
        "scan hits 'secret'/'restricted' pp.126,163,212,214 = body text, not markings"),
}

T_FILES = {  # target -> stored sha256 values relevant to it
    "T05": ["d969593bbb689144e39a406cab3d6fa806216438871ddf6321ba084e24c9b203"],
    "T07": ["e0c8604b04d421b93b2f43d662a4c8dc0c5661e118b8ab7d3471578ca1336ae6", "735c285a28ec375e9ab5b04c60eae09688d9d1a57ba52fbd7582f43af2fba42a"],
    "T08": ["255883477d7531d9e64c7813081d56e380a99b83c5eef30b0c8d2a2a05d4bb22", "10a09d37f8fe9e8cf5994b5468d389fc205d65f2633edca3bc6fdd800359ff53"],
    "T10": ["a45b0478b7e274ea5ed580e852693bfdaf318bfdc73b5c81fd4b4419cd7e2d7b"],
    "T16": ["a45b0478b7e274ea5ed580e852693bfdaf318bfdc73b5c81fd4b4419cd7e2d7b"],
    "T24": ["c2603ca0f7d4020acc8fd0ff036a56133646b7bab07cbb5b7d5189bbd7fb4009", "50a2e1d6227191a822e05dfb07aa1d3a5f8122c8e8609480c0e0ca4888f46979",
            "b1deca270440059fe967c551c0d737e6fdef5434db69abb9bc10358759992ec0"],
    "T25": ["06729a1f84e186ae953798766696a736c344dcbd94da2b0cc2a474e7859378ce"],
    "T28": ["865cc3e1989536882c97d58cd16581e3409745ad53e6f359853bf7472709194b"],
}
AR_FORMS = "48f52219121bf74d070bc832e4573f2f512b239e0a0441ba96b1daca2983a727"

NO_GAZ = ("No official online copy found within the allow-list. India Code lists only 'Army Rules,1954' (and the Act's Schedule) for the Army Act "
          "(P03: 3 non-section records); its file was re-fetched (D01) and is byte-identical to the held copy 48f52219 (no as-amended forms). "
          "Earlier-identified amendment Gazettes of 1956-1974 answered HTTP 404 at egazette numeric URLs (C13 run 2026-11-25; not re-requested) and "
          "are otherwise only on archive.org storage nodes, which are not allow-listed (stop condition). egazette search (SearchMenu.aspx) needs an "
          "ASP.NET session/form post-back (GET redirects to error.aspx); no form was submitted")

OUTCOME = {
    "T01": ("NOT_OBTAINED", NO_GAZ + ". No amendment touching Appendix III is identified on any official listing"),
    "T02": ("NOT_OBTAINED", NO_GAZ + ". Candidates named in earlier work (not verified here): Army (First Amendment) Rules 1966 (weekly Gazette id 76274); S.R.O. 404 of 21-11-1960 (id 88383)"),
    "T03": ("NOT_OBTAINED", NO_GAZ + ". Candidate named in earlier work (not verified here): S.R.O. 404 of 21-11-1960 (id 88383)"),
    "T04": ("NOT_OBTAINED", "IDENTIFY_FIRST not resolved: needs rule-level attribution from the MIML rendition (private store, not opened); India Code holds no per-rule Army Rules records or footnotes. " + NO_GAZ),
    "T05": ("OBTAINED", "Re-fetched from India Code (D07) with documented provenance; byte-identical to the already-held copy d969593b. No newer or other official version listed (Q05). C4 to check whether the held copy was in its comparison set"),
    "T06": ("NOT_OBTAINED", NO_GAZ + ". No amendment touching Appendix II is identified on any official listing"),
    "T07": ("OBTAINED", "India Code record 7f6b1531 (P05/Q01): English consolidated text and Hindi text. Not previously held"),
    "T08": ("OBTAINED", "India Code record 57918ee4 (P06/Q02): English text 'Modified as on 19th November, 2018' and Hindi text. Not previously held. Historical (pre-amendment) wording is not separately offered"),
    "T09": ("NOT_OBTAINED", "No amendment notification for r.194 identified on official listings. " + NO_GAZ),
    "T10": ("OBTAINED_IDENTITY_UNVERIFIED", "Candidate only: the India Code TA Rules compilation (D06) contains Schedules headed 'Modification of Army Rules' / 'Modification of the Army Act 1950' (pp.34-35). It prints no notification number or date, and whether it is the instrument reproduced at the MML locators is not verified (MML not opened). No separate Gazette notification identified"),
    "T11": ("NOT_OBTAINED", "IDENTIFY_FIRST not resolved: footnoted instruments are not machine-identified and no official listing names them. " + NO_GAZ),
    "T12": ("NOT_OBTAINED", "India Code has a record 'INDIAN SOLDIERS (LITIGATION) RULES, 1938' (8fc3d352, P06) but it carries no file (Q03 bundle listing empty). No other allow-listed official copy known"),
    "T13": ("NOT_OBTAINED", "No instrument to acquire was identified: the India Code s.129 record (P14) has no amendment footnote, so no amending Act is named. The as-enacted Army Act Gazette (Extraordinary No.306 of 1950, egazette, sha256 1519957a...) is already held from C13. Historical comparison is for C4"),
    "T14": ("NOT_OBTAINED", "No amendment notification for r.192 identified on official listings. " + NO_GAZ),
    "T15": ("NOT_OBTAINED", NO_GAZ + ". Candidates named in earlier work (not verified here): 1956 App. I amendment (id 100216); S.R.O. 348 of 03-10-1960 (id 88376); Army Amendment Rules 1968 (id 72289); S.R.O. 66 of 14-02-1969 (id 68684); Army (Second Amendment) Rules 1974 (id 55738)"),
    "T16": ("OBTAINED_IDENTITY_UNVERIFIED", "India Code file 'TA Rules 1948.pdf' under record 068319fe 'Territorial Army (Amendment) Rules, 1964' (P07/Q04). Heading says Territorial Army Act Rules 1948 but r.1 says Territorial Army (Amendment) Rules, 1964; no Gazette number/date. Not previously held"),
    "T17": ("NOT_OBTAINED", "Not on India Code: title searches (P08 'Rifles Act', Q09 'Rifles AND 1941') list only the Assam Rifles Act 2006, the Assam Rifles (Amendment) Act 1951 repealed record (no file checked), the Indian Rifles Act 1920 repealed record, and State Acts. No 1941 Rifles Act record; full title not confirmable from official listings"),
    "T18": ("NOT_OBTAINED", "IDENTIFY_FIRST not resolved: the instrument heading is not machine-identified; identification needs the MIML page (private store, not opened). No request made"),
    "T19": ("NOT_OBTAINED", "No amendment notification for r.205 identified on official listings. " + NO_GAZ),
    "T20": ("NOT_OBTAINED", "Act not identified from official listings. (The Indian Tolls (Army and Air Force) Act 1901 text obtained under T07 shows s.8 'Repealed', so the D02 text does not settle it.) No request made for this target"),
    "T21": ("NOT_OBTAINED", "No official listing identifies the amended form of declaration for suspension of rules. " + NO_GAZ),
    "T22": ("NOT_OBTAINED", "IDENTIFY_FIRST not resolved: footnoted amending instrument at the MIML locator is not machine-identified and the MIML page was not opened. No request made"),
    "T23": ("NOT_OBTAINED", "No official copy obtained. Candidates named in earlier work (not verified here): S.R.O. 331 of 23-09-1960 (r.168(2), id 88375) and S.R.O. 404 of 21-11-1960 (r.168(3), id 88383). " + NO_GAZ),
    "T24": ("OBTAINED", "Army Act s.3 footnotes on India Code (P14) name Act 19 of 1955, Act 13 of 1975 and the Adaptation of Laws (No.3) Order 1956. Obtained: Act 13 of 1975 as the Gazette of India Extraordinary Pt II s.1 No.16 of 29-03-1975 (D09, new bytes; the held copy 8358d2b3 differs) and India Code's repealed-record copy (D10); Act 19 of 1955 India Code repealed record (D08, byte-identical to held b1deca27, s.2 and Schedule not reproduced). The Adaptation of Laws (No.3) Order 1956 Gazette is already held from C13 (sha256 45b2c730...)"),
    "T25": ("OBTAINED", "Re-fetched India Code repealed record (D11); byte-identical to the held copy 06729a1f. It is the consolidated text before repeal, not an as-enacted or dated historical version; no other official version is listed (P12)"),
    "T26": ("NOT_OBTAINED", NO_GAZ),
    "T27": ("NOT_OBTAINED", "No acquisition needed: Act 37 of 1992 is already held (C5 DOCUMENTED_PRIMARY); the footnote wording is the Manual's editorial. No request made"),
    "T28": ("OBTAINED","Re-fetched India Code repealed record (D12); byte-identical to the held copy 865cc3e1. Consolidated text before repeal by Act 46 of 2023; no other official version is listed (P13)"),
    "T29": ("NOT_OBTAINED", "No amendment notification for r.68 identified on official listings. " + NO_GAZ),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, type=pathlib.Path)
    ap.add_argument("--targets", required=True, type=pathlib.Path)
    ap.add_argument("--out", required=True, type=pathlib.Path)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.check:
        bad = 0
        for r in csv.DictReader((a.out / "FILES_R4.csv").open(encoding="utf-8")):
            p = a.root / r["stored_as"].replace("<DATA>/", "")
            h = hashlib.sha256(p.read_bytes()).hexdigest()
            ok = h == r["sha256"] and p.stat().st_size == int(r["size"])
            bad += not ok
            print(("OK  " if ok else "BAD ") + r["sha256"][:12], r["size"])
        print("files checked:", sum(1 for _ in csv.DictReader((a.out / "FILES_R4.csv").open(encoding="utf-8"))), "mismatches:", bad)
        sys.exit(1 if bad else 0)

    provs = {}
    for f in sorted((a.root / "provenance").glob("*.json")):
        provs[f.stem] = json.loads(f.read_text())
    files = []
    for sha, p in provs.items():
        sightings = [p] + p.get("other_sightings", [])
        ident, mark = IDENTITY.get(sha, ("NOT INSPECTED", "not scanned"))
        h = p["response_headers"]
        files.append({
            "sha256": sha, "size": p["size"], "plan_step": p["note"], "targets": p["target_id"], "source_url": p["source_url"],
            "retrieved_at": p["retrieved_at"], "content_type": p["content_type"], "etag": h.get("etag") or "",
            "last_modified": h.get("last-modified") or "", "content_length": h.get("content-length") or "",
            "content_disposition": h.get("content-disposition") or "", "robots": p["robots"],
            "already_held": HELD.get(sha, "not held (no match in C9/C10/C13 registers)"),
            "identity_evidence": ident, "access_marking": mark, "stored_as": p["stored_as"],
            "sightings": len(sightings)})
    files.sort(key=lambda r: r["plan_step"])
    with (a.out / "FILES_R4.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(files[0].keys()))
        w.writeheader(); w.writerows(files)
    by_sha = {r["sha256"]: r for r in files}

    out = []
    for t in csv.DictReader(a.targets.open(encoding="utf-8")):
        tid = t["target_id"]
        status, reason = OUTCOME[tid]
        shas = T_FILES.get(tid, [])
        out.append({
            "target_id": tid, "title": t["instrument_or_form"], "acquirability_in": t["acquirability"],
            "status": status, "reason_or_identity_summary": reason,
            "source_urls": " ; ".join(by_sha[s]["source_url"] for s in shas),
            "sha256": " ; ".join(shas), "sizes": " ; ".join(str(by_sha[s]["size"]) for s in shas),
            "identity_evidence": " || ".join(by_sha[s]["identity_evidence"] for s in shas),
            "expected_runs_of_401": t["runs_covered_of_401"], "files_affected": t["files_affected"],
            "manual_region": t["manual_region"], "manual_locators": t["manual_locators"],
            "rechecked_held_file": AR_FORMS if tid in ("T01", "T02", "T03", "T04", "T06", "T09", "T11", "T14", "T15", "T19", "T21", "T23", "T26", "T29") else "",
        })
    with (a.out / "ACQUISITION_RECORD_R4.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0].keys()))
        w.writeheader(); w.writerows(out)
    (a.out / "REQUEST_LOG_R4.csv").write_bytes((a.root / "request_log.csv").read_bytes())
    from collections import Counter
    c = Counter(r["status"] for r in out)
    runs = Counter()
    for r in out:
        runs[r["status"]] += int(r["expected_runs_of_401"])
    print(dict(c), dict(runs), "files", len(files))


if __name__ == "__main__":
    main()
