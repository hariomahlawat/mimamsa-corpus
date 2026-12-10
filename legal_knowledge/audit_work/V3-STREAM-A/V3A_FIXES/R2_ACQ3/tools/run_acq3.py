"""R2-ACQ3: documented re-acquisition of the 10 instruments whose release copies are C5 PROVENANCE_UNDOCUMENTED_COPY
(owner decision 2026-12-10, "Re-acquire and fix", proposal P2 of the gate pre-check classification; owner conditions
of the same day: identity, fidelity, provenance and permitted reuse must each be established, else ON_HOLD).

Every request goes through R2_ACQ/tools/acquire_r2.Run, used UNCHANGED (allow-list, blocked hosts, HTTPS only,
robots.txt, >= 2.5 s per host, backoff, 5 tries, config User-Agent, egazette TLS pins, CAPTCHA/login stop,
150-request cap per store, 200 MB per file, 10 GiB disk floor, item-scope rule for archive.org storage nodes).
R2_ACQ/tools/aspnet_form.py and egazette_rows.py are used unchanged. This file adds only the target list, the plan,
a 1 GiB store cap, the per-target request sequences and the terms/reuse pages.

    python -I run_acq3.py --root <DATA>/v3-fable/acquisition/r2-acq3-2026-12-10 --config <REPO>/config/sources.yaml \
        targets --release <RELEASE>      # TARGETS_ACQ3.csv (release copies re-hashed)
    python -I run_acq3.py ... plan       # PLAN_*.csv, PLAN_COUNTS.json
    python -I run_acq3.py ... dry        # no network: DRY_RUN.jsonl
    python -I run_acq3.py ... live --part indiacode|archive|egazette|terms|egazette-act
"""
import argparse, csv, hashlib, html, json, pathlib, re, subprocess, sys
from urllib.parse import urljoin, urlsplit

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent
FIXES = HERE.parents[1]
AUDIT = HERE.parents[3]
R2_TOOLS = FIXES / "R2_ACQ" / "tools"
sys.path.insert(0, str(R2_TOOLS))
from acquire_r2 import Run, load_scopes  # noqa: E402

ROUTE_A = AUDIT / "V3-STREAM-A" / "P2" / "ROUTE_A_REGISTER.jsonl"
C6_ADD = AUDIT / "C6-01-PROVENANCE" / "addendum" / "authentication_addendum_v1_draft.csv"
SNAP = {"ACQ-02": AUDIT / "ACQ-02" / "archive_org_metadata_snapshot_acq02.json",
        "ACQ-01": AUDIT / "ACQ-01" / "archive_org_metadata_snapshot.json"}
PILOT = AUDIT / "PILOT-01" / "sources" / "statutory-auditor.json"
STORE_CAP = 1024 ** 3
EG = "https://egazette.gov.in"
IC = "https://indiacode.gov.in"
MON = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()

# The 10 release doc_ids named by the owner-approved brief (gate pre-check classification, class A2 / proposal P2).
DOC_IDS = [
    "act-the-army-amendment-act-1992-no-37-of-1992-act-37-of-1992-f1e69a74",
    "notification-army-second-amendment-rules-1961-s-r-o-1-1961",
    "notification-army-amendment-rules-1964-s-r-o-126-1964",
    "notification-army-2nd-amendment-rules-1965-s-r-o-215-1965",
    "notification-army-amendment-rules-1968-ordinal-blank-as-printed-s-r-o-5-1968",
    "notification-army-amendment-rules-1979-s-r-o-188-1979",
    "notification-army-amendment-rules-1982-s-r-o-246-1982",
    "notification-army-amendment-rules-1987-s-r-o-169-1987",
    "notification-army-amendment-rules-1987-s-r-o-302-1987",
    "notification-army-amendment-rules-1989-s-r-o-332-1989",
]
# India Code locator of the release copy of Act 37 of 1992, as committed in PILOT-01 (S-STAT-009).
IC_SOURCE_ID = "S-STAT-009"
PARTS = (("24", "Part II-Section 4"), ("30", "CSL"), ("Select Part & Section", "any part"))
ROW_PREF = ("Part II-Section 4", "CSL")
TERMS_RE = re.compile(r"disclaimer|copyright|terms|polic|about|end-user|agreement|reuse|license", re.I)


