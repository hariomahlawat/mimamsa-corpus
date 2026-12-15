"""V3A reference resolution: generate provision_reference_matrix.json from provision_inventory.json.

Usage: python -I make_provision_reference_matrix.py   (run in this folder; rewrites provision_reference_matrix.json)

Each row is a query form for an instrument held in the corpus. The expected outcome is written here as an intent
(which instrument, which provision word, which number) and turned into exact provision-record ids ONLY from the
inventory (the split of the held text, produced by bench RetrievalEval --provision-inventory). The generator refuses a
row whose expectation the inventory does not support (e.g. a "resolved" row for a number that is not in the split), so
no expected id is guessed. The resolver under test is not consulted.
"""
import json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
INV = json.load(open(os.path.join(HERE, "provision_inventory.json"), encoding="utf-8"))
DOCS = {d["doc_id"]: d for d in INV["documents"]}
KIND = {"Section": "s", "Rule": "r", "Regulation": "reg", "Paragraph": "reg", "Article": "reg"}


def numbers(doc):
    d = DOCS[doc]
    return d.get("numbers", "").split() if d.get("numbers") else []


def omitted(doc):
    d = DOCS[doc]
    return d.get("omitted_as_printed", "").split() if d.get("omitted_as_printed") else []


def uid(doc, n):
    return f"{doc}#{DOCS[doc]['kind']}{n}"


def all_with(kind, n):
    return sorted(uid(d, n) for d, x in DOCS.items() if x.get("kind") == kind and n in numbers(d))


def title_terms(doc):
    return set(re.findall(r"[a-z0-9]+", (DOCS[doc]["title"] or "").lower()))


# ---------------------------------------------------------------- expectation helpers (inventory-checked)
def res(doc, n, sub=None, proviso=None, inst=None, omitted_as_printed=None):
    assert n in numbers(doc), f"{doc} has no split {n}: a resolved expectation is not supported by the inventory"
    if omitted_as_printed is not None:
        assert (n in omitted(doc)) == omitted_as_printed, f"{doc} {n}: printed-omission flag differs from the row"
    e = {"state": "resolved", "number": n, "units": [uid(doc, n)], "sub": sub, "proviso": proviso}
    if inst:
        e["instrument_state"] = inst
    return e


def unnamed(kind, n, sub=None, proviso=None):
    c = all_with(kind, n)
    assert c, f"no held instrument has {kind}{n}"
    return {"state": "ambiguous", "reason": "instrument_not_named", "number": n, "instrument_state": "not_named",
            "candidates": c, "sub": sub, "proviso": proviso}


def generic(kind, n, word):
    """ "section 22 of the Act": every split instrument whose title has the generic word and has the number."""
    words = {word, word + "s", word.rstrip("s")}
    c = sorted(uid(d, n) for d, x in DOCS.items() if x.get("kind") == kind and n in numbers(d) and title_terms(d) & words)
    assert len(c) >= 2
    return {"state": "ambiguous", "reason": "instrument_ambiguous", "number": n, "candidates": c}


def editions(docs, n):
    c = sorted(uid(d, n) for d in docs if n in numbers(d))
    return {"state": "ambiguous", "reason": "several_editions", "number": n, "candidates": c}


def not_held(n):
    return {"state": "unresolved", "reason": "instrument_not_held", "number": n, "instrument_state": "not_held", "units": [], "candidates": []}


def not_found(doc, n):
    assert DOCS[doc]["structure"]["state"] == "split" and n not in numbers(doc), f"{doc} {n} is split: not_found not supported"
    return {"state": "unresolved", "reason": "provision_not_found", "number": n, "units": []}


def unsplit(doc, n):
    assert DOCS[doc]["structure"]["state"] == "not_split"
    return {"state": "unresolved", "reason": "structure_unavailable", "number": n, "units": []}


