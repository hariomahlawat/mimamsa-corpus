"""Rebuild the two data tables of the research candidate WP7 (config/research/wp7.json) from the held provisions.

  build_wp7_tables.py build --units <dir> --out <dir>   write both tables (never inside the repository: see below)
  build_wp7_tables.py check --units <dir>               rebuild in memory, compare with the hashes pinned in wp7.json

<dir> holds one units_<doc_id>.jsonl per instrument, one provision per line as the provision page of the application
serves it: doc_id, number, heading, omitted, text (list of paragraphs). config/research/wp7_tables.json pins the files the
evaluated tables were made from, the printed names of the instruments, and every decision that is not made by a rule.
Same inputs, same bytes. No network, no question and no evaluation material is read.

Facts table: {doc_id: {"doc": [notes], "units": {number: [notes]}}}. A note is a fixed sentence round words printed in the
held text, with the provision they stand in. Types, in the order they are listed under a provision:
  T  the provision is printed as omitted or repealed; or a held successor's repeal clause names the whole Act
  S  the Act of another service, with the first persons its own section 2 makes subject to it
  R  the provision's own heading names a court-martial, a court of inquiry or summary disposal: the heading, quoted
  X  the provision's own words contain a proviso or exception: its opening words, quoted
  C  the printed heading of the chapter it stands in, when that names a proceeding, a forum or a stage
  P  (listed first) its heading names the class of person it deals with; neighbours with the same heading for another class
Remedy table: the provisions that give a person a petition, application, appeal or complaint, and those that trigger them.

The output quotes the Regulations for the Army, so `build` refuses a folder inside a git working tree; the console shows
hashes and counts only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROFILE = ROOT / "config/research/wp7.json"
INPUTS = ROOT / "config/research/wp7_tables.json"

AA, AR, AFT = "act-army-1950", "rules-army-rules-1954", "act-armed-forces-tribunal-2007"
REGS = "regulations-army-1987"
# Longest cleanly split provision: about 17,000 characters. Anything over this is several provisions run together.
BLOCK = 40_000


# ---- reading

def load_units(folder: Path) -> dict[str, list[dict]]:
    units: dict[str, list[dict]] = {}
    for f in sorted(folder.glob("units_*.jsonl"), key=lambda p: p.name):
        for line in f.read_text(encoding="utf8").split("\n"):
            if line.strip():
                u = json.loads(line)
                units.setdefault(u["doc_id"], []).append(u)
    return units


def raw(u: dict) -> str:
    return " ".join(u.get("text") or [])


def flat(s: str) -> str:
    return " ".join(s.split())


def first_words(s: str, n: int = 12) -> str:
    w = s.split()
    return " ".join(w[:n]) + (" …" if len(w) > n else "")


# "<n>. <Heading>.—" : another printed provision starts. "<d>[" before the number is a footnote mark.
NEXT_PROVISION = re.compile(r"(?<=[\s.;:])(?:\d+\[)?(\d+[A-Z]{0,2})\.\s*[A-Z][^.\[\]\u2014\u2013]{2,120}?"
                            r"(?:\.\s*[\u2014\u2013-]{1,2}|\s*[\u2014\u2013]{1,2})")


def own_span(number: str, text: str) -> str:
    """The provision's own words: from its printed number to the next provision printed in the same text. Empty when its
    number is not printed at the start, so that nothing is attributed to the wrong provision."""
    printed = "-?".join(re.escape(x) for x in re.findall(r"\d+|[A-Za-z]+", number))
    start = re.match(r"\s*(?:\d+\[)?" + printed + r"\s*[.\s]", text)
    if not start:
        return ""
    nxt = NEXT_PROVISION.search(text, start.end())
    while nxt and nxt.group(1) == number:
        nxt = NEXT_PROVISION.search(text, nxt.end())
    return text[:nxt.start()] if nxt else text


# ---- facts table

class Facts:
    def __init__(self) -> None:
        self.table: dict[str, dict] = {}

    def add(self, doc: str, number: str | None, kind: str, text: str, source: tuple[str, str], quote: str) -> None:
        entry = self.table.setdefault(doc, {"doc": [], "units": {}})
        notes = entry["doc"] if number is None else entry["units"].setdefault(number, [])
        notes.append({"anchor": {"doc": source[0], "number": source[1], "quote": quote}, "text": text, "type": kind})

    def ordered(self) -> dict:
        return {d: {"doc": e["doc"], "units": dict(sorted(e["units"].items()))} for d, e in sorted(self.table.items())}


OMITTED = re.compile(r"^\s*[\d\w\- ]*?\.?\s*(?:\[[^\]]*\]\s*)?"
                     r"((?:Omitted|Rep\.|Repealed|Cancelled|Deleted)(?:\s|\b).{0,30}?\b(?:by|vide)\b.*)$", re.I)
OMITTED_END = re.compile(r"\s(?:\d+[A-Z]?(?:\s*(?:-|–|to)\s*\d+[A-Z]?)?\.\s*\[|CHAPTER\b|PART\b|STATE AMENDMENT|_{3,})")
ACT_REPEALED = re.compile(r"The ([A-Z][^()]{3,80}?),?\s*(?:\d{4}\s*)?\((\d+ of \d{4})\) is hereby repealed")


def notes_changed_law(facts: Facts, units: dict, instruments: dict) -> None:
    by_number = {i["act_number"]: d for d, i in instruments.items() if i.get("act_number") and d in units}
    for doc, us in units.items():
        for u in us:
            m = OMITTED.match(raw(u))
            if m:   # a provision marked omitted without a printed basis gets no note
                basis = OMITTED_END.split(m.group(1))[0].strip().rstrip(".")
                facts.add(doc, u["number"], "T", f"{basis}. It may still govern facts before that change.",
                          (doc, u["number"]), first_words(basis))
            for m in ACT_REPEALED.finditer(raw(u)):
                old = by_number.get(m.group(2))
                if old and old != doc:
                    facts.add(old, None, "T", f"{instruments[old]['label']} was repealed by {instruments[doc]['label']}, "
                              f"s. {u['number']}, with savings. Which law governs depends on the date of the facts and on "
                              "those savings.", (doc, u["number"]), first_words(m.group(0)))


def notes_other_service(facts: Facts, units: dict, instruments: dict) -> None:
    for doc, us in units.items():
        label = instruments.get(doc, {}).get("label", "")
        s2 = next((raw(u) for u in us if u["number"] == "2"), "")
        if not re.match(r"(The )?(Air Force|Navy) Act", label):
            continue
        persons = re.search(r"\(a\)\s*([^;:]{5,120})", s2)
        law = re.search(r"shall be subject to ([A-Za-z ]{3,30}?) wherever", s2)
        if not persons or not law:
            continue
        limb = persons.group(1).strip().rstrip(",")
        subject_to = "it" if law.group(1).strip() == "this Act" else law.group(1).strip()
        facts.add(doc, None, "S", f"This is a provision of {label}. Its section 2 makes subject to {subject_to}, among "
                  f"others, '{limb}'.", (doc, "2"), first_words(limb))


COURT_MARTIAL = re.compile(r"(?:(?:summary general|general|district|summary)(?:\s*(?:,|and|or)\s*)?)+\s*courts?[- ]martial", re.I)
OTHER_PROCEEDING = re.compile(r"courts? of inquiry|summary disposal", re.I)
EXCLUDING = re.compile(r"\b(?:other than|except|not|non)\b", re.I)


def notes_heading(facts: Facts, units: dict) -> None:
    for doc, us in units.items():
        if doc not in (AA, AR) and not doc.startswith(REGS):
            continue
        for u in us:
            h = u.get("heading") or ""
            if EXCLUDING.search(h) or not (COURT_MARTIAL.search(h) or OTHER_PROCEEDING.search(h)):
                continue
            # quoted whole, as printed: the listed heading may be cut short, so read on to the first full stop
            text, short = flat(raw(u)), flat(h)
            m = re.match(re.escape(u["number"]) + r"\.?\s*" + re.escape(short), text, re.I)
            if not m:
                continue
            stop = re.search(r"\.(?=\s|[\u2013\u2014-]|$)", text[m.end():])
            printed = text[len(u["number"]):m.end() + (stop.start() if stop else 0)].lstrip(". ")
            printed = re.sub(r"[\s.\-\u2013\u2014:]+$", "", printed)
            if len(printed) <= len(short) + 40:   # else no stop near the heading: its end cannot be shown
                facts.add(doc, u["number"], "R", f"Its heading reads: '{printed}'.", (doc, u["number"]), first_words(h))


PROVISO = re.compile(r"(Provided (?:further |also )?that|Nothing in this (?:section|rule|paragraph|Act)|shall not apply)", re.I)
CLAUSE_START = re.compile(r"(?:\([a-z0-9]+\)\s*)?(?:[A-Z][a-z]|[Pp]rovided)")


def notes_proviso(facts: Facts, units: dict) -> None:
    for doc, us in units.items():
        for u in us:
            if len(flat(raw(u))) > BLOCK:
                continue
            text = own_span(u["number"], raw(u))
            m = PROVISO.search(text)
            if not m or m.start() > 20_000:
                continue
            start = m.start()
            if m.group(1).lower().startswith("shall"):   # quote from the start of its sentence or clause
                start = max(text.rfind(c, 0, start) for c in ".;:") + 1
            quote = first_words(text[start:].strip(), 8)
            if CLAUSE_START.match(quote):   # else it opens on a bracket or footnote mark: no garbled quotation
                facts.add(doc, u["number"], "X", f"Its text contains an express proviso or exception ('{quote}').",
                          (doc, u["number"]), quote)


CHAPTER = re.compile(r"\b(CHAPTER\s+([IVXLC]+))\s+((?:[A-Z][A-Z,\-\u2013\u2019' ]+?|OF|AND|THE)+?)"
                     r"(?=\s+\d+[A-Z]?\.\s|\s+[A-Z][a-z]|\s*$)")
PROCEEDING_CHAPTER = re.compile(r"\b(?:ARREST|TRIAL|COURTS?[- ]MARTIAL|PROCEDURE|CONFIRMATION|REVISION|EXECUTION|PARDONS?"
                                r"|TRIBUNAL|APPLICATIONS?(?!\s+OF\b)|APPEALS?)\b")
ROMAN = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}


def roman(numeral: str) -> int:
    v = [ROMAN[c] for c in numeral]
    return sum(-a if a < b else a for a, b in zip(v, v[1:] + [0]))


def notes_chapter(facts: Facts, units: dict, instruments: dict) -> None:
    for doc in (AA, AFT, AR):
        printed: list[tuple[dict, str]] = []   # a range printed once is listed once per number: count it once
        for u in units.get(doc, []):
            if (t := flat(raw(u))) not in {p[1] for p in printed}:
                printed.append((u, t))
        # a chapter heading is printed after the last provision of the chapter before
        heads = [(i, roman(m.group(2)), m.group(1), m.group(3).strip())
                 for i, (_, t) in enumerate(printed) for m in CHAPTER.finditer(t)]
        numerals = [h[1] for h in heads]
        for k, (i, numeral, chapter, name) in enumerate(heads):
            if k + 1 < len(heads):
                if numerals[k + 1] != numeral + 1:
                    continue   # the next heading is not printed: where this chapter ends is unknown
                end = heads[k + 1][0] + 1
            else:
                if numerals != list(range(numerals[0], numerals[0] + len(numerals))):
                    continue
                end = len(printed)
            if not PROCEEDING_CHAPTER.search(name):
                continue
            for u, _ in printed[i + 1:end]:
                facts.add(doc, u["number"], "C", f"It is in the part of {instruments[doc]['label']} headed '{chapter} {name}'.",
                          (doc, printed[i][0]["number"]), f"{chapter} {name}")


PERSONS = (r"(persons other than officers, junior commissioned officers and warrant officers|persons other than officers"
           r"|officers, junior commissioned officers and warrant officers"
           r"|Officer, Junior Commissioned Officer or Warrant Officer|warrant officer or non-commissioned officer"
           r"|junior commissioned officers"
           r"|(?<!commissioned )(?<!warrant )(?<!other )(?<!superior )(?<!enrolling )[Oo]fficers?)")
PLURAL = {"officer": "officers", "officers": "officers",   # also "Officers"
          "warrant officer or non-commissioned officer": "warrant officers and non-commissioned officers",
          "officer, junior commissioned officer or warrant officer": "officers, junior commissioned officers and warrant officers"}
CLASS_HEADINGS = [re.compile(p.replace("PERSONS", PERSONS)) for p in (
    r"^(Remedy of aggrieved) PERSONS$", r"^(Cashiering of) PERSONS$", r"^(Punishment of) PERSONS(?: by .*)?$",
    r"^(Deductions from pay and allowances of) PERSONS$", r"^(Reduction of) PERSONS$",
    r"^(Result of certain punishments in the case of) a PERSONS$", r"^(Termination of service of) an PERSONS by .*$",
    r"^(Retirement of) PERSONS$", r"^(Retirement of) an PERSONS at his own request$",
    r"^(Summary disposal of charges against) PERSONS$")]
PRINTED_HEADING = re.compile(r"^(?:\d+\[)?[\dA-Z\-]+\.\s*(.{5,170}?)\.(?:\u2014|\s*\(1\)|\s+[A-Z])")


def class_notes(units: dict) -> list[tuple[str, str, dict]]:
    """(doc, number, note) for each Army Act and Army Rules provision whose heading names the persons it deals with."""
    rows = []
    for doc, word in ((AA, "Section"), (AR, "Rule")):
        for u in units.get(doc, []):
            if u.get("omitted") or not u.get("heading"):
                continue
            text = re.sub(r"\s+", " ", raw(u))
            m = PRINTED_HEADING.match(text)
            heading = (m[1] if m else re.sub(r"\s+", " ", u["heading"])).strip(" .")
            m = next((g for p in CLASS_HEADINGS if (g := p.match(heading))), None)
            if m:
                rows.append((doc, word, u["number"], m[1], PLURAL.get(m[2].lower(), m[2]), heading))
    out = []
    for doc, word, number, subject, persons, heading in rows:
        others: dict[str, list[str]] = {}
        for doc2, _, number2, subject2, persons2, _ in rows:
            if (doc2, subject2) == (doc, subject) and persons2 != persons:
                others.setdefault(persons2, []).append(number2)
        text = f"{word} {number} covers only {persons}."
        for p, ns in others.items():
            text += f" {word}s {' and '.join(ns)} cover {p}." if len(ns) > 1 else f" {word} {ns[0]} covers {p}."
        out.append((doc, number, {"type": "P", "text": text, "anchor": {"doc": doc, "number": number, "quote": heading}}))
    return out


def build_facts(units: dict, instruments: dict) -> bytes:
    facts = Facts()
    notes_changed_law(facts, units, instruments)
    notes_other_service(facts, units, instruments)
    notes_heading(facts, units)
    notes_proviso(facts, units)
    notes_chapter(facts, units, instruments)
    table = facts.ordered()
    for doc, number, note in class_notes(units):
        table.setdefault(doc, {"doc": [], "units": {}})["units"].setdefault(number, []).insert(0, note)
    return json.dumps(table, ensure_ascii=False).encode("utf8")


# ---- remedy table

REMEDY_DOCS = (AA, AR, AFT)
GRANT = re.compile(
    r"(?:aggrieved by|against)\s+(?:any\s+|the\s+|an?\s+)?(?:final\s+)?(?:order|finding|sentence|decision)[^.;]{0,160}?"
    r"(?:may\s+(?:present|make|prefer)\s+(?:a|an)\s+(petition|application|appeal)|\b(appeal)\s+shall\s+lie)"
    r"|\b(appeal)\s+shall\s+lie\s+to\s+the\s+[A-Z][a-z]+\s+Court\s+against\s+the\s+final\s+(?:decision|order)[^.;]{0,40}"
    r"|\bmay\b[^.;]{0,80}?\bprefer\s+a\s+(petition|appeal)\s+against\s+the\s+(?:finding|order|decision|sentence)\s+of\s+the\s+"
    r"[A-Z][\w ]{2,40}", re.I)
COMPLAINT = re.compile(r"(?:(?:deems|considers|thinks) himself (?:wronged|aggrieved)|aggrieved)[^.;]{0,260}?"
                       r"(may\s+(?:make\s+a\s+)?complain(?:t)?)\b", re.I)
# whose decision the remedy is taken against
OBJECTS = [("court-martial", re.compile(r"courts?[- ]martial", re.I)), ("Tribunal", re.compile(r"\bTribunal\b", re.I)),
           ("Medical Board", re.compile(r"\bMedical Board\b", re.I)),
           ("service matter", re.compile(r"\bservice matters?\b", re.I))]
DECIDES = re.compile(r"\b(?:finding|sentence|order|decision|convict\w*|tried|trial|awarded|punish\w*)\b", re.I)


def build_remedies(units: dict, not_linked: set[tuple[str, str]]) -> bytes:
    provisions = [(d, u, own_span(u["number"], t) if len(t := flat(raw(u))) <= BLOCK else "")
                  for d in REMEDY_DOCS for u in units.get(d, [])]
    remedies = []
    for doc, u, text in provisions:
        for sentence in re.split(r"(?<=[.;])\s+", text):
            m = GRANT.search(sentence)
            against = m and next((name for name, p in OBJECTS if p.search(m.group(0))), None)
            if against:
                remedies.append({"doc": doc, "heading": u.get("heading"), "number": u["number"], "object": against,
                                 "quote": " ".join(m.group(0).split()[:30]), "link": (doc, u["number"]) not in not_linked})
                break
    known = {(r["doc"], r["number"]) for r in remedies}
    triggers = {name: [{"doc": d, "number": u["number"]} for d, u, t in provisions
                       if (d, u["number"]) not in known and p.search(t) and DECIDES.search(t)]
                for name, p in OBJECTS if any(r["object"] == name for r in remedies)}
    # complaints were added after the triggers were frozen, and trigger nothing
    for doc, u, text in provisions:
        if (doc, u["number"]) not in known and (m := COMPLAINT.search(text)):
            remedies.append({"doc": doc, "number": u["number"], "heading": u.get("heading"), "object": "wrong by a superior",
                             "quote": flat(m.group(1)), "link": (doc, u["number"]) not in not_linked})
    return json.dumps({"remedies": remedies, "triggers": dict(sorted(triggers.items()))}, ensure_ascii=False, indent=1).encode("utf8")


# ---- commands

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_all(units_dir: Path, inputs: dict) -> dict[str, bytes]:
    units = load_units(units_dir)
    if missing := sorted(set(inputs["instruments"]) - set(units)):
        raise SystemExit(f"no provisions for: {', '.join(missing)}")
    not_linked = {(x["doc"], x["number"]) for x in inputs["exceptions"]["remedy_not_linked"]}
    return {"FactsTable": build_facts(units, inputs["instruments"]), "RemedyTable": build_remedies(units, not_linked)}


def changed_inputs(units_dir: Path, inputs: dict) -> list[str]:
    pinned = {f"units_{d}.jsonl": i["units_sha256"] for d, i in inputs["instruments"].items()}
    found = {f.name: sha256(f.read_bytes()) for f in units_dir.glob("units_*.jsonl")}
    return sorted(n for n in pinned.keys() | found.keys() if pinned.get(n) != found.get(n))


def in_git_tree(folder: Path) -> bool:
    folder = folder.resolve()
    return any((p / ".git").exists() for p in (folder, *folder.parents))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Rebuild or check the data tables of the research candidate WP7.")
    sub = ap.add_subparsers(dest="command", required=True)
    for name in ("build", "check"):
        p = sub.add_parser(name)
        p.add_argument("--units", type=Path, required=True)
        p.add_argument("--profile", type=Path, default=PROFILE)
        p.add_argument("--inputs", type=Path, default=INPUTS)
        if name == "build":
            p.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.command == "build" and in_git_tree(a.out):
        raise SystemExit("the tables quote the Regulations for the Army: choose a folder outside any git working tree")
    pinned = json.loads(a.profile.read_text(encoding="utf8"))["tables"]
    inputs = json.loads(a.inputs.read_text(encoding="utf8"))
    changed = changed_inputs(a.units, inputs)
    for name in changed:
        print(f"input differs from the evaluated one: {name}")
    tables = build_all(a.units, inputs)
    same = True
    for key, data in tables.items():
        ok = sha256(data) == pinned[key]["sha256"]
        same &= ok
        print(f"{'same as evaluated' if ok else 'DIFFERENT'}  {pinned[key]['file']}  {sha256(data)}")
        if a.command == "build":
            a.out.mkdir(parents=True, exist_ok=True)
            (a.out / pinned[key]["file"]).write_bytes(data)
    return 0 if a.command == "build" or (same and not changed) else 1


if __name__ == "__main__":
    sys.exit(main())