def egdate(iso):
    y, m, d = iso.split("-")
    return f"{d}-{MON[int(m) - 1]}-{y}"


def sha_md5(p):
    b = p.read_bytes()
    return hashlib.sha256(b).hexdigest(), hashlib.md5(b).hexdigest(), len(b)


def build_targets(release: pathlib.Path):
    reg = {json.loads(l)["doc_id"]: json.loads(l) for l in ROUTE_A.open(encoding="utf-8")}
    add = {r["sha256"]: r for r in csv.DictReader(C6_ADD.open(encoding="utf-8"))} if C6_ADD.exists() else {}
    snaps = {k: json.loads(p.read_text(encoding="utf-8")) for k, p in SNAP.items()}
    pilot = {x["source_id"]: x for x in json.loads(PILOT.read_text(encoding="utf-8"))}
    out = []
    for n, d in enumerate(DOC_IDS, 1):
        r = reg[d]
        rel = release / "originals" / f"{r['sha256']}.pdf"
        sha, md5, size = sha_md5(rel)
        if sha != r["sha256"]:
            raise SystemExit(f"{d}: release copy does not re-hash")
        row = {"target_no": n, "doc_id": d, "release_sha256": sha, "release_md5": md5, "release_size": size,
               "release_pages": r["pages"], "release_raw_path": r["raw_path"], "preservation_file": r["preservation_path"].rsplit("/", 1)[1]}
        if d.startswith("act-"):
            s = pilot[IC_SOURCE_ID]
            if s["sha256"] != sha:
                raise SystemExit("PILOT-01 S-STAT-009 does not name the release bytes")
            m = re.match(r"(https://indiacode\.gov\.in/server/api/core/bitstreams/([0-9a-f-]{36})/content) \(item ([0-9a-f-]{36})\)", s["locator"])
            row.update({"route": "indiacode", "identifier": "", "file": "", "numeric_id": "", "issue_date": "1992-09-07",
                        "indiacode_item": m.group(3), "indiacode_bitstream": m.group(2), "pin_md5": md5, "pin_size": size,
                        "pin_source": f"PILOT-01/sources/statutory-auditor.json#{IC_SOURCE_ID} (locator; sha256 = release copy)",
                        "description": "The Army (Amendment) Act, 1992 (No. 37 of 1992); India Code text copy (A1992-37.pdf); "
                                       "Gazette of India Extraordinary Pt II s.1 No.59, 07-09-1992 (C9 I-AA-ACT37-1992)",
                        "egazette_fallback": "Extra Ordinary, Part II-Section 1, 07-Sep-1992 (only if India Code is NOT_OBTAINED)"})
        else:
            m = re.search(r"(in\.gazette\.central\.w\.(\d{4}-\d\d-\d\d)\.(\d+))", json.dumps(r) + " " + r["preservation_path"])
            num = r["preservation_path"].rsplit("/", 1)[1].split(".")[0]
            ident = None
            for k, snap in snaps.items():
                for i in snap:
                    if i.endswith("." + num) and i.startswith("in.gazette.central.w."):
                        ident, src, v = i, k, snap[i]
            if not ident:
                raise SystemExit(f"{d}: no archive snapshot for {num}")
            files = v.get("pdf_files") or v.get("files")
            f = [x for x in files if x["name"] == f"{num}.pdf"][0]
            if f["md5"] != md5 or int(f["size"]) != size:
                raise SystemExit(f"{d}: archive pin differs from the release copy")
            desc = add.get(sha, {}).get("document_identity") or ""
            row.update({"route": "egazette+archive", "identifier": ident, "file": f"{num}.pdf", "numeric_id": num,
                        "issue_date": ident.split(".")[4], "indiacode_item": "", "indiacode_bitstream": "",
                        "pin_md5": f["md5"], "pin_size": int(f["size"]),
                        "pin_source": f"{src}/{SNAP[src].name}#{ident}",
                        "description": desc, "egazette_fallback": ""})
        out.append(row)
    return out