def mismatch(doc, n, also=()):
    """Provision word does not fit the instrument: unresolved; the same number of the instrument's own kind and of the
    requested kind in related instruments (`also`) are offered as candidates, never as units."""
    inc = [uid(doc, n)] if n in numbers(doc) else []
    for d in also:
        assert n in numbers(d), f"{d} has no {n}"
        inc.append(uid(d, n))
    return {"state": "unresolved", "reason": "kind_mismatch", "number": n, "units": [], "candidates_include": inc}


ROWS = []


def row(rid, query, form, *expect, instrument=None, source="owner-directive-2026-12-09", must_not=()):
    r = {"id": rid, "query": query, "form": form, "instrument": instrument, "source": source, "expect": list(expect)}
    if must_not:
        r["must_not_contain"] = list(must_not)
    ROWS.append(r)


AA, AR, AFA, NA, AFT = "act-army-1950", "rules-army-rules-1954", "act-air-force-1950", "act-navy-1957", "act-armed-forces-tribunal-2007"
BNS, BNSS, BSA, IPC, CRPC, IEA = "act-bns-2023", "act-bnss-2023", "act-bsa-2023", "act-ipc-1860", "act-crpc-1973", "act-evidence-1872"
CODEX = "codex-differential-2026-12-09"
COORD = "coordinator-wrong-kind-2026-12-09"

# ---- Army Act 1950
row("AA-01", "s.69", "bare abbreviation, no instrument", unnamed("s", "69"))
row("AA-02", "sec 69", "bare 'sec', no instrument", unnamed("s", "69"))
row("AA-03", "section 69 of the Army Act", "section N of the <Act>", res(AA, "69", inst="named"), instrument=AA)
row("AA-04", "Army Act s 69", "<Act> s N", res(AA, "69"), instrument=AA)
row("AA-05", "AA 69", "abbreviation + number", res(AA, "69", inst="abbreviation"), instrument=AA)
row("AA-06", "Army Act, 1950, section 69", "year with commas", res(AA, "69"), instrument=AA)
row("AA-07", "Army Act 1950 section 69", "year without comma", res(AA, "69"), instrument=AA)
row("AA-08", "ARMY ACT 1950 SECTION 69", "capitals (not a neutral citation)", res(AA, "69"), instrument=AA)
row("AA-09", "AA s.69", "abbreviation + s.N", res(AA, "69"), instrument=AA)
row("AA-10", "A.A. 69", "dotted abbreviation + number", res(AA, "69", inst="abbreviation"), instrument=AA)
row("AA-11", "u/s 69 AA", "u/s N <abbr>", res(AA, "69"), instrument=AA)
row("AA-12", "section 69 read with section 70 of the Army Act", "read with (instrument printed once)",
    res(AA, "69", inst="inherited"), res(AA, "70", inst="named"), instrument=AA)
row("AA-13", "ss. 75-76 Army Act", "range ss. N-M (omitted provisions)",
    res(AA, "75", omitted_as_printed=True), res(AA, "76", omitted_as_printed=True), instrument=AA)
row("AA-14", "sections 75 to 76 of the Army Act", "range 'sections N to M'", res(AA, "75"), res(AA, "76"), instrument=AA)
row("AA-15", "section 127 of the Army Act", "omitted provision", res(AA, "127", omitted_as_printed=True), instrument=AA)
row("AA-16", "section 3(xviii) of the Army Act", "Roman sub-clause", res(AA, "3", sub="(xviii)"), instrument=AA)
row("AA-17", "clause (a) of section 69 of the Army Act", "clause before the section", res(AA, "69", sub="(a)"), instrument=AA)
row("AA-18", "Army Act 1957 section 69", "wrong year (fails closed)", not_held("69"), instrument=AA, must_not=[uid(AA, "69")])
row("AA-19", "Army Act s.69 civil offence", "reference + topic words", res(AA, "69"), instrument=AA)
row("AA-20", "punishment under section 69 of the Army Act", "topic words + reference", res(AA, "69"), instrument=AA)
row("AA-21", "AA 75-76", "abbreviation + range", res(AA, "75"), res(AA, "76"), instrument=AA)
row("AA-22", "section 5 of the Army Act", "omitted provision (low number)", res(AA, "5", omitted_as_printed=True), instrument=AA)
row("AA-23", "Army Act 1950 rule 22", "wrong kind: rule of an Act", mismatch(AA, "22", also=[AR]), instrument=AA, source=CODEX,
    must_not=[])
