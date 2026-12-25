"""A successor of a producer generation in which ONE identity record changes: the copy named by a register entry of class
B_BOOK_EXAMINED becomes complete and quotable. Everything else is carried over.

Why a script and not an edit: identities, admissions and receipts are bound to their generation's name and to each other
by hash. Every receipt names the generation; the G05 and G10 receipts seal the identity record. So all names, receipt
hashes and admission ids are rebuilt in one pass, and the proof below compares the result with the predecessor.

    build:  python build_successor.py build --predecessor <stage> --entry register_entry.proposed.json
                --predecessor-revision <HF commit> --commit <producer commit> --out <new folder>
    prove:  python build_successor.py prove --predecessor <stage> --successor <stage> --entry <entry> [--quotation-register <file>]

What may change in the named record is the list ALLOWED. The contract's strict validation (WP2/wp2_validate_generation.py)
is a separate step. Nothing is uploaded. No admission decision, eligibility, gate result or text changes.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / "app/contract"), str(REPO / "app/kbuild")]
from mimamsa_contract.c16 import canonical, receipts, rules        # noqa: E402
from mimamsa_contract.restricted import register_from_bytes        # noqa: E402

TOOL = {"name": "r11-one-record-successor", "version": "1"}
DATE = "20261225"
KINDS = ("identities.jsonl", "admissions.jsonl")                  # compared record by record, the rest byte by byte
RESEALED = ("G05_IDENTITY_RECORD_VALID", "G10_SCHEMA_VALID")       # the receipts that seal the identity record
ALLOWED = {"representation.completeness": ("NOT_CHECKED", "COMPLETE"),
           "representation.content_scope": ("UNDETERMINED", "WHOLE_WORK"),       # the contract asks for it with COMPLETE
           "research_eligibility.state": ("SEARCH_ONLY", "ELIGIBLE_FULL"),
           "research_eligibility.quoting_permitted": (False, True),
           "research_eligibility.basis.0": ("COMPLETENESS_NOT_CHECKED", "TEXT_RELIABLE_NATIVE"),
           "text_derivatives.0.text_reliability": ("not_assessed", "reliable"),  # the contract asks for it with quoting
           "text_derivatives.0.quoting_permitted": (False, True)}
BASIS = "representation.completeness_basis"                        # new: the finding, word for word
HISTORY = "provenance.processing_history"                          # one step is added at its end
FOLDERS = ("derivatives", "image_ocr", "page_ocr")


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def rows(stage: Path, name: str) -> list[dict]:
    return [json.loads(x) for x in (stage / "exchange" / name).read_bytes().decode("utf-8").split("\n") if x]


def stage_files(stage: Path) -> dict[str, bytes]:
    return {p.relative_to(stage).as_posix(): p.read_bytes() for p in stage.rglob("*") if p.is_file()}


def _get(o, path):
    for k in path.split("."):
        o = o[int(k)] if isinstance(o, list) else o[k]
    return o


def _set(o, path, value):
    *head, last = path.split(".")
    at = _get(o, ".".join(head))
    at[int(last) if isinstance(at, list) else last] = value


def text_faults(text: str, pages: int) -> list[str]:
    """What speaks against "reliable" and can be seen in the text alone. It does not compare the text with the page images:
    that is the reviewer's work, and the application's own measure looks for damaged Devanagari only."""
    parts = re.split(r"^\[\[page (\d+)\]\]$", text, flags=re.M)
    out = [] if [int(n) for n in parts[1::2]] == list(range(1, pages + 1)) else ["the pages are not all there in order"]
    out += [f"page {n} has no words" for n, t in zip(parts[1::2], parts[2::2]) if not re.search(r"\w", t)]
    bad = sum(c == "\ufffd" or "\ue000" <= c <= "\uf8ff" or (c < " " and c not in "\n\r\t\f") for c in text)
    return out + ([f"{bad} unreadable characters"] if bad else [])


def changed_identity(ident: dict, entry: dict) -> dict:
    """The named record with the allowed changes. Refuses a record that is not exactly in the expected earlier state."""
    x = json.loads(json.dumps(ident))
    copy = x["source_copy"]
    if (x["doc_id"], copy["sha256"], copy["bytes"], copy["page_count"]) != (entry["doc_id"], entry["sha256"], entry["bytes"], entry["page_count"]):
        raise SystemExit("the entry does not name this copy")
    if entry.get("qualification_class") != "B_BOOK_EXAMINED" or not entry.get("examination"):
        raise SystemExit("only an examined copy, with its examination, is taken")
    if [d["methods"] for d in x["text_derivatives"]] != [["NATIVE_TEXT_LAYER"]] or x["restriction"]["eligibility"] != "ELIGIBLE_ALL_USERS":
        raise SystemExit("not one native text for all users")
    if len(x["research_eligibility"]["basis"]) != 1:
        raise SystemExit("completeness is not the only reason")
    for path, (old, new) in ALLOWED.items():
        if _get(x, path) != old:
            raise SystemExit(f"{path} is not {old!r}")
        _set(x, path, new)
    h, e = x["provenance"]["processing_history"], entry["examination"]
    if "completeness_basis" in x["representation"]:
        raise SystemExit("the record already states a ground for completeness")
    x["representation"]["completeness_basis"] = e["finding"]
    h.append({"seq": len(h) + 1, "operation": "VALIDATE", "tool": {**TOOL, "commit": None, "config_sha256": None}, "inputs": [copy["sha256"], e["record_sha256"]],
              "outputs": [], "actor_kind": "AUTOMATED", "result": "OK",
              "note": f"Examined page by page by {e['examiner']}; record sha256 {e['record_sha256'][:16]}. Human review: {e['human_review'] or 'none'}. "
                      "Complete does not mean in force, unamended or applicable."})
    return x


def build(pred: Path, entry: dict, revision: str, commit: str) -> dict[str, bytes]:
    old = stage_files(pred)
    listed = dict(reversed(l.split("  ", 1)) for l in old.pop("SHA256SUMS").decode().replace("\r\n", "\n").split("\n") if l)
    if listed != {p: sha(b) for p, b in old.items()}:
        raise SystemExit("the predecessor's files are not those of its SHA256SUMS")
    man_b = old["exchange/GENERATION.json"]
    man = json.loads(man_b)
    old_id = man["corpus_generation_id"]
    entry_b = canonical.canonical_bytes(entry)
    gid = f"CG-{DATE}-streama-c14-{sha(man_b + entry_b + TOOL['version'].encode())[:8]}"
    cfg = {"tool": TOOL, "rule": "one identity record changes, every other record is carried over; receipts G05 and G10 are made anew, the "
           "others repeat the predecessor's measurements of the same bytes under the new generation name", "entry": entry,
           "allowed_changes": {**{k: list(v) for k, v in ALLOWED.items()}, BASIS: [None, "the finding"], HISTORY: "one step added"},
           "predecessor": {"corpus_generation_id": old_id, "generation_manifest_sha256": sha(man_b), "hf_revision": revision}}
    cfg_b = canonical.canonical_bytes(cfg)
    cfg_sha = sha(cfg_b)
    reg_b = (REPO / "config/restricted_material.json").read_bytes()
    if sha(reg_b) != man["pinned_inputs"]["restricted_register_sha256"]:
        raise SystemExit("the restricted-material register is not the one the predecessor was checked against")
    register = register_from_bytes(reg_b)

    idents = rows(pred, "identities.jsonl")
    hit = [i for i, x in enumerate(idents) if (x["doc_id"], x["source_copy"]["sha256"]) == (entry["doc_id"], entry["sha256"])]
    if len(hit) != 1:
        raise SystemExit("the named copy is not in the predecessor exactly once")
    idents[hit[0]] = changed_identity(idents[hit[0]], entry)
    t = idents[hit[0]]["text_derivatives"][0]["derivative_text_sha256"]
    if faults := text_faults(old[f"derivatives/{t[:2]}/{t}.txt"].decode("utf-8"), entry["page_count"]):
        raise SystemExit("the text is not reliable: " + "; ".join(faults[:5]))
    for x in idents:
        x["corpus_generation_id"] = gid
        if bad := rules.record_issues(x, register=register):
            raise SystemExit(f"{x['doc_id']}: {bad[0]}")
    by_key = {(x["doc_id"], x["source_copy"]["sha256"]): x for x in idents}

    anchors, relationships = rows(pred, "anchors.jsonl"), rows(pred, "relationships.jsonl")      # carried over; G10 seals them too
    # receipts, oldest revision first: a later one names the hash of the one it supersedes
    arts = {Path(p).stem: json.loads(b) for p, b in old.items() if p.startswith("registers/receipts/")}
    new_sha, out = {}, {}
    for h, a in sorted(arts.items(), key=lambda kv: kv[1]["revision"]):
        if a["corpus_generation_id"] != old_id:
            raise SystemExit("a receipt of another generation")
        a = {**a, "corpus_generation_id": gid, "supersedes_receipt_sha256": a["supersedes_receipt_sha256"] and new_sha[a["supersedes_receipt_sha256"]]}
        ident = by_key[(a["subject"]["doc_id"], a["subject"]["source_copy_sha256"])]
        if a["gate_id"] in RESEALED:
            a["payload"] = {**a["payload"], **({"identity_record_sha256": canonical.record_sha256(ident)} if a["gate_id"] == RESEALED[0]
                                               else {"copy_records_sha256": receipts.copy_records_digest(ident, anchors, relationships)})}
            a["config_sha256"], a["producer"] = cfg_sha, {**TOOL, "commit": commit[:8], "config_sha256": cfg_sha}
        new_sha[h] = receipts.artefact_sha256(a)
        out[receipts.artefact_path(a)] = receipts.artefact_bytes(a)
    short = {k[:16]: v[:16] for k, v in new_sha.items()}

    adms, new_adm = rows(pred, "admissions.jsonl"), {}
    for x in sorted(adms, key=lambda r: r["revision"]):
        was = x["admission_id"]
        x["corpus_generation_id"] = gid
        x["supersedes_admission_id"] = x["supersedes_admission_id"] and new_adm[x["supersedes_admission_id"]]
        for g in x["gates"]:
            if r := g.get("receipt"):
                r["receipt_sha256"] = new_sha[r["receipt_sha256"]]
                if g["gate_id"] in RESEALED:
                    r["config_sha256"] = cfg_sha
        x["reasons"] = [re.sub(r"\b[0-9a-f]{16}\b", lambda m: short.get(m[0], m[0]), t) for t in x["reasons"]]
        new_adm[was] = x["admission_id"] = canonical.admission_id(x)

    files = {k.split("/", 1)[1]: v for k, v in old.items() if k.startswith("exchange/")}
    files["identities.jsonl"], files["admissions.jsonl"] = canonical.dumps_jsonl(idents), canonical.dumps_jsonl(adms)
    man["corpus_generation_id"] = gid
    for f in man["files"]:
        f["sha256"] = sha(files[f["path"]])
    pins = man["pinned_inputs"]
    pins["git"].append({"commit": commit, "purpose": f"successor of {old_id} (GENERATION.json sha256 {sha(man_b)[:16]}): one identity record, {entry['doc_id']}"})
    pins["hf"].append({"repo": pins["hf"][0]["repo"], "revision": revision, "purpose": f"predecessor generation {old_id} (retained, unchanged)"})
    pins["tools"].append({**TOOL, "commit": commit[:8], "config_sha256": cfg_sha})
    files["GENERATION.json"] = (json.dumps(man, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
    if bad := rules.exchange_issues(files, mode="strict", register=register):
        raise SystemExit("not contract-valid: " + "; ".join(str(i) for i in bad[:5]))
    out.update({f"exchange/{k}": v for k, v in files.items()})
    out.update({k: v for k, v in old.items() if k.split("/")[0] in (*FOLDERS, "producer_config")})
    out[f"producer_config/{cfg_sha}.json"] = cfg_b
    out["SHA256SUMS"] = "".join(f"{sha(b)}  {p}\n" for p, b in sorted(out.items())).encode()
    return out


def paths_that_differ(a, b, at="") -> set[str]:
    if isinstance(a, dict) and isinstance(b, dict):
        return set().union(*(paths_that_differ(a.get(k), b.get(k), f"{at}.{k}".strip(".")) for k in a.keys() | b.keys()), set())
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return set().union(*(paths_that_differ(x, y, f"{at}.{i}") for i, (x, y) in enumerate(zip(a, b))), set())
    return set() if type(a) is type(b) and a == b else {at}


def prove(pred: Path, succ: Path, entry: dict, quotation_register: dict | None = None) -> dict:
    """Compares the two generations without using anything the build computed. `problems` must be empty."""
    problems = []
    old_id, new_id = (json.loads((s / "exchange/GENERATION.json").read_bytes())["corpus_generation_id"] for s in (pred, succ))
    if old_id == new_id:
        problems.append("the successor has the predecessor's name")
    named = (entry["doc_id"], entry["sha256"])
    key = lambda x: (x["doc_id"], x["source_copy"]["sha256"])       # noqa: E731
    a, b = ({key(x): x for x in rows(s, "identities.jsonl")} for s in (pred, succ))
    if a.keys() != b.keys():
        problems.append("the copies are not the same")
    changed = {}
    for k in a.keys() & b.keys():
        if b[k]["corpus_generation_id"] != new_id:
            problems.append(f"{k[0]}: names another generation")
        d = paths_that_differ(a[k], {**b[k], "corpus_generation_id": old_id})
        if d:
            changed[k] = d
    if set(changed) != {named}:
        problems.append(f"changed identity records: {sorted(k[0] for k in changed)}")
    if named in changed and changed[named] != {*ALLOWED, BASIS, HISTORY}:
        problems.append(f"changed fields: {sorted(changed[named])}")
    if named in a and named in b:
        problems += [f"{p} is not {new!r}" for p, (_, new) in ALLOWED.items() if _get(b[named], p) != new]
        if _get(b[named], "representation").get("completeness_basis") != entry["examination"]["finding"]:
            problems.append("the ground for completeness is not the finding of the entry")
        if _get(b[named], HISTORY)[:-1] != _get(a[named], HISTORY):
            problems.append("the earlier history is not kept")

    def admission(x):
        gates = [{**g, "receipt": g.get("receipt") and {m: v for m, v in g["receipt"].items() if m not in ("receipt_sha256", *(("config_sha256",) if g["gate_id"] in RESEALED else ()))}}
                 for g in x["gates"]]
        y = {m: v for m, v in x.items() if m not in ("admission_id", "supersedes_admission_id", "corpus_generation_id")}
        return json.dumps({**y, "gates": gates, "reasons": [re.sub(r"\b[0-9a-f]{16}\b", "#", t) for t in x["reasons"]]}, sort_keys=True)

    def receipt(x):
        y = {m: v for m, v in x.items() if m not in ("corpus_generation_id", "supersedes_receipt_sha256")}
        if x["gate_id"] in RESEALED:
            y = {m: v for m, v in y.items() if m not in ("config_sha256", "producer")}
            y["payload"] = {m: v for m, v in x["payload"].items() if not m.endswith("_sha256")}
        return json.dumps(y, sort_keys=True)
    n = {}
    for what, form, load in (("admissions", admission, lambda s: rows(s, "admissions.jsonl")),
                             ("receipts", receipt, lambda s: [json.loads(p.read_bytes()) for p in (s / "registers/receipts").iterdir()])):
        x, y = (collections.Counter(map(form, load(s))) for s in (pred, succ))
        n[what] = sum(y.values())
        if x != y:
            problems.append(f"{what} differ by more than names and hashes: {sum((x - y).values())} gone, {sum((y - x).values())} new")
    x, y = ({p.relative_to(s).as_posix(): sha(p.read_bytes()) for f in FOLDERS for p in (s / f).rglob("*") if p.is_file()} for s in (pred, succ))
    if x != y:
        problems.append("text files differ")
    n["text_files"] = len(y)
    # each resealed receipt must seal the successor's own records
    anchors, relationships = rows(succ, "anchors.jsonl"), rows(succ, "relationships.jsonl")
    for p in sorted((succ / "registers/receipts").iterdir()):
        r = json.loads(p.read_bytes())
        i = b.get((r["subject"]["doc_id"], r["subject"]["source_copy_sha256"]))
        if r["gate_id"] in RESEALED and (i is None or r["payload"].get("identity_record_sha256", r["payload"].get("copy_records_sha256")) != (
                canonical.record_sha256(i) if r["gate_id"] == RESEALED[0] else receipts.copy_records_digest(i, anchors, relationships))):
            problems.append(f"{r['subject']['doc_id']}: receipt {r['gate_id'][:3]} seals other records")
    # the other exchange records do not name the generation: they must be the same bytes. Of the manifest only the name, the file
    # hashes and what is added to the pinned inputs may differ. The predecessor's producer configurations stay, one is added.
    x, y = ({p.name: p.read_bytes() for p in (s / "exchange").iterdir()} for s in (pred, succ))
    if x.keys() != y.keys():
        problems.append("the exchange files are not the same")
    problems += [f"{k} differs" for k in sorted(x.keys() & y.keys() - {*KINDS, "GENERATION.json"}) if x[k] != y[k]]
    m, w = (json.loads(v["GENERATION.json"]) for v in (x, y))
    if [{**f, "sha256": 0} for f in m["files"]] != [{**f, "sha256": 0} for f in w["files"]]:
        problems.append("the manifest lists other files or counts")
    problems += [f"{f['path']}: the manifest gives another hash" for f in w["files"] if f["path"] not in y or sha(y[f["path"]]) != f["sha256"]]
    pm, pw = m.pop("pinned_inputs"), w.pop("pinned_inputs")
    if {**m, "corpus_generation_id": 0, "files": 0} != {**w, "corpus_generation_id": 0, "files": 0}:
        problems.append("the manifest differs in more than name, hashes and pinned inputs")
    if pm.keys() != pw.keys() or any((pw[k][:len(v)] != v or len(pw[k]) != len(v) + 1) if k in ("git", "hf", "tools") else pw[k] != v
                                     for k, v in pm.items() if k in pw):
        problems.append("the pinned inputs are not the predecessor's with one entry added to each list")
    x, y = ({p.name: p.read_bytes() for p in (s / "producer_config").glob("*")} for s in (pred, succ))
    if any(y.get(k) != v for k, v in x.items()) or len(y) != len(x) + 1:
        problems.append("the producer configurations are not the predecessor's and one more")
    only = lambda m: {k for k, r in m.items() if r["research_eligibility"]["basis"] == ["COMPLETENESS_NOT_CHECKED"]}     # noqa: E731
    may = lambda m: {k for k, r in m.items() if r["research_eligibility"]["quoting_permitted"]}                          # noqa: E731
    if only(a) - only(b) != {named} or only(b) - only(a) or may(b) - may(a) != {named} or may(a) - may(b):
        problems.append("more than the named copy changes its eligibility")
    report = {"predecessor": old_id, "successor": new_id, "identities": len(b), "changed_records": sorted(k[0] for k in changed),
              "changed_fields": sorted(changed.get(named, [])), **n,
              "refused_only_for_completeness": [len(only(a)), len(only(b))], "quotable_by_identity": [len(may(a)), len(may(b))]}
    if quotation_register is not None:
        reg = {(e["doc_id"], e["sha256"]) for e in quotation_register["document_authorisations"]}
        w = [reg & only(m) for m in (a, b)]
        report["registered_and_refused_only_for_completeness"] = [len(w[0]), len(w[1])]
        if w[0] - w[1] != {named} & w[0] or w[1] - w[0]:
            problems.append("another registered copy changes")
    return {**report, "problems": problems}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=("build", "prove"))
    for k in ("predecessor", "entry"):
        ap.add_argument(f"--{k}", required=True)
    for k in ("predecessor-revision", "commit", "out", "successor", "quotation-register"):
        ap.add_argument(f"--{k}")
    a = ap.parse_args(argv)
    entry = json.loads(Path(a.entry).read_text(encoding="utf-8"))
    if a.what == "build":
        if not re.fullmatch(r"[0-9a-f]{40}", a.predecessor_revision or "") or not re.fullmatch(r"[0-9a-f]{40}", a.commit or ""):
            raise SystemExit("--predecessor-revision and --commit must be full commit ids")
        out = Path(a.out)
        if out.exists() and any(out.iterdir()):
            raise SystemExit("the output folder is not empty")
        files = build(Path(a.predecessor), entry, a.predecessor_revision, a.commit)
        for p, b in files.items():
            (out / p).parent.mkdir(parents=True, exist_ok=True)
            (out / p).write_bytes(b)
        g = files["exchange/GENERATION.json"]
        print(json.dumps({"corpus_generation_id": json.loads(g)["corpus_generation_id"], "generation_manifest_sha256": sha(g), "files": len(files)}))
        return 0
    q = json.loads(Path(a.quotation_register).read_text(encoding="utf-8")) if a.quotation_register else None
    r = prove(Path(a.predecessor), Path(a.successor), entry, q)
    print(json.dumps(r, indent=1))
    return 1 if r["problems"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