def load_targets():
    return list(csv.DictReader((OUT / "TARGETS_ACQ3.csv").open(encoding="utf-8")))


def check_config(config, targets):
    sc = load_scopes(config)
    for t in targets:
        if t["route"] != "egazette+archive":
            continue
        s = sc.get((t["identifier"], t["file"]))
        if not s or s["md5"] != t["pin_md5"] or int(s["size"]) != int(t["pin_size"]):
            raise SystemExit(f"config item_scopes does not pin {t['identifier']} as the target list does")


def plan(config):
    targets = load_targets()
    check_config(config, targets)
    gz = [t for t in targets if t["route"] == "egazette+archive"]
    act = [t for t in targets if t["route"] == "indiacode"][0]
    pi = [["I-00", "robots", "robots", "indiacode.gov.in", f"{IC}/robots.txt (500 seen in R4; config exception robots_5xx=allow; retries count)", 5],
          ["I-01", act["doc_id"], "discovery", "indiacode.gov.in", f"{IC}/server/api/core/items/{act['indiacode_item']}", 1],
          ["I-02", act["doc_id"], "discovery", "indiacode.gov.in", f"{IC}/server/api/core/items/{act['indiacode_item']}/bundles?embed=bitstreams&size=20", 1],
          ["I-03", act["doc_id"], "document", "indiacode.gov.in",
           f"{IC}/server/api/core/bitstreams/{act['indiacode_bitstream']}/content (only if I-02 lists this bitstream in the item)", 1],
          ["I-T1", "terms", "discovery", "indiacode.gov.in", f"{IC}/ (home page; find terms/copyright/policy links)", 1],
          ["I-T2", "terms", "discovery", "indiacode.gov.in", "<up to 2 terms/policy pages linked from I-T1 on indiacode.gov.in; else /info/end-user-agreement>", 2]]
    pa = [["A-00", "robots", "robots", "archive.org", "https://archive.org/robots.txt", 1],
          ["A-T1", "terms", "discovery", "archive.org", "https://archive.org/about/terms.php (redirect within archive.org followed)", 1]]
    for t in gz:
        i = int(t["target_no"])
        pa.append([f"A-{i:02d}a", t["identifier"], "discovery", "archive.org", f"https://archive.org/metadata/{t['identifier']}", 1])
        pa.append([f"A-{i:02d}r", t["identifier"], "robots", f"<node named by A-{i:02d}a>", "https://<node>/robots.txt (once per node)", 1])
        pa.append([f"A-{i:02d}b", t["identifier"], "document", f"<node named by A-{i:02d}a>", f"https://<node>/<n>/items/{t['identifier']}/{t['file']}", 1])
    pe = [["E-00", "robots", "robots", "egazette.gov.in", f"{EG}/robots.txt", 1],
          ["E-01", "session", "discovery", "egazette.gov.in", f"{EG}/Default.aspx", 1],
          ["E-02", "session", "discovery", "egazette.gov.in", f"{EG}/Default.aspx (POST sgzt) -> SearchMenu.aspx", 2],
          ["E-03", "session", "discovery", "egazette.gov.in", f"{EG}/SearchMenu.aspx (POST btnCategory) -> SearchCategory.aspx", 2],
          ["E-04", "session", "discovery", "egazette.gov.in", f"{EG}/SearchCategory.aspx (POST category Weekly)", 1],
          ["E-T1", "terms", "discovery", "egazette.gov.in", f"{EG}/<Disclaimer/About/policy pages linked from E-01> (at most 3)", 3]]
    for t in gz:
        i = int(t["target_no"])
        d = egdate(t["issue_date"])
        pe.append([f"E-{i:02d}s", t["identifier"], "discovery", "egazette.gov.in",
                   f"{EG}/SearchCategory.aspx (POST Weekly, {d}: Part II-Section 4; if no row CSL; if no row any part)", 3])
        pe.append([f"E-{i:02d}d", t["identifier"], "discovery", "egazette.gov.in",
                   f"{EG}/SearchCategory.aspx (POST row download button) + {EG}/ViewPDF.aspx; at most 3 rows tried", 6])
        pe.append([f"E-{i:02d}p", t["identifier"], "document", "egazette.gov.in",
                   f"{EG}/WriteReadData/{t['issue_date'][:4]}/<name ending -{t['numeric_id']}.pdf> (only if ViewPDF names that id)", 1])
    pf = [["EA-01", act["doc_id"], "discovery", "egazette.gov.in", f"{EG}/SearchCategory.aspx (POST category Extra Ordinary)", 1],
          ["EA-02", act["doc_id"], "discovery", "egazette.gov.in", f"{EG}/SearchCategory.aspx (POST Extra Ordinary, Part II-Section 1, 07-Sep-1992)", 1],
          ["EA-03", act["doc_id"], "discovery", "egazette.gov.in", "row download button + ViewPDF.aspx; at most 2 Part II-Section 1 rows", 4],
          ["EA-04", act["doc_id"], "document", "egazette.gov.in", f"{EG}/WriteReadData/1992/<name>.pdf (identity then read from page images)", 1]]
    cols = ["step", "target", "purpose", "host", "url", "max_requests"]
    for name, rows in (("PLAN_INDIACODE.csv", pi), ("PLAN_ARCHIVE.csv", pa), ("PLAN_EGAZETTE.csv", pe),
                       ("PLAN_EGAZETTE_ACT_FALLBACK.csv", pf)):
        with (OUT / name).open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(cols); w.writerows(rows)
    counts = {"indiacode.gov.in": sum(r[5] for r in pi),
              "archive.org": sum(r[5] for r in pa if r[3] == "archive.org"),
              "storage nodes (named live by the metadata API)": sum(r[5] for r in pa if r[3] != "archive.org"),
              "egazette.gov.in": sum(r[5] for r in pe),
              "egazette.gov.in Act 37/1992 fallback (only if India Code NOT_OBTAINED)": sum(r[5] for r in pf)}
    counts["total_max"] = sum(counts.values())
    counts["expected_bytes_documents"] = 2 * sum(int(t["pin_size"]) for t in gz) + int(act["pin_size"])
    counts["store_cap_bytes"] = STORE_CAP
    counts["request_cap_per_store (acquire_r2.MAX_REQUESTS)"] = 150
    (OUT / "PLAN_COUNTS.json").write_text(json.dumps(counts, indent=1), encoding="utf-8")
    print(json.dumps(counts, indent=1))