ROWS[-1]["expect"][0]["candidates_include"] = [uid(AA, "22"), uid(AR, "22")]
row("AA-24", "rule 69 of the Army Act", "wrong kind: rule N of the Act", mismatch(AA, "69"), instrument=AA, source=COORD)

# ---- Army Rules 1954
row("AR-01", "Army Rules 1954 rule 22", "<Rules> <year> rule N (year read as title)", res(AR, "22", inst="named"), instrument=AR, source=CODEX)
row("AR-02", "rule 22 of the Army Rules", "rule N of the <Rules>", res(AR, "22"), instrument=AR)
row("AR-03", "AR 22", "abbreviation + number", res(AR, "22", inst="abbreviation"), instrument=AR)
row("AR-04", "r. 22(2)", "r. N(sub), no instrument", unnamed("r", "22", sub="(2)"))
row("AR-05", "rule 22 sub-rule (2) of the Army Rules", "rule N sub-rule (k)", res(AR, "22", sub="(2)"), instrument=AR)
row("AR-06", "sub-rule (2) of rule 22 of the Army Rules, 1954", "sub-rule (k) of rule N", res(AR, "22", sub="(2)"), instrument=AR)
row("AR-07", "proviso to rule 22 of the Army Rules", "proviso to rule N", res(AR, "22", proviso="proviso"), instrument=AR)
row("AR-08", "Army Rules, 1954, r. 22", "year with commas, r. N", res(AR, "22"), instrument=AR)
row("AR-09", "Army Rules 1954 r.22", "<Rules> <year> r.N", res(AR, "22"), instrument=AR, source=CODEX)
row("AR-10", "Army Rules 1954 r 22", "<Rules> <year> r N", res(AR, "22"), instrument=AR, source=CODEX)
row("AR-11", "rule 22 Army Rules 1954", "rule N <Rules> <year>", res(AR, "22"), instrument=AR, source=CODEX)
row("AR-12", "Army Rule 22", "singular 'Army Rule N' (narrowed by kind)", res(AR, "22", inst="narrowed_by_kind"), instrument=AR, source=CODEX)
row("AR-13", "Army Rules r22", "r22 without space", res(AR, "22"), instrument=AR, source=CODEX)
row("AR-14", "rule 25 of the Army Rules", "omitted rule", res(AR, "25", omitted_as_printed=True), instrument=AR)
row("AR-15", "rules 22 to 24 of the Army Rules", "range rules N to M", res(AR, "22"), res(AR, "23"), res(AR, "24"), instrument=AR)
row("AR-16", "rule 22", "rule N, no instrument (same number in several Rules)", unnamed("r", "22"))
row("AR-17", "Army Rules 1954 section 22", "wrong kind: section of Rules", mismatch(AR, "22", also=[AA]), instrument=AR, source=COORD)
row("AR-18", "Army Rules 1960 rule 22", "wrong year (fails closed)", not_held("22"), instrument=AR, must_not=[uid(AR, "22")])
row("AR-19", "rule 22 and rule 23 of the Army Rules", "two rules, instrument printed once", res(AR, "22", inst="inherited"), res(AR, "23"), instrument=AR)
row("AR-20", "Army Rules rule 22 read with Army Act section 69", "two instruments read together", res(AR, "22"), res(AA, "69"), instrument=AR)
row("AR-21", "first proviso to sub-rule (2) of rule 22 of the Army Rules", "ordinal proviso + sub-rule", res(AR, "22", sub="(2)", proviso="first proviso"), instrument=AR)
row("AR-22", "Army Rules 1954 AR 22", "title + abbreviation + number (not a neutral citation)", res(AR, "22"), instrument=AR)

