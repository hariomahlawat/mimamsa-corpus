"""R2-ACQ2: targeted acquisition of the remaining 1958-1972 Army Rules Gazettes (owner decision 2026-12-10:
"Approve targeted acquisition of the remaining 1958-1972 public Gazette instruments under existing acquisition
and provenance controls").

Every request goes through R2_ACQ/tools/acquire_r2.Run, used UNCHANGED (allow-list, blocked hosts, HTTPS only,
robots.txt, >= 2.5 s per host, backoff, 5 tries, config User-Agent, egazette TLS pins, CAPTCHA/login stop,
150-request cap per store, 200 MB per file, 10 GiB disk floor, item-scope rule for archive.org storage nodes).
This file adds only the target list, the plan, a 1 GiB store cap and the egazette session sequence.

    python -I run_acq2.py --root <DATA>/v3-fable/acquisition/r2-acq2-2026-12-10 --config <REPO>/config/sources.yaml targets
    python -I run_acq2.py ... plan                      # PLAN_ARCHIVE.csv, PLAN_EGAZETTE.csv, PLAN_COUNTS.json
    python -I run_acq2.py ... dry                       # no network: DRY_RUN.jsonl
    python -I run_acq2.py ... live --part archive       # RUN_ARCHIVE.jsonl
    python -I run_acq2.py ... live --part egazette      # RUN_EGAZETTE.jsonl
"""
import argparse, csv, datetime, json, pathlib, re, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent
FIXES = HERE.parents[1]
AUDIT = HERE.parents[3]
R2_TOOLS = FIXES / "R2_ACQ" / "tools"
sys.path.insert(0, str(R2_TOOLS))
from acquire_r2 import Run, load_scopes  # noqa: E402

C13_NODES = AUDIT / "C13-A7-ACQUISITION" / "allowlist" / "ARCHIVE_ITEM_NODES.csv"
C13_TARGETS = AUDIT / "C13-A7-ACQUISITION" / "acquisition" / "TARGETS_C13.csv"
C9_RECON = AUDIT / "C9-LEGAL-EVIDENCE" / "STATUTORY" / "acquisition_reconciliation.csv"
R2_RESULTS = FIXES / "R2_ACQ" / "C1C2_RESULTS.csv"
YEARS = range(1958, 1973)
STORE_CAP = 1024 ** 3          # stop if the store would exceed 1 GiB
EG = "https://egazette.gov.in"
MON = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def egdate(iso):
    y, m, d = iso.split("-")
    return f"{d}-{MON[int(m) - 1]}-{y}"