def store_bytes(root):
    return sum(p.stat().st_size for p in root.rglob("*") if p.is_file())


def guard(root):
    if store_bytes(root) > STORE_CAP:
        raise SystemExit("STOP: store exceeds 1 GiB")


def dry(root, config):
    r = Run(root, config)
    res = []
    for t in load_targets():
        if t["route"] == "indiacode":
            urls = [(f"{IC}/server/api/core/items/{t['indiacode_item']}", "discovery"),
                    (f"{IC}/server/api/core/items/{t['indiacode_item']}/bundles?embed=bitstreams&size=20", "discovery"),
                    (f"{IC}/server/api/core/bitstreams/{t['indiacode_bitstream']}/content", "document"),
                    (f"{EG}/SearchCategory.aspx", "discovery")]
        else:
            urls = [(f"https://archive.org/metadata/{t['identifier']}", "discovery"),
                    (f"https://ia800000.us.archive.org/0/items/{t['identifier']}/{t['file']}", "document"),
                    (f"{EG}/SearchCategory.aspx", "discovery"), (f"{EG}/ViewPDF.aspx", "discovery"),
                    (f"{EG}/WriteReadData/{t['issue_date'][:4]}/X-{t['numeric_id']}.pdf", "document")]
        for url, purpose in urls:
            x = r.get(url, t["doc_id"], purpose, "dry run", dry=True)
            res.append({"target": t["doc_id"], "url": url, "status": x["status"]})
    for url in (f"{IC}/", f"{EG}/Disclaimer.aspx", "https://archive.org/about/terms.php"):
        res.append({"target": "terms", "url": url, "status": r.get(url, "terms", "discovery", "dry run", dry=True)["status"]})
    for url in ("https://egazette.nic.in/Default.aspx", "https://indiankanoon.org/", "http://archive.org/metadata/x",
                "https://backend.indiacode.gov.in/server/api/core/items/x",
                "https://ia800000.us.archive.org/0/items/in.gazette.central.w.1978-02-25.48290/48290.pdf",
                "https://ia800000.us.archive.org/0/items/in.gazette.central.w.1962-01-06.85365/85365_djvu.txt"):
        res.append({"target": "negative", "url": url, "status": r.get(url, "negative", "discovery", "dry run", dry=True)["status"]})
    with (OUT / "DRY_RUN.jsonl").open("w", encoding="utf-8") as f:
        for x in res:
            f.write(json.dumps(x, sort_keys=True) + "\n")
    print(json.dumps({s: sum(1 for x in res if x["status"] == s) for s in sorted({x["status"] for x in res})}))