# ---- Air Force Act 1950
row("AF-01", "section 71 of the Air Force Act", "section N of the <Act>", res(AFA, "71"), instrument=AFA)
row("AF-02", "AFA 71", "abbreviation + number", res(AFA, "71", inst="abbreviation"), instrument=AFA)
row("AF-03", "Air Force Act, 1950 s.71", "year with comma, s.N", res(AFA, "71"), instrument=AFA)
row("AF-04", "Air Force Rules rule 22", "instrument not held", not_held("22"), must_not=all_with("r", "22"))
row("AF-05", "Air Force Act rule 22", "wrong kind: rule of an Act", mismatch(AFA, "22"), instrument=AFA, source=COORD)
row("AF-06", "section 69 of the Air Force Act", "same number in several Acts (scoped)", res(AFA, "69"), instrument=AFA, must_not=[uid(AA, "69")])

# ---- Navy Act 1957
row("NA-01", "Navy Act 1957 section 48", "<Act> <year> section N", res(NA, "48"), instrument=NA)
row("NA-02", "NA 48", "abbreviation + number", res(NA, "48", inst="abbreviation"), instrument=NA)
row("NA-03", "section 48 of the Navy Act, 1957", "section N of the <Act>, <year>", res(NA, "48"), instrument=NA)
row("NA-04", "Navy Act regulation 3", "wrong kind: regulation of an Act", mismatch(NA, "3"), instrument=NA, source=COORD)
row("NA-05", "section 186 of the Navy Act", "omitted provision", res(NA, "186", omitted_as_printed=True), instrument=NA)
row("NA-06", "Navy Rules rule 5", "instrument not held", not_held("5"), must_not=all_with("r", "5"))

# ---- Armed Forces Tribunal Act 2007
row("AFT-01", "AFT Act s 14", "short name + s N", res(AFT, "14"), instrument=AFT)
row("AFT-02", "section 14 of the Armed Forces Tribunal Act, 2007", "full title + year", res(AFT, "14"), instrument=AFT)
row("AFT-03", "AFT Act 2007 section 30", "short name + year", res(AFT, "30"), instrument=AFT)
row("AFT-04", "AFT Act rule 5", "wrong kind: rule of an Act", mismatch(AFT, "5"), instrument=AFT, source=COORD)
row("AFT-05", "section 14(1) of the AFT Act", "sub-section", res(AFT, "14", sub="(1)"), instrument=AFT)

# ---- BNS / IPC (never mapped onto each other)
row("BNS-01", "BNS 103", "abbreviation + number", res(BNS, "103", inst="abbreviation"), instrument=BNS, must_not=[uid(IPC, "103"), uid(IPC, "302")])
row("BNS-02", "section 103 BNS", "section N <abbr>", res(BNS, "103"), instrument=BNS, must_not=[uid(IPC, "103")])
row("BNS-03", "Bharatiya Nyaya Sanhita, 2023 section 103", "full title + year", res(BNS, "103"), instrument=BNS)
row("BNS-04", "BNS s.302", "abbreviation + s.N", res(BNS, "302"), instrument=BNS, must_not=[uid(IPC, "302")])
row("IPC-01", "IPC 302", "abbreviation + number", res(IPC, "302", inst="abbreviation"), instrument=IPC, must_not=[uid(BNS, "302"), uid(BNS, "103")])
row("IPC-02", "302 IPC", "number + abbreviation", res(IPC, "302"), instrument=IPC, must_not=[uid(BNS, "302"), uid(BNS, "103")])
row("IPC-03", "I.P.C. 302", "dotted abbreviation", res(IPC, "302"), instrument=IPC, must_not=[uid(BNS, "302")])
row("IPC-04", "section 302 of the Indian Penal Code", "full title (title prints no year)", res(IPC, "302"), instrument=IPC)
row("IPC-05", "IPC 1860 s 302", "year from the instrument number", res(IPC, "302"), instrument=IPC)
row("IPC-06", "BNS equivalent of IPC 302", "equivalence question: IPC only, nothing mapped",
    res(IPC, "302"), instrument=IPC, must_not=[uid(BNS, "302"), uid(BNS, "103")])