def build_targets():
    """Every 1958-1972 Gazette of India item that C13 pinned for the Army Rules chain (C13-G2-acq03-*), that C9
    records as NOT_HELD and that R2-ACQ did not obtain. Returns (targets, owner_candidates)."""
    nodes = {r["identifier"]: r for r in csv.DictReader(C13_NODES.open(encoding="utf-8"))}
    c13 = list(csv.DictReader(C13_TARGETS.open(encoding="utf-8")))
    c9 = list(csv.DictReader(C9_RECON.open(encoding="utf-8")))
    got = {r["target_id"] for r in csv.DictReader(R2_RESULTS.open(encoding="utf-8")) if r["outcome"] == "OBTAINED"}
    out = []
    for r in c13:
        m = re.search(r"archive\.org/download/(in\.gazette\.central\.w\.(\d{4})-(\d\d)-(\d\d)\.(\d+))/(\d+\.pdf)$", r["fallback_url"])
        if not m or int(m.group(2)) not in YEARS or not r["target_id"].startswith("C13-G2-acq03-"):
            continue
        ident, fn = m.group(1), m.group(6)
        if ident in got:
            continue
        c9r = [x for x in c9 if ident in x["url"]]
        held = sorted({x["held_state"] for x in c9r})
        if held != ["NOT_HELD"]:
            raise SystemExit(f"{ident}: C9 held_state {held}; not a NOT_HELD target")
        n = nodes[ident]
        if n["file"] != fn or n["file_md5"] != r["expected_md5"] or int(n["file_size"]) != int(r["expected_bytes"]):
            raise SystemExit(f"{ident}: C13 pins disagree")
        out.append({"identifier": ident, "file": fn, "md5": n["file_md5"], "size": int(n["file_size"]),
                    "issue_date": f"{m.group(2)}-{m.group(3)}-{m.group(4)}", "numeric_id": m.group(5),
                    "c13_target_id": r["target_id"], "c13_description": r["description"].replace("PR #23 archive_acq03: ", ""),
                    "c9_rows": ";".join(x["acq_row_id"] for x in c9r), "c9_instrument_id": ";".join(x["instrument_id"] for x in c9r),
                    "c9_held_state": "NOT_HELD",
                    "identifier_source": "C13-A7-ACQUISITION/acquisition/TARGETS_C13.csv + allowlist/ARCHIVE_ITEM_NODES.csv; "
                                         "C9-LEGAL-EVIDENCE/STATUTORY/acquisition_reconciliation.csv; R2_ACQ_RECORD.md (remaining list)"})
    out.sort(key=lambda x: x["identifier"])
    # Committed 1958-1972 Army Rules / Army Act rows that are NOT_HELD but have no pinned public locator.
    cands = []
    for x in c9:
        yrs = [int(y) for y in re.findall(r"\b(19[5-7]\d)\b", x["required_document"] + " " + x["url"])]
        if (x["held_state"] == "NOT_HELD" and any(y in YEARS for y in yrs) and "archive.org/download" not in x["url"]
                and x["instrument_id"].startswith(("I-AR", "I-AA"))):
            cands.append({"c9_row": x["acq_row_id"], "required_document": x["required_document"],
                          "instrument_id": x["instrument_id"], "reconciliation_state": x["reconciliation_state"],
                          "reason_not_fetched": "no pinned public locator in committed records; finding one would be open-ended "
                                                "discovery outside this package (owner decision needed)"})
    return out, cands