class Emitter:
    def __init__(self, name):
        self.name, self.out = name, []

    def __call__(self, step, res, stop=True, **kw):
        res = dict(res); res.pop("robots", None)
        self.out.append({"step": step, **res, **kw}); print(json.dumps(self.out[-1]), flush=True)
        if stop and res["status"].startswith(("STOP", "REFUSED", "REDIRECT_REFUSED", "ROBOTS")):
            raise SystemExit(f"STOP at {step}: {res['status']}")
        return res

    def write(self):
        p = OUT / self.name
        prev = p.read_text(encoding="utf-8") if p.exists() else ""
        with p.open("w", encoding="utf-8") as f:
            f.write(prev)
            for x in self.out:
                f.write(json.dumps(x, sort_keys=True) + "\n")


def saved(root, res):
    return root / res["saved"].replace("<DATA>/", "")


def live_indiacode(root, config):
    r = Run(root, config)
    e = Emitter("RUN_INDIACODE.jsonl")
    t = [x for x in load_targets() if x["route"] == "indiacode"][0]
    try:
        it = e("I-01", r.get(f"{IC}/server/api/core/items/{t['indiacode_item']}", t["doc_id"], "discovery", "I-01 item record",
                             accept="application/json"))
        if it["status"] == "HTTP_200":
            md = json.loads(saved(root, it).read_bytes()).get("metadata", {})
            e.out[-1]["item_metadata"] = {k: [v.get("value") for v in vs][:3] for k, vs in md.items()
                                          if k.startswith(("dc.title", "dc.rights", "dc.identifier", "dc.date", "dc.publisher", "dc.type"))}
        b = e("I-02", r.get(f"{IC}/server/api/core/items/{t['indiacode_item']}/bundles?embed=bitstreams&size=20", t["doc_id"],
                            "discovery", "I-02 item bundles and bitstreams", accept="application/json"))
        listed = None
        if b["status"] == "HTTP_200":
            js = json.loads(saved(root, b).read_bytes())
            bs = []
            for bun in js.get("_embedded", {}).get("bundles", []):
                for x in bun.get("_embedded", {}).get("bitstreams", {}).get("_embedded", {}).get("bitstreams", []):
                    bs.append({"bundle": bun.get("name"), "uuid": x.get("uuid"), "name": x.get("name"),
                               "size": x.get("sizeBytes"), "checksum": x.get("checkSum")})
            e.out[-1]["bitstreams"] = bs
            listed = [x for x in bs if x["uuid"] == t["indiacode_bitstream"]]
        if not listed:
            e.out.append({"step": "I-03", "status": "NOT_SENT_BITSTREAM_NOT_LISTED_IN_ITEM"}); return
        c = e("I-03", r.get(f"{IC}/server/api/core/bitstreams/{t['indiacode_bitstream']}/content", t["doc_id"], "document",
                            f"I-03 bitstream {listed[0]['name']}", accept="application/pdf", follow=True))
        e.out[-1]["release_md5_match"] = c.get("md5") == t["pin_md5"]
        e.out[-1]["listed_checksum_match"] = (listed[0].get("checksum") or {}).get("value") == c.get("md5")
    finally:
        e.write()


