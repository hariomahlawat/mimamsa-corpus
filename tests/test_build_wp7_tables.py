"""tools/research/build_wp7_tables.py: the note and remedy rules on invented provisions (no held text), and the command's
comparison with the pinned hashes. The evaluated tables themselves are checked with `check --units <dir>`, off CI."""
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("build_wp7_tables", ROOT / "tools/research/build_wp7_tables.py")
wp7 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(wp7)

AA, AR, AFT, SEA, OLD, NEW = wp7.AA, wp7.AR, wp7.AFT, "act-sea", "act-old", "act-new"
INSTRUMENTS = {AA: {"label": "The Test Act, 1950", "act_number": None}, AR: {"label": "Test Rules", "act_number": None},
               AFT: {"label": "The Test Tribunal Act", "act_number": None},
               SEA: {"label": "The Navy Act, 1900", "act_number": "3 of 1900"},
               OLD: {"label": "The Old Act", "act_number": "7 of 1901"}, NEW: {"label": "The New Act", "act_number": "8 of 1999"}}


def unit(doc, number, heading, body, omitted=False, printed=None):
    return {"doc_id": doc, "number": number, "heading": heading, "omitted": omitted,
            "text": [printed or f"{number}. {heading}.—{body}"]}


def facts(*units):
    by_doc = {}
    for u in units:
        by_doc.setdefault(u["doc_id"], []).append(u)
    return json.loads(wp7.build_facts(by_doc, INSTRUMENTS))


def notes(table, doc, number, kind):
    return [n["text"] for n in table.get(doc, {"units": {}})["units"].get(number, []) if n["type"] == kind]


def test_changed_law_needs_printed_words():
    t = facts(unit(AA, "7", "[Kites.]", "", True, "7. [Kites.] Omitted by the Test (Amendment) Act, 1970, s. 2. CHAPTER II BOATS"),
              unit(AA, "8", "Blank", "", True, "8. [Blank.]"),
              unit(OLD, "1", "Short title", "This is the Old Act."),
              unit(NEW, "9", "Repeal", "The Old Act, 1901 (7 of 1901) is hereby repealed."))
    assert notes(t, AA, "7", "T") == ["Omitted by the Test (Amendment) Act, 1970, s. 2. It may still govern facts before that change."]
    assert notes(t, AA, "8", "T") == []   # marked omitted, no printed basis: never guessed
    assert [n["text"][:55] for n in t[OLD]["doc"]] == ["The Old Act was repealed by The New Act, s. 9, with sav"]
    assert t[OLD]["doc"][0]["anchor"]["doc"] == NEW


def test_other_service_is_named_in_its_own_words():
    s2 = "The following shall be subject to sea law wherever they are: (a) every sailor of the fleet; (b) others."
    t = facts(unit(SEA, "2", "Persons", s2), unit(AA, "2", "Persons", s2))
    assert t[SEA]["doc"][0]["text"] == ("This is a provision of The Navy Act, 1900. Its section 2 makes subject to sea law, "
                                        "among others, 'every sailor of the fleet'.")
    assert AA not in t


def test_heading_is_quoted_whole_and_an_excluding_heading_gives_nothing():
    t = facts(unit(AA, "3", "Seating of general", "x", printed="3. Seating of general court-martial and guests.—They sit."),
              unit(AA, "4", "Seating of district court-martial", "", printed="4. Seating of district court-martial and guests.—They sit."),
              unit(AA, "5", "Seating other than at a general court-martial", "They stand."))
    assert notes(t, AA, "3", "R") == []   # the listed heading names no proceeding
    assert notes(t, AA, "4", "R") == ["Its heading reads: 'Seating of district court-martial and guests'."]
    assert notes(t, AA, "5", "R") == []


def test_proviso_belongs_to_the_provision_it_stands_in():
    t = facts(unit(AA, "10", "Lamps", "Lamps are lit. Provided that no lamp shall be lit at noon on a holiday."),
              unit(AA, "11", "Oil", "Oil is kept. 12. Wicks.—Wicks are cut. Provided that no wick is cut twice."),
              unit(AA, "13", "Glass", "Glass is clean. 1[(2) This section shall not apply to jars."),
              unit(AA, "14", "Jars", "Provided that jars are shut.", printed="Jars. Provided that jars are shut."),
              unit(AA, "15", "Block", "Provided that it is long. " + "word " * 9000))
    assert notes(t, AA, "10", "X") == ["Its text contains an express proviso or exception ('Provided that no lamp shall be lit at …')."]
    for number in ("11", "13", "14", "15"):   # a neighbour's words, a garbled opening, no printed number, an unsplit block
        assert notes(t, AA, number, "X") == []