def write_targets():
    t, c = build_targets()
    with (OUT / "TARGETS_ACQ2.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(t[0]))
        w.writeheader(); w.writerows(t)
    with (OUT / "OWNER_CANDIDATES_ACQ2.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(c[0]))
        w.writeheader(); w.writerows(c)
    return t


def load_targets():
    return list(csv.DictReader((OUT / "TARGETS_ACQ2.csv").open(encoding="utf-8")))


def check_config(config, targets):
    sc = load_scopes(config)
    for t in targets:
        s = sc.get((t["identifier"], t["file"]))
        if not s or s["md5"] != t["md5"] or int(s["size"]) != int(t["size"]):
            raise SystemExit(f"config item_scopes does not pin {t['identifier']} as C13 does")


def plan(config):
    targets = load_targets()
    check_config(config, targets)
    pa, pe = [], []
    pa.append(["A-00", "robots", "robots", "archive.org", "https://archive.org/robots.txt", 1])
    for i, t in enumerate(targets, 1):
        pa.append([f"A-{i:02d}a", t["identifier"], "discovery", "archive.org", f"https://archive.org/metadata/{t['identifier']}", 1])
        pa.append([f"A-{i:02d}r", t["identifier"], "robots", "<node named by A-%02da>" % i, "https://<node>/robots.txt (once per node)", 1])
        pa.append([f"A-{i:02d}b", t["identifier"], "document", "<node named by A-%02da>" % i,
                   f"https://<node>/<n>/items/{t['identifier']}/{t['file']}", 1])
    pe += [["E-00", "robots", "robots", "egazette.gov.in", f"{EG}/robots.txt", 1],
           ["E-01", "session", "discovery", "egazette.gov.in", f"{EG}/Default.aspx", 1],
           ["E-02", "session", "discovery", "egazette.gov.in", f"{EG}/Default.aspx (POST sgzt) -> SearchMenu.aspx", 2],
           ["E-03", "session", "discovery", "egazette.gov.in", f"{EG}/SearchMenu.aspx (POST btnCategory) -> SearchCategory.aspx", 2],
           ["E-04", "session", "discovery", "egazette.gov.in", f"{EG}/SearchCategory.aspx (POST category Weekly)", 1]]
    for i, t in enumerate(targets, 1):
        d = egdate(t["issue_date"])
        pe.append([f"E-{i:02d}s", t["identifier"], "discovery", "egazette.gov.in",
                   f"{EG}/SearchCategory.aspx (POST Weekly, Part II-Section 4, {d}; if no row: any part, same date)", 2])
        pe.append([f"E-{i:02d}d", t["identifier"], "discovery", "egazette.gov.in",
                   f"{EG}/SearchCategory.aspx (POST row download button) + {EG}/ViewPDF.aspx; at most 2 rows tried", 4])
        pe.append([f"E-{i:02d}p", t["identifier"], "document", "egazette.gov.in",
                   f"{EG}/WriteReadData/{t['issue_date'][:4]}/<name ending -{t['numeric_id']}.pdf> (only if ViewPDF names that id)", 1])
    cols = ["step", "target", "purpose", "host", "url", "max_requests"]
    for name, rows in (("PLAN_ARCHIVE.csv", pa), ("PLAN_EGAZETTE.csv", pe)):
        with (OUT / name).open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(cols); w.writerows(rows)
    counts = {"archive.org": sum(r[5] for r in pa if r[3] == "archive.org"),
              "storage nodes (named live by the metadata API)": sum(r[5] for r in pa if r[3] != "archive.org"),
              "egazette.gov.in": sum(r[5] for r in pe)}
    counts["total_max"] = sum(counts.values())
    counts["expected_bytes_documents"] = 2 * sum(int(t["size"]) for t in targets)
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
    """No network. Every concrete URL goes through Run.check; node URLs are shown refused until metadata names them."""
    r = Run(root, config)
    res = []
    for t in load_targets():
        for url, purpose in ((f"https://archive.org/metadata/{t['identifier']}", "discovery"),
                             (f"https://ia800000.us.archive.org/0/items/{t['identifier']}/{t['file']}", "document"),
                             (f"{EG}/SearchCategory.aspx", "discovery"), (f"{EG}/ViewPDF.aspx", "discovery"),
                             (f"{EG}/WriteReadData/{t['issue_date'][:4]}/X-{t['numeric_id']}.pdf", "document")):
            x = r.get(url, t["identifier"], purpose, "dry run", dry=True)
            res.append({"target": t["identifier"], "url": url, "status": x["status"]})
    for url in ("https://egazette.nic.in/Default.aspx", "https://indiankanoon.org/", "http://archive.org/metadata/x",
                f"https://ia800000.us.archive.org/0/items/in.gazette.central.w.1978-02-25.48290/48290.pdf"):
        res.append({"target": "negative", "url": url, "status": r.get(url, "negative", "discovery", "dry run", dry=True)["status"]})
    with (OUT / "DRY_RUN.jsonl").open("w", encoding="utf-8") as f:
        for x in res:
            f.write(json.dumps(x, sort_keys=True) + "\n")
    print(json.dumps({s: sum(1 for x in res if x["status"] == s) for s in sorted({x["status"] for x in res})}))


def live_archive(root, config):
    r = Run(root, config)
    out = []

    def emit(x):
        x.pop("robots", None); out.append(x); print(json.dumps(x), flush=True)

    for i, t in enumerate(load_targets(), 1):
        guard(root)
        res = r.get(f"https://archive.org/metadata/{t['identifier']}", t["identifier"], "discovery", f"A-{i:02d}a", accept="application/json")
        emit({"step": f"A-{i:02d}a", **res})
        if res["status"] != "HTTP_200":
            continue
        meta = r.register_archive_metadata(t["identifier"], (root / res["saved"].replace("<DATA>/", "")).read_bytes())
        out[-1]["metadata"] = meta
        live = meta["files"].get(t["file"], {})
        if live.get("md5") != t["md5"] or int(live.get("size") or -1) != int(t["size"]):
            emit({"step": f"A-{i:02d}b", "status": "NOT_SENT_LIVE_METADATA_DIFFERS_FROM_PIN", "live": live}); continue
        if not meta["nodes"] or not meta["dir"]:
            emit({"step": f"A-{i:02d}b", "status": "NOT_SENT_NO_NODE_FROM_METADATA"}); continue
        url = f"https://{meta['nodes'][0]}{meta['dir']}/{t['file']}"
        res = r.get(url, t["identifier"], "document", f"A-{i:02d}b", accept="application/pdf")
        emit({"step": f"A-{i:02d}b", **res, "pin_md5_match": res.get("md5") == t["md5"], "pin_size_match": res.get("bytes") == int(t["size"])})
    with (OUT / "RUN_ARCHIVE.jsonl").open("w", encoding="utf-8") as f:
        for x in out:
            f.write(json.dumps(x, sort_keys=True) + "\n")


# ------------------------------------------------------------------ egazette (public search, ordinary post-backs)
def form(page, out, *args):
    p = subprocess.run([sys.executable, "-I", str(R2_TOOLS / "aspnet_form.py"), str(page), "--out", str(out), *args],
                       capture_output=True, text=True)
    if p.returncode:
        raise SystemExit("STOP egazette: " + (p.stderr or p.stdout).strip()[:300])
    return json.loads(pathlib.Path(out).read_text(encoding="utf-8"))


def rows_of(page):
    sys.path.insert(0, str(R2_TOOLS))
    import egazette_rows
    return egazette_rows.rows(page.read_text(encoding="utf-8", errors="replace"))


def live_egazette(root, config, scratch):
    r = Run(root, config)
    scratch.mkdir(parents=True, exist_ok=True)
    out = []

    def emit(step, res, **kw):
        res = dict(res); res.pop("robots", None)
        out.append({"step": step, **res, **kw}); print(json.dumps(out[-1]), flush=True)
        if res["status"].startswith(("STOP", "REFUSED", "REDIRECT_REFUSED", "ROBOTS")):
            raise SystemExit(f"STOP egazette at {step}: {res['status']}")
        return res

    def page(res):
        return root / res["saved"].replace("<DATA>/", "")

    def fin():
        with (OUT / "RUN_EGAZETTE.jsonl").open("w", encoding="utf-8") as f:
            for x in out:
                f.write(json.dumps(x, sort_keys=True) + "\n")

    try:
        home = emit("E-01", r.get(f"{EG}/Default.aspx", "session", "discovery", "E-01 home page for ASP.NET session"))
        f = form(page(home), scratch / "f.json", "--target", "sgzt")
        menu = emit("E-02", r.get(f"{EG}/Default.aspx", "session", "discovery", "E-02 Search Gazette post-back", method="POST",
                                  form=f, follow=True, referer=f"{EG}/Default.aspx"))
        f = form(page(menu), scratch / "f.json", "--button", "btnCategory=Search by Gazette Category")
        cat = emit("E-03", r.get(f"{EG}/SearchMenu.aspx", "session", "discovery", "E-03 choose Search by Gazette Category",
                                 method="POST", form=f, follow=True, referer=f"{EG}/SearchMenu.aspx"))
        cat_url = cat["url"]
        f = form(page(cat), scratch / "f.json", "--target", "ddlGazetteCategory", "--set", "ddlGazetteCategory=Weekly")
        cur = emit("E-04", r.get(cat_url, "session", "discovery", "E-04 category Weekly (page's own auto post-back)", method="POST",
                                 form=f, referer=cat_url))
        for i, t in enumerate(load_targets(), 1):
            guard(root)
            d = egdate(t["issue_date"])
            found = None
            for part, label in (("24", "Part II-Section 4"), ("Select Part & Section", "any part")):
                f = form(page(cur), scratch / "f.json", "--set", "ddlGazetteCategory=Weekly", "--set", f"ddlPartSection={part}",
                         "--set", f"txtDateFrom={d}", "--set", f"txtDateTo={d}",
                         "--set", "ImgSubmitDetails.x=10", "--set", "ImgSubmitDetails.y=10")
                res = emit(f"E-{i:02d}s", r.get(cat_url, t["identifier"], "discovery", f"E-{i:02d}s Weekly {label} on {d}",
                                                method="POST", form=f, referer=cat_url))
                if res["status"] != "HTTP_200":
                    break
                cur = res
                rws, alerts = rows_of(page(res))
                out[-1]["rows"] = [{k: x[k] for k in ("part_section", "issue_date", "gazette_id")} for x in rws]
                if rws:
                    found = (res, rws)
                    break
            if not found:
                out.append({"step": f"E-{i:02d}", "target": t["identifier"], "status": "NO_RESULT_ROW"}); continue
            res, rws = found
            order = sorted(range(len(rws)), key=lambda k: rws[k]["part_section"] != "Part II-Section 4")[:2]
            for k in order:
                fb = form(page(res), scratch / "f.json", "--set", f"gvGazetteList$ctl{k + 2:02d}$imgbtndownload.x=8",
                          "--set", f"gvGazetteList$ctl{k + 2:02d}$imgbtndownload.y=8")
                b = emit(f"E-{i:02d}d", r.get(cat_url, t["identifier"], "discovery",
                                              f"E-{i:02d}d download button row {k + 1} ({rws[k]['part_section']}, {rws[k]['issue_date']})",
                                              method="POST", form=fb, follow=True, referer=cat_url))
                if b["status"] != "HTTP_200":
                    continue
                v = emit(f"E-{i:02d}v", r.get(f"{EG}/ViewPDF.aspx", t["identifier"], "discovery",
                                              f"E-{i:02d}v ViewPDF.aspx opened by the download button", follow=True, referer=cat_url))
                if v["status"] != "HTTP_200":
                    continue
                m = re.search(r'<iframe src="\.\./(WriteReadData/[^"]+\.pdf)"', page(v).read_text(encoding="utf-8", errors="replace"))
                if not m:
                    out[-1]["pdf_path"] = None; continue
                out[-1]["pdf_path"] = m.group(1)
                if not re.search(rf"[-/]{t['numeric_id']}\.pdf$", m.group(1)):
                    out[-1]["id_check"] = "VIEWPDF_NAMES_OTHER_ID_NOT_FETCHED"; continue
                p = emit(f"E-{i:02d}p", r.get(f"{EG}/{m.group(1)}", t["identifier"], "document",
                                              f"E-{i:02d}p official PDF named by ViewPDF.aspx ({d})", accept="application/pdf",
                                              follow=True, referer=f"{EG}/ViewPDF.aspx"))
                out[-1]["pin_md5_match"] = p.get("md5") == t["md5"]
                break
    finally:
        fin()
        for x in scratch.glob("f.json"):
            x.unlink()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, type=pathlib.Path)
    ap.add_argument("--config", required=True, type=pathlib.Path)
    ap.add_argument("cmd", choices=["targets", "plan", "dry", "live"])
    ap.add_argument("--part", choices=["archive", "egazette"])
    ap.add_argument("--scratch", type=pathlib.Path, help="folder for transient form bodies (egazette)")
    a = ap.parse_args()
    if a.cmd == "targets":
        t = write_targets(); check_config(a.config, t); print(len(t), "targets")
    elif a.cmd == "plan":
        plan(a.config)
    elif a.cmd == "dry":
        dry(a.root, a.config)
    elif a.part == "archive":
        live_archive(a.root, a.config)
    elif a.part == "egazette":
        live_egazette(a.root, a.config, a.scratch or (a.root / "forms_tmp"))


if __name__ == "__main__":
    main()