def live_archive(root, config):
    r = Run(root, config)
    e = Emitter("RUN_ARCHIVE.jsonl")
    try:
        for t in [x for x in load_targets() if x["route"] == "egazette+archive"]:
            guard(root)
            i = int(t["target_no"])
            res = e(f"A-{i:02d}a", r.get(f"https://archive.org/metadata/{t['identifier']}", t["doc_id"], "discovery",
                                         f"A-{i:02d}a", accept="application/json"))
            if res["status"] != "HTTP_200":
                continue
            meta = r.register_archive_metadata(t["identifier"], saved(root, res).read_bytes())
            e.out[-1]["metadata"] = meta
            live = meta["files"].get(t["file"], {})
            if live.get("md5") != t["pin_md5"] or int(live.get("size") or -1) != int(t["pin_size"]):
                e.out.append({"step": f"A-{i:02d}b", "status": "NOT_SENT_LIVE_METADATA_DIFFERS_FROM_PIN", "live": live}); continue
            if not meta["nodes"] or not meta["dir"]:
                e.out.append({"step": f"A-{i:02d}b", "status": "NOT_SENT_NO_NODE_FROM_METADATA"}); continue
            res = e(f"A-{i:02d}b", r.get(f"https://{meta['nodes'][0]}{meta['dir']}/{t['file']}", t["doc_id"], "document",
                                         f"A-{i:02d}b", accept="application/pdf"))
            e.out[-1]["pin_md5_match"] = res.get("md5") == t["pin_md5"]
    finally:
        e.write()


def form(page, out, *args):
    p = subprocess.run([sys.executable, "-I", str(R2_TOOLS / "aspnet_form.py"), str(page), "--out", str(out), *args],
                       capture_output=True, text=True)
    if p.returncode:
        raise SystemExit("STOP egazette: " + (p.stderr or p.stdout).strip()[:300])
    return json.loads(pathlib.Path(out).read_text(encoding="utf-8"))


def rows_of(page):
    import egazette_rows
    return egazette_rows.rows(page.read_text(encoding="utf-8", errors="replace"))


def eg_session(r, e, root, scratch, category="Weekly"):
    home = e("E-01", r.get(f"{EG}/Default.aspx", "session", "discovery", "E-01 home page for ASP.NET session"))
    f = form(saved(root, home), scratch / "f.json", "--target", "sgzt")
    menu = e("E-02", r.get(f"{EG}/Default.aspx", "session", "discovery", "E-02 Search Gazette post-back", method="POST",
                           form=f, follow=True, referer=f"{EG}/Default.aspx"))
    f = form(saved(root, menu), scratch / "f.json", "--button", "btnCategory=Search by Gazette Category")
    cat = e("E-03", r.get(f"{EG}/SearchMenu.aspx", "session", "discovery", "E-03 choose Search by Gazette Category",
                          method="POST", form=f, follow=True, referer=f"{EG}/SearchMenu.aspx"))
    cat_url = cat["url"]
    f = form(saved(root, cat), scratch / "f.json", "--target", "ddlGazetteCategory", "--set", f"ddlGazetteCategory={category}")
    cur = e("E-04", r.get(cat_url, "session", "discovery", f"E-04 category {category} (page's own auto post-back)", method="POST",
                          form=f, referer=cat_url))
    return home, cat_url, cur


def eg_fetch_rows(r, e, root, scratch, t, i, cat_url, res, rws, prefix, max_rows, id_check=True, pref=ROW_PREF):
    order = sorted(range(len(rws)), key=lambda k: (pref.index(rws[k]["part_section"]) if rws[k]["part_section"] in pref else 9))
    if not id_check:
        order = [k for k in order if rws[k]["part_section"] in pref]
    for k in order[:max_rows]:
        fb = form(saved(root, res), scratch / "f.json", "--set", f"gvGazetteList$ctl{k + 2:02d}$imgbtndownload.x=8",
                  "--set", f"gvGazetteList$ctl{k + 2:02d}$imgbtndownload.y=8")
        b = e(f"{prefix}d", r.get(cat_url, t["doc_id"], "discovery",
                                  f"{prefix}d download button row {k + 1} ({rws[k]['part_section']}, {rws[k]['issue_date']})",
                                  method="POST", form=fb, follow=True, referer=cat_url))
        if b["status"] != "HTTP_200":
            continue
        v = e(f"{prefix}v", r.get(f"{EG}/ViewPDF.aspx", t["doc_id"], "discovery", f"{prefix}v ViewPDF.aspx opened by the download button",
                                  follow=True, referer=cat_url))
        if v["status"] != "HTTP_200":
            continue
        m = re.search(r'<iframe src="\.\./(WriteReadData/[^"]+\.pdf)"', saved(root, v).read_text(encoding="utf-8", errors="replace"))
        e.out[-1]["pdf_path"] = m.group(1) if m else None
        if not m:
            continue
        if id_check and not re.search(rf"[-/]{t['numeric_id']}\.pdf$", m.group(1)):
            e.out[-1]["id_check"] = "VIEWPDF_NAMES_OTHER_ID_NOT_FETCHED"; continue
        p = e(f"{prefix}p", r.get(f"{EG}/{m.group(1)}", t["doc_id"], "document", f"{prefix}p official PDF named by ViewPDF.aspx",
                                  accept="application/pdf", follow=True, referer=f"{EG}/ViewPDF.aspx"))
        e.out[-1]["release_md5_match"] = p.get("md5") == t["pin_md5"]
        return True
    return False