def test_chapter_needs_a_known_extent_and_a_proceeding():
    def act(last):
        return facts(unit(AA, "1", "A", "One. CHAPTER II ARREST"), unit(AA, "2", "B", "Two. CHAPTER III PAY OF PERSONS"),
                     unit(AA, "3", "C", f"Three. {last}"), unit(AA, "4", "D", "Four."))
    t = act("CHAPTER IV APPEAL")
    assert notes(t, AA, "2", "C") == ["It is in the part of The Test Act, 1950 headed 'CHAPTER II ARREST'."]
    assert notes(t, AA, "3", "C") == []   # not a proceeding
    assert notes(t, AA, "4", "C") == ["It is in the part of The Test Act, 1950 headed 'CHAPTER IV APPEAL'."]
    assert notes(act("CHAPTER VI APPEAL"), AA, "4", "C") == []   # a chapter heading is missing: extent unknown


def test_class_line_names_neighbours_and_comes_first():
    t = facts(unit(AA, "20", "Punishment of officers", "Fined. Provided that no fine is doubled."),
              unit(AA, "21", "Punishment of persons other than officers by captains", "Fined."),
              unit(AA, "22", "Punishment of persons other than officers by majors", "Fined."),
              unit(AA, "23", "Seats of presiding officers", "Seated."),
              unit(AR, "16A", "Retirement of Officers", "They retire."))
    assert notes(t, AA, "20", "P") == ["Section 20 covers only officers. Sections 21 and 22 cover persons other than officers."]
    assert notes(t, AA, "21", "P") == ["Section 21 covers only persons other than officers. Section 20 covers officers."]
    assert notes(t, AA, "23", "P") == []
    assert notes(t, AR, "16A", "P") == ["Rule 16A covers only officers."]
    assert [n["type"] for n in t[AA]["units"]["20"]] == ["P", "X"]


def test_remedies_triggers_and_links():
    units = {AA: [unit(AA, "30", "Petitions", "A person aggrieved by any order of a court-martial may present a petition."),
                  unit(AA, "31", "Complaints", "Any person who deems himself wronged by a senior may complain to the next."),
                  unit(AA, "32", "Trial", "A court-martial shall record its finding."),
                  unit(AA, "33", "Benches", "A court-martial shall have benches.")],
             AFT: [unit(AFT, "40", "Appeal", "An appeal shall lie to the Supreme Court against the final order of the Tribunal.")]}
    t = json.loads(wp7.build_remedies(units, {(AFT, "40")}))
    assert [(r["number"], r["object"], r["link"]) for r in t["remedies"]] == [
        ("30", "court-martial", True), ("40", "Tribunal", False), ("31", "wrong by a superior", True)]
    assert t["triggers"] == {"Tribunal": [], "court-martial": [{"doc": AA, "number": "32"}]}


@pytest.fixture
def files(tmp_path):
    units = tmp_path / "units"
    units.mkdir()
    (units / f"units_{AA}.jsonl").write_bytes((json.dumps(unit(AA, "20", "Punishment of officers", "Fined.")) + "\n").encode())
    inputs = {"instruments": {AA: {"label": "The Test Act, 1950", "act_number": None,
                                   "units_sha256": hashlib.sha256((units / f"units_{AA}.jsonl").read_bytes()).hexdigest()}},
              "exceptions": {"remedy_not_linked": []}}
    built = wp7.build_all(units, inputs)
    profile = {"tables": {k: {"file": f"{k}.json", "sha256": hashlib.sha256(v).hexdigest()} for k, v in built.items()}}
    (tmp_path / "inputs.json").write_text(json.dumps(inputs), encoding="utf8")
    (tmp_path / "profile.json").write_text(json.dumps(profile), encoding="utf8")
    return units, ["--units", str(units), "--inputs", str(tmp_path / "inputs.json"), "--profile", str(tmp_path / "profile.json")]


def test_check_and_build(files, tmp_path, monkeypatch, capsys):
    units, args = files
    assert wp7.main(["check", *args]) == 0
    monkeypatch.setattr(wp7, "in_git_tree", lambda _: False)
    assert wp7.main(["build", *args, "--out", str(tmp_path / "out")]) == 0
    assert wp7.sha256((tmp_path / "out/FactsTable.json").read_bytes()) in capsys.readouterr().out
    with (units / f"units_{AA}.jsonl").open("a", encoding="utf8") as f:
        f.write(json.dumps(unit(AA, "21", "Punishment of persons other than officers", "Fined.")) + "\n")
    assert wp7.main(["check", *args]) == 1
    assert "input differs from the evaluated one" in capsys.readouterr().out


def test_build_refuses_a_git_working_tree(files, tmp_path):
    (tmp_path / ".git").mkdir()
    with pytest.raises(SystemExit):
        wp7.main(["build", *files[1], "--out", str(tmp_path / "out")])


def test_pinned_inputs_name_every_exception_with_its_reason_and_record():
    inputs = json.loads(wp7.INPUTS.read_text(encoding="utf8"))
    assert all(set(i) == {"label", "act_number", "units_sha256"} for i in inputs["instruments"].values())
    for x in (x for group in inputs["exceptions"].values() for x in group):
        assert x["doc"] in inputs["instruments"] and x["reason"] and x["record"]
