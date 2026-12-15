"""V3 Stream A: build the nomenclature taxonomy, provision-judgment crosswalk and completeness report for the owner's
local collection (names only: folder hierarchy and filenames; no document content, no OCR).

Inputs : --root <collection root> (walked for every folder and file), --inventory LOCAL_INVENTORY.jsonl (C16 local
         inventory: sha256 and normalised-text/content identity per relative path), --v2 <taxonomy-v2 dir> (comparison).
Outputs: --out <local restricted dir>   per-document records (FILES/FOLDERS/NODES/EDGES/GROUPS/REVIEW), kept locally;
         --report <committed dir>        aggregate counts only (no filenames, no party names, no paths of documents).
Run    : python -I build_nomenclature.py --root <DATA>/Judgements --inventory <...>/LOCAL_INVENTORY.jsonl
                 --v2 <...>/taxonomy-v2 --out <DATA>/v3-exec/nomenclature --report <REPO>/.../P2/nomenclature [--check]
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import sys
import unicodedata
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nomenclature as nm  # noqa: E402

TOOL = {"name": "v3-streamA-nomenclature", "version": "1.0.0", "rule": nm.RULE}


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def inventory_id(rel: str) -> str:   # identical to the C16 local inventory id
    return "L-" + sha(unicodedata.normalize("NFC", rel.replace("\\", "/")).casefold().encode())[:20]


def slug(v: str) -> str:
    import re
    s = unicodedata.normalize("NFKD", v).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:80] or "unnamed"


def subject_id(folders: list[str]) -> str:   # same construction as the contract's local_subject_id
    joined = "__".join(slug(f) for f in folders)
    if len(joined) > 150:
        joined = joined[:137] + "~" + sha("/".join(folders).encode())[:12]
    return f"SUBJ:local:{joined}"


def prov_node(code: str, num: str) -> str:
    return f"PROV:{code}:{nm.INSTRUMENTS[code][1]}.{num}"


def edge(kind, src, dst, basis, rel, **kw):
    e = {"edge_kind": kind, "source": src, "target": dst, "basis": basis, "relative_path": rel,
         "verification": kw.pop("verification", "CANDIDATE"), "is_finding": False, "has_legal_effect": False,
         "rule": nm.RULE, **kw}
    e["edge_id"] = "E-" + sha(json.dumps([kind, src, dst, basis, rel, kw.get("raw_label")], ensure_ascii=False).encode())[:24]
    return e


def build(root: Path, inventory: list[dict], v2dir: Path | None):
    inv = {r["relative_path"]: r for r in inventory}
    dirs, files = [], []
    for dp, dn, fn in os.walk(root):
        rel_dir = PurePosixPath(Path(dp).relative_to(root).as_posix())
        if str(rel_dir) != ".":
            dirs.append(str(rel_dir))
        for f in fn:
            files.append(str(rel_dir / f) if str(rel_dir) != "." else f)
    dirs.sort(), files.sort()

    # ---- folder segments: parse each distinct label, then resolve instrument context
    seg_cache = {lab: nm.parse_folder_segment(lab) for d in dirs for lab in d.split("/")}
    # sibling-label inference: label -> instruments it sits under (by explicit ancestor) elsewhere in the collection
    under = collections.defaultdict(set)

    def context_of(parts):
        """instrument from the nearest ancestor naming one (explicit), else a context folder (inferred)."""
        for lab in reversed(parts):
            s = seg_cache[lab]
            if s["kind"] == "INSTRUMENT":
                return s["instrument"], "ANCESTOR_EXPLICIT"
            k = nm.key(lab)
            if k in nm.CONTEXT_FOLDERS:
                return nm.CONTEXT_FOLDERS[k], "ANCESTOR_CONTEXT_INFERRED"
        return None, None

    def unit_adjust(seg_inst, s):
        # a 'Rule n' label under an Army Act context means the Army Rules (owner reading of AR), never Act sections
        if seg_inst == "AA-1950" and s.get("provision_unit") == "rule":
            return "AR-1954"
        return seg_inst

    for d in dirs:
        parts = d.split("/")
        inst, basis = context_of(parts[:-1])
        if inst:
            under[nm.key(parts[-1])].add((unit_adjust(inst, seg_cache[parts[-1]]), basis))

    folders = {}
    for d in dirs:
        parts = d.split("/")
        s = dict(seg_cache[parts[-1]])
        s["relative_path"], s["depth"] = d, len(parts)
        s["original_classification"] = parts
        if s["kind"] in ("PROVISION", "CHAPTER", "SUBJECT") and s.get("instrument") is None:
            inst, basis = context_of(parts[:-1])
            if inst:
                s["instrument"], s["instrument_basis"] = unit_adjust(inst, s), basis
                if s["instrument"] != inst:
                    s["flags"] = s["flags"] + ["RULE_LABEL_UNDER_ACT_CONTEXT_READ_AS_ARMY_RULES"]
            else:
                found = under.get(nm.key(parts[-1]), set())
                cands = sorted({i for i, _ in found})
                if len(cands) == 1:
                    via = {b for i, b in found}
                    s["instrument"] = cands[0]
                    s["instrument_basis"] = ("SIBLING_LABEL_INFERRED" if "ANCESTOR_EXPLICIT" in via
                                             else "SIBLING_LABEL_INFERRED_VIA_CONTEXT_FOLDER")
                elif len(cands) > 1:
                    s["instrument_basis"], s["instrument_candidates"] = "AMBIGUOUS", cands
                elif s["kind"] in ("PROVISION", "CHAPTER"):
                    s["instrument_basis"] = "NONE"
        # chapters: the instrument named by the range label must agree with the parent instrument
        if s["kind"] == "CHAPTER":
            pinst, _ = context_of(parts[:-1])
            if s["instrument"] is None and pinst:
                s["instrument"], s["instrument_basis"] = pinst, "ANCESTOR_EXPLICIT"
            if pinst and s["instrument"] and pinst != s["instrument"]:
                s["flags"] = s["flags"] + ["CHAPTER_INSTRUMENT_DIFFERS_FROM_PARENT_FOLDER"]
                s["parent_instrument"] = pinst
            if s["instrument"] is None:
                cands = sorted({i for i, _ in under.get(nm.key(parts[-1]), set())})
                if len(cands) == 1:
                    s["instrument"], s["instrument_basis"] = cands[0], "SIBLING_LABEL_INFERRED"
        if s["kind"] == "SUBJECT" and s.get("embedded_provision_candidate") and s.get("instrument"):
            s["flags"] = s["flags"] + ["EMBEDDED_PROVISION_WITH_CONTEXT"]
        s["status"] = folder_status(s)
        folders[d] = s

    # ---- nodes
    nodes = {}

    def add(nid, **kw):
        nodes.setdefault(nid, {"node_id": nid, **kw})

    for code, (label, _) in nm.INSTRUMENTS.items():
        pass
    for d, s in folders.items():
        parts = d.split("/")
        sid = subject_id(parts)
        add(sid, kind="subject_folder", original_label=parts[-1], original_path=d,
            parent=subject_id(parts[:-1]) if len(parts) > 1 else None, segment_kind=s["kind"],
            proposed_label=s.get("subject_label"), verification="CURATED_NAVIGATION")
        if s["instrument"]:
            add(f"INST:{s['instrument']}", kind="statutory_instrument", label=nm.INSTRUMENTS[s["instrument"]][0],
                verification="CURATED_NAVIGATION")
        if s["kind"] == "CHAPTER" and s["instrument"]:
            ch = s["chapter"]
            cid = f"CHAP:{s['instrument']}:ch.{ch['number']}"
            add(cid, kind="chapter", instrument=s["instrument"], number=ch["number"], title_as_labelled=ch["title"],
                provision_range=ch["range"], original_labels=[], verification="CANDIDATE")
            if parts[-1] not in nodes[cid]["original_labels"]:
                nodes[cid]["original_labels"].append(parts[-1])

    # ---- files, edges
    edges, recs = [], []
    for rel in files:
        parts = rel.split("/")
        fname = parts[-1]
        f = nm.parse_filename(fname)
        status = nm.file_status(f)
        r = inv.get(rel) or {}
        doc = f"COPY:{r['sha256']}" if r.get("sha256") else f"PATH:{inventory_id(rel)}"
        fol = parts[:-1]
        rec = {"inventory_id": inventory_id(rel), "relative_path": rel, "original_folder_classification": fol,
               "original_filename": fname, "sha256": r.get("sha256"), "normalized_text_sha256": r.get("normalized_text_sha256"),
               "content_identity_sha256": r.get("content_identity_sha256"), "extension": PurePosixPath(fname).suffix.lower(),
               "parse": f, "status": status, "in_inventory": bool(r)}
        recs.append(rec)
        # subject classification for every folder level
        for depth in range(1, len(fol) + 1):
            seg = folders["/".join(fol[:depth])]
            if seg["kind"] in ("TOOL_ARTEFACT",):
                continue
            edges.append(edge("classified_under_subject", doc, subject_id(fol[:depth]), "FOLDER_PATH", rel,
                              verification="CURATED_NAVIGATION", raw_label=fol[depth - 1], depth=depth))
            if seg["kind"] == "CHAPTER" and seg["instrument"]:
                edges.append(edge("classified_under_chapter", doc, f"CHAP:{seg['instrument']}:ch.{seg['chapter']['number']}",
                                  "FOLDER_PATH", rel, raw_label=fol[depth - 1], instrument_basis=seg["instrument_basis"]))
            nums = list(seg["provisions"])
            if seg["kind"] == "SUBJECT" and "EMBEDDED_PROVISION_WITH_CONTEXT" in seg["flags"]:
                nums = [seg["embedded_provision_candidate"]]
            for num in nums:
                if seg["instrument"]:
                    edges.append(edge("associated_with_provision", doc, prov_node(seg["instrument"], num), "FOLDER_PATH", rel,
                                      raw_label=fol[depth - 1], instrument_basis=seg["instrument_basis"]))
                    add(prov_node(seg["instrument"], num), kind="provision", instrument=seg["instrument"], number=num,
                        verification="CANDIDATE")
                    if seg.get("subject_label"):
                        edges.append(edge("subject_concerns_provision", subject_id(fol[:depth]), prov_node(seg["instrument"], num),
                                          "FOLDER_LABEL", d_path(fol[:depth]), raw_label=fol[depth - 1]))
                else:
                    edges.append(edge("associated_with_provision", doc, None, "FOLDER_PATH", rel, raw_label=fol[depth - 1],
                                      instrument_basis=seg.get("instrument_basis"), unresolved_number=num,
                                      instrument_candidates=seg.get("instrument_candidates", [])))
        # filename provisions
        code = f["instrument"]
        for num in f["provisions"]:
            edges.append(edge("associated_with_provision", doc, prov_node(code, num), "FILENAME_PATTERN", rel,
                              raw_label=f["stem"][:60] if not f["contains_personal_identifier"] else "<redacted>",
                              instrument_basis=f["instrument_basis"]))
            add(prov_node(code, num), kind="provision", instrument=code, number=num, verification="CANDIDATE")
        for ep in f.get("embedded_provisions", []):
            inst = ep["instrument"]
            basis = ep["instrument_basis"]
            if inst is None and ep.get("raw_instrument_label") is None:
                # context from the nearest instrument folder
                for depth in range(len(fol), 0, -1):
                    seg = folders["/".join(fol[:depth])]
                    if seg.get("instrument"):
                        inst, basis = seg["instrument"], "FOLDER_CONTEXT_FOR_FILENAME"
                        break
            if inst and (ep["unit"] == "section") == (nm.INSTRUMENTS[inst][1] in ("s", "art")):
                edges.append(edge("associated_with_provision", doc, prov_node(inst, ep["number"]), "FILENAME_EMBEDDED_REFERENCE",
                                  rel, instrument_basis=basis))
                add(prov_node(inst, ep["number"]), kind="provision", instrument=inst, number=ep["number"], verification="CANDIDATE")
            else:
                edges.append(edge("associated_with_provision", doc, None, "FILENAME_EMBEDDED_REFERENCE", rel,
                                  unresolved_number=ep["number"], unit=ep["unit"], raw_instrument_label=ep.get("raw_instrument_label"),
                                  instrument_basis=basis or "NONE"))
        # chapter containment for provisions with a chapter folder above them
        for depth in range(1, len(fol) + 1):
            seg = folders["/".join(fol[:depth])]
            if seg["kind"] == "CHAPTER" and seg["instrument"] == code and code:
                lo, hi = int(seg["chapter"]["range"]["from"]), int(seg["chapter"]["range"]["to"])
                for num in f["provisions"]:
                    n = int("".join(ch for ch in num if ch.isdigit())[:3] or 0)
                    if lo <= n <= hi:
                        edges.append(edge("provision_within_chapter", prov_node(code, num),
                                          f"CHAP:{code}:ch.{seg['chapter']['number']}", "FOLDER_RANGE", rel))
                    else:
                        edges.append(edge("provision_outside_folder_chapter_range", prov_node(code, num),
                                          f"CHAP:{code}:ch.{seg['chapter']['number']}", "FOLDER_RANGE", rel,
                                          note="filename provision lies outside the folder's stated range"))

    # ---- duplicate and rendition reconciliation: union of every association across copies of one work candidate
    groups = {}
    key_of = {}
    for rec in recs:
        k = rec["sha256"] and ("BIN", rec["sha256"])
        key_of[rec["relative_path"]] = k
    # union-find over binary identity and normalised text identity (renditions in another format)
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        parent[find(a)] = find(b)

    # A text/content identity is a rendition link only if it does not join different cases: a hash shared by copies
    # whose filenames name different parties or citations is degenerate (typically empty or image-only text) and is
    # not used. Binary identity (same sha256) always joins: it is the same file filed under several folders.
    def case_key(rec):
        p = rec["parse"]
        if p["citations"]:
            c = p["citations"][0]
            return f"CIT:{c['kind']}:{c['year']}:{c['volume']}:{c['page']}"
        if p["parties"] and p["parties"].get("respondent"):
            return "PTY:" + slug(p["parties"]["petitioner"])[:40] + "|" + slug(p["parties"]["respondent"])[:20]
        return None

    by_hash = collections.defaultdict(list)
    for rec in recs:
        for kind in ("normalized_text_sha256", "content_identity_sha256"):
            if rec[kind]:
                by_hash[(kind, rec[kind])].append(rec)
    degenerate = {h for h, rs in by_hash.items() if len({case_key(r) for r in rs} - {None}) > 1}
    for rec in recs:
        p = rec["relative_path"]
        find(p)
        if rec["sha256"]:
            union(p, ("BIN", rec["sha256"]))
        for kind in ("normalized_text_sha256", "content_identity_sha256"):
            if rec[kind] and (kind, rec[kind]) not in degenerate:
                union(p, (kind, rec[kind]))
    members = collections.defaultdict(list)
    for rec in recs:
        members[find(rec["relative_path"])].append(rec)
    per_doc = collections.defaultdict(set)
    path_doc = {}
    for e in edges:
        if e["edge_kind"] in ("classified_under_subject", "associated_with_provision", "classified_under_chapter"):
            per_doc[e["relative_path"]].add((e["edge_kind"], e["target"] or f"UNRESOLVED:{e.get('unresolved_number')}"))
    recovered = 0
    for root_key, ms in members.items():
        if len(ms) < 2:
            continue
        gid = "G-" + sha(json.dumps(sorted(m["relative_path"] for m in ms), ensure_ascii=False).encode())[:20]
        union_set = set().union(*(per_doc[m["relative_path"]] for m in ms))
        kinds = collections.Counter()
        for m in ms:
            missing = union_set - per_doc[m["relative_path"]]
            recovered += len(missing)
            for k, _ in missing:
                kinds[k] += 1
        groups[gid] = {"group_id": gid, "members": [{"relative_path": m["relative_path"], "sha256": m["sha256"],
                                                     "extension": m["extension"]} for m in ms],
                       "identity_basis": sorted({"EXACT_BINARY" if len({m['sha256'] for m in ms}) < len(ms) else None,
                                                 "RENDITION_OR_TEXT_IDENTITY" if len({m['sha256'] for m in ms}) > 1 else None} - {None}),
                       "union_associations": sorted([list(x) for x in union_set]),
                       "associations_recovered_for_members": dict(kinds)}
    stats = {"degenerate_text_identities_not_used": len(degenerate),
             "copies_touched_by_degenerate_identities": len({r["relative_path"] for h in degenerate for r in by_hash[h]})}
    return dirs, files, folders, nodes, edges, recs, groups, recovered, stats


def d_path(parts):
    return "/".join(parts)


def folder_status(s: dict) -> str:
    if s["kind"] in ("CONTAINER", "TOOL_ARTEFACT", "INSTRUMENT"):
        return "PARSED"
    if s["kind"] in ("PROVISION", "CHAPTER"):
        if s.get("instrument") is None:
            return "UNRESOLVED_INSTRUMENT"
        if "UNPARSED_PROVISION_TOKEN" in s["flags"] or s["instrument_basis"] in (
                "SIBLING_LABEL_INFERRED", "SIBLING_LABEL_INFERRED_VIA_CONTEXT_FOLDER", "ANCESTOR_CONTEXT_INFERRED"):
            return "PARSED_WITH_INFERENCE"
        return "PARSED"
    if s.get("embedded_provision_candidate") and not s.get("instrument"):
        return "PARTIAL_EMBEDDED_NUMBER_UNRESOLVED"
    return "PARSED"


def v2_comparison(v2dir: Path, recs: list[dict]) -> dict:
    if not v2dir or not (v2dir / "FILENAME_LEGAL_METADATA.jsonl").is_file():
        return {}
    v2 = {json.loads(l)["relative_path"]: json.loads(l) for l in open(v2dir / "FILENAME_LEGAL_METADATA.jsonl", encoding="utf-8")}
    c = collections.Counter()
    for r in recs:
        o = v2.get(r["relative_path"])
        if o is None:
            c["not_in_v2"] += 1
            continue
        old, new = set(o.get("provisions") or []), set(r["parse"]["provisions"])
        c["v2_files_with_filename_provisions"] += bool(old)
        c["v3_files_with_filename_provisions"] += bool(new)
        c["provisions_added"] += len(new - old)
        c["provisions_dropped"] += len(old - new)
        c["v2_case_name"] += bool(o.get("case_name_candidate"))
        c["v3_parties"] += bool(r["parse"]["parties"])
        c["v2_ambiguity"] += bool(o.get("ambiguity"))
    return dict(c)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--inventory", required=True)
    ap.add_argument("--v2")
    ap.add_argument("--out", required=True)
    ap.add_argument("--report", required=True)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    inv_bytes = Path(a.inventory).read_bytes()
    inventory = [json.loads(x) for x in inv_bytes.decode("utf-8").splitlines() if x.strip()]
    dirs, files, folders, nodes, edges, recs, groups, recovered, rstats = build(Path(a.root), inventory, Path(a.v2) if a.v2 else None)

    # ---- aggregates (committed): counts only
    fst = collections.Counter(r["status"] for r in recs)
    pat = collections.Counter((r["parse"]["pattern"], r["status"]) for r in recs)
    flg = collections.Counter(x for r in recs for x in r["parse"]["flags"])
    ek = collections.Counter((e["edge_kind"], e["basis"], "RESOLVED" if e["target"] else "UNRESOLVED") for e in edges)
    fol_kind = collections.Counter((s["kind"], s["status"]) for s in folders.values())
    ibasis = collections.Counter(s.get("instrument_basis") for s in folders.values() if s["kind"] in ("PROVISION", "CHAPTER"))
    elements = collections.Counter()
    for r in recs:
        p = r["parse"]
        for k in ("provisions", "parties", "judgment_date", "court", "citations", "case_numbers", "curator_note", "year_only"):
            elements[k] += bool(p.get(k))
        elements["embedded_provisions"] += bool(p.get("embedded_provisions"))
        elements["instrument_from_filename"] += bool(p["instrument"])
        elements["contains_personal_identifier_redacted"] += p["contains_personal_identifier"]
    review = []
    for d, s in sorted(folders.items()):
        if s["status"] != "PARSED" or s["flags"]:
            review.append({"folder": d, "kind": s["kind"], "status": s["status"], "instrument": s.get("instrument"),
                           "instrument_basis": s.get("instrument_basis"), "candidates": s.get("instrument_candidates"),
                           "flags": s["flags"], "lexicon": [x["abbreviation"] for x in s["lexicon"]]})
    lexicon_use = collections.Counter(x["abbreviation"] for s in folders.values() for x in s["lexicon"])
    unresolved_files_by_reason = collections.Counter(
        (r["parse"]["pattern"] if r["status"] == "UNRESOLVED" else None) for r in recs if r["status"] == "UNRESOLVED")
    prov_nodes = collections.Counter(n["instrument"] for n in nodes.values() if n["kind"] == "provision")
    docs_with_prov = collections.Counter()
    by_doc = collections.defaultdict(set)
    for e in edges:
        if e["edge_kind"] == "associated_with_provision" and e["target"]:
            by_doc[e["relative_path"]].add(e["target"])
    multi = sum(1 for v in by_doc.values() if len(v) > 1)
    agg = {
        "record_kind": "v3_streamA_nomenclature_completeness", "tool": TOOL,
        "inputs": {"inventory_sha256": sha(inv_bytes), "inventory_records": len(inventory)},
        "folders_examined": len(dirs), "files_examined": len(files),
        "files_matched_to_inventory": sum(r["in_inventory"] for r in recs),
        "file_status": dict(fst), "filename_patterns": {f"{k[0]}|{k[1]}": v for k, v in sorted(pat.items(), key=lambda x: -x[1])},
        "filename_flags": dict(flg), "filename_elements_extracted": dict(elements),
        "unresolved_files_by_pattern": dict(unresolved_files_by_reason),
        "folder_segments": {f"{k[0]}|{k[1]}": v for k, v in sorted(fol_kind.items())},
        "folder_instrument_basis": {str(k): v for k, v in ibasis.items()},
        "folder_lexicon_hits": dict(lexicon_use),
        "nodes": dict(collections.Counter(n["kind"] for n in nodes.values())),
        "provision_nodes_by_instrument": dict(prov_nodes),
        "edges": {f"{k[0]}|{k[1]}|{k[2]}": v for k, v in sorted(ek.items())},
        "documents_with_resolved_provision": len(by_doc), "documents_with_several_provisions": multi,
        "duplicate_rendition_groups": len(groups),
        "duplicate_group_sizes": dict(sorted(collections.Counter(len(g["members"]) for g in groups.values()).items())),
        "groups_by_identity_basis": dict(collections.Counter("+".join(g["identity_basis"]) for g in groups.values())),
        **rstats,
        "copies_in_groups": sum(len(g["members"]) for g in groups.values()),
        "associations_recovered_by_reconciliation": recovered,
        "associations_recovered_by_kind": dict(sum((collections.Counter(g["associations_recovered_for_members"]) for g in groups.values()),
                                                   collections.Counter())),
        "v2_comparison": v2_comparison(Path(a.v2) if a.v2 else None, recs),
        "folders_for_review": len(review),
    }
    out, rep = Path(a.out), Path(a.report)
    staged = {
        out / "FILES.jsonl": "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in recs),
        out / "FOLDERS.jsonl": "".join(json.dumps(s, ensure_ascii=False, sort_keys=True) + "\n" for _, s in sorted(folders.items())),
        out / "NODES.jsonl": "".join(json.dumps(n, ensure_ascii=False, sort_keys=True) + "\n" for _, n in sorted(nodes.items())),
        out / "EDGES.jsonl": "".join(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n" for e in sorted(edges, key=lambda x: x["edge_id"])),
        out / "GROUPS.jsonl": "".join(json.dumps(g, ensure_ascii=False, sort_keys=True) + "\n" for _, g in sorted(groups.items())),
        rep / "NOMENCLATURE_COMPLETENESS.json": json.dumps(agg, indent=1, sort_keys=True, ensure_ascii=False) + "\n",
        rep / "FOLDER_REVIEW_QUEUE.json": json.dumps(review, indent=1, ensure_ascii=False) + "\n",
    }
    if a.check:
        bad = [str(p) for p, t in staged.items() if not p.is_file() or p.read_text(encoding="utf-8") != t]
        print(json.dumps({"check": "OK" if not bad else "DIFFERS", "differs": bad}, indent=1))
        return 0 if not bad else 1
    for p, t in staged.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t, encoding="utf-8")
    sums = "".join(f"{sha(p.read_bytes())}  {p.name}\n" for p in sorted(staged) if p.parent == out)
    (out / "SHA256SUMS").write_text(sums, encoding="utf-8")
    print(json.dumps({k: agg[k] for k in ("folders_examined", "files_examined", "files_matched_to_inventory", "file_status",
                                          "documents_with_resolved_provision", "documents_with_several_provisions",
                                          "duplicate_rendition_groups", "associations_recovered_by_reconciliation",
                                          "folders_for_review", "v2_comparison")}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