def live_egazette(root, config, scratch):
    r = Run(root, config)
    scratch.mkdir(parents=True, exist_ok=True)
    e = Emitter("RUN_EGAZETTE.jsonl")
    try:
        home, cat_url, cur = eg_session(r, e, root, scratch)
        for t in [x for x in load_targets() if x["route"] == "egazette+archive"]:
            guard(root)
            i = int(t["target_no"])
            d = egdate(t["issue_date"])
            found = None
            for part, label in PARTS:
                f = form(saved(root, cur), scratch / "f.json", "--set", "ddlGazetteCategory=Weekly", "--set", f"ddlPartSection={part}",
                         "--set", f"txtDateFrom={d}", "--set", f"txtDateTo={d}",
                         "--set", "ImgSubmitDetails.x=10", "--set", "ImgSubmitDetails.y=10")
                res = e(f"E-{i:02d}s", r.get(cat_url, t["doc_id"], "discovery", f"E-{i:02d}s Weekly {label} on {d}",
                                             method="POST", form=f, referer=cat_url))
                if res["status"] != "HTTP_200":
                    break
                cur = res
                rws, alerts = rows_of(saved(root, res))
                e.out[-1]["rows"] = [{k: x[k] for k in ("part_section", "issue_date", "gazette_id")} for x in rws]
                if rws:
                    found = (res, rws); break
            if not found:
                e.out.append({"step": f"E-{i:02d}", "target": t["doc_id"], "status": "NO_RESULT_ROW"}); continue
            if not eg_fetch_rows(r, e, root, scratch, t, i, cat_url, found[0], found[1], f"E-{i:02d}", 3):
                e.out.append({"step": f"E-{i:02d}", "target": t["doc_id"], "status": "NO_ROW_NAMED_THE_TARGET_ID"})
    finally:
        e.write()
        for x in scratch.glob("f.json"):
            x.unlink()


def live_egazette_act(root, config, scratch):
    """Fallback for Act 37 of 1992, only when the India Code copy was not obtained."""
    r = Run(root, config)
    scratch.mkdir(parents=True, exist_ok=True)
    e = Emitter("RUN_EGAZETTE_ACT.jsonl")
    t = [x for x in load_targets() if x["route"] == "indiacode"][0]
    try:
        home, cat_url, cur = eg_session(r, e, root, scratch, category="Extra Ordinary")
        f = form(saved(root, cur), scratch / "f.json", "--set", "ddlGazetteCategory=Extra Ordinary", "--set", "ddlPartSection=36",
                 "--set", "txtDateFrom=07-Sep-1992", "--set", "txtDateTo=07-Sep-1992",
                 "--set", "ImgSubmitDetails.x=10", "--set", "ImgSubmitDetails.y=10")
        res = e("EA-02", r.get(cat_url, t["doc_id"], "discovery", "EA-02 Extra Ordinary Part II-Section 1 on 07-Sep-1992",
                               method="POST", form=f, referer=cat_url))
        rws, _ = rows_of(saved(root, res))
        e.out[-1]["rows"] = [{k: x[k] for k in ("part_section", "issue_date", "gazette_id", "subject")} for x in rws]
        rws2 = [x for x in rws if x["part_section"] == "Part II-Section 1"]
        if rws2:
            eg_fetch_rows(r, e, root, scratch, t, 0, cat_url, res, rws, "EA-0", 2, id_check=False, pref=("Part II-Section 1",))
    finally:
        e.write()
        for x in scratch.glob("f.json"):
            x.unlink()