row("IPC-07", "section 302 IPC and section 103 BNS", "two instruments in one query", res(IPC, "302"), res(BNS, "103"),
    must_not=[uid(BNS, "302"), uid(IPC, "103")])
row("IPC-08", "section 34 IPC", "section N <abbr>", res(IPC, "34"), instrument=IPC, must_not=[uid(BNS, "34")])

# ---- CrPC / BNSS
row("CRPC-01", "CrPC 125", "abbreviation + number", res(CRPC, "125"), instrument=CRPC, must_not=[uid(BNSS, "125")])
row("CRPC-02", "Cr.P.C. 125", "dotted abbreviation", res(CRPC, "125"), instrument=CRPC, must_not=[uid(BNSS, "125")])
row("CRPC-03", "section 125 of the Code of Criminal Procedure", "full title", res(CRPC, "125"), instrument=CRPC)
row("CRPC-04", "CrPC 482", "not in the (incomplete) split", not_found(CRPC, "482"), instrument=CRPC, must_not=[uid(BNSS, "482")])
row("BNSS-01", "BNSS 144", "abbreviation + number", res(BNSS, "144"), instrument=BNSS, must_not=[uid(CRPC, "144")] if "144" in numbers(CRPC) else [])

# ---- BSA / Evidence Act
row("BSA-01", "BSA 63", "abbreviation + number", res(BSA, "63"), instrument=BSA)
row("IEA-01", "section 65B of the Indian Evidence Act", "not in the (incomplete) split", not_found(IEA, "65B"), instrument=IEA, must_not=[uid(BSA, "63")])
row("IEA-02", "IEA 3", "abbreviation; not in the split", not_found(IEA, "3"), instrument=IEA)
row("IEA-03", "Evidence Act 1872 section 1", "title + year", res(IEA, "1"), instrument=IEA)

# ---- Regulations
assert not any("secrets" in title_terms(d) for d in DOCS)
row("NH-01", "section 3 of the Official Secrets Act", "capitalised title of an instrument not held", not_held("3"), must_not=all_with("s", "3"))
row("NH-02", "Air Force Rules 1969 rule 14", "Rules title + year not held", not_held("14"), must_not=all_with("r", "14"))
row("REG-01","Regulations for the Army para 381", "instrument not held", not_held("381"))
row("REG-02", "Regulations for the Army 1987 para 381", "instrument + year not held", not_held("381"))
row("REG-03", "regulation 3 of the Navy (Pension) Regulations, 1964", "regulation N of the <Regulations>",
    res("regs-the-navy-pension-regulations-1964", "3"), instrument="regs-the-navy-pension-regulations-1964")

# ---- ambiguity and structure states
row("AMB-01", "section 22 of the Act", "generic instrument word", generic("s", "22", "act"))
row("AMB-02", "rule 5 of the Rules", "generic instrument word", generic("r", "5", "rule"))
row("AMB-03", "Tribunals Reforms Act section 3", "two editions, no year",
    editions(["act-the-tribunals-reforms-act-2021", "act-the-tribunals-reforms-act-2026"], "3"))
row("AMB-04", "s.3", "very common number, no instrument", unnamed("s", "3"))
row("STR-01", "rule 3 of the Army and Air Force (Disposal of Private Property) Rules, 1953", "held but not split (segmenter failure visible)",
    unsplit("rules-the-army-and-air-force-disposal-of-private-property-rules-1953", "3"))

if __name__ == "__main__":
    ids = [r["id"] for r in ROWS]
    assert len(ids) == len(set(ids))
    out = {"note": "Generated by make_provision_reference_matrix.py from provision_inventory.json; edit the generator, not this file.",
           "inventory_generation": INV["generation"], "rows": ROWS}
    with open(os.path.join(HERE, "provision_reference_matrix.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
        f.write("\n")
    print(len(ROWS), "rows")