def terms_links(page: bytes, base: str, host: str):
    out = []
    for href, txt in re.findall(rb'<a\b[^>]*href="([^"#]+)"[^>]*>(.*?)</a>', page, re.S | re.I):
        h, tx = html.unescape(href.decode("utf-8", "replace")), re.sub(r"<[^>]+>|\s+", " ", txt.decode("utf-8", "replace")).strip()
        if TERMS_RE.search(tx) or TERMS_RE.search(h):
            u = urljoin(base, h)
            if urlsplit(u).hostname == host and urlsplit(u).scheme == "https" and u not in out:
                out.append(u)
    return out


def live_terms(root, config):
    r = Run(root, config)
    e = Emitter("RUN_TERMS.jsonl")
    try:
        # egazette: links from the home page this run already stored (E-01); no new home-page request.
        home = [x for x in (json.loads(l) for l in (OUT / "RUN_EGAZETTE.jsonl").open(encoding="utf-8")) if x["step"] == "E-01"][0]
        links = terms_links(saved(root, home).read_bytes(), f"{EG}/Default.aspx", "egazette.gov.in")
        e.out.append({"step": "E-T0", "status": "LINKS", "links": links})
        pick = [u for u in links if re.search(r"disclaimer|copyright|terms|polic", u, re.I)] + \
               [u for u in links if re.search(r"about", u, re.I)]
        for u in pick[:3]:
            e("E-T1", r.get(u, "terms", "discovery", "E-T1 egazette terms/disclaimer/about page", follow=True), stop=False)
        e("A-T1", r.get("https://archive.org/about/terms.php", "terms", "discovery", "A-T1 archive.org terms", follow=True), stop=False)
        h = e("I-T1", r.get(f"{IC}/", "terms", "discovery", "I-T1 India Code home page (terms links)", follow=True), stop=False)
        links = terms_links(saved(root, h).read_bytes(), f"{IC}/", "indiacode.gov.in") if h["status"] == "HTTP_200" else []
        e.out.append({"step": "I-T1", "status": "LINKS", "links": links})
        pick = [u for u in links if re.search(r"disclaimer|copyright|terms|polic|end-user|agreement", u, re.I)][:2] or [f"{IC}/info/end-user-agreement"]
        for u in pick:
            e("I-T2", r.get(u, "terms", "discovery", "I-T2 India Code terms/policy page", follow=True), stop=False)
    finally:
        e.write()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, type=pathlib.Path)
    ap.add_argument("--config", required=True, type=pathlib.Path)
    ap.add_argument("cmd", choices=["targets", "plan", "dry", "live"])
    ap.add_argument("--part", choices=["indiacode", "archive", "egazette", "egazette-act", "terms"])
    ap.add_argument("--release", type=pathlib.Path)
    ap.add_argument("--scratch", type=pathlib.Path)
    a = ap.parse_args()
    if a.cmd == "targets":
        t = build_targets(a.release)
        with (OUT / "TARGETS_ACQ3.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(t[1])); w.writeheader(); w.writerows(t)
        check_config(a.config, load_targets()); print(len(t), "targets")
    elif a.cmd == "plan":
        plan(a.config)
    elif a.cmd == "dry":
        dry(a.root, a.config)
    elif a.part == "indiacode":
        live_indiacode(a.root, a.config)
    elif a.part == "archive":
        live_archive(a.root, a.config)
    elif a.part == "egazette":
        live_egazette(a.root, a.config, a.scratch or (a.root / "forms_tmp"))
    elif a.part == "egazette-act":
        live_egazette_act(a.root, a.config, a.scratch or (a.root / "forms_tmp"))
    elif a.part == "terms":
        live_terms(a.root, a.config)


if __name__ == "__main__":
    main()
