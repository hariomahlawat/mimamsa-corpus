"""R2-ACQ4: documented re-acquisition from India Code of the 7 core statutes whose corpus raw files are byte-identical
to C5 PROVENANCE_UNDOCUMENTED_COPY registrations (owner decision 2026-12-10, "Approve all three", item (b)).

Every request goes through R2_ACQ/tools/acquire_r2.Run, used UNCHANGED (allow-list, blocked hosts, HTTPS only,
robots.txt with the India Code config exception, >= 2.5 s per host, backoff, 5 tries, config User-Agent, CAPTCHA/login
stop, 150-request cap per store, 200 MB per file, 10 GiB disk floor). This file adds only the target list, the plan,
a 1 GiB store cap and the per-target sequence. Only the 7 bitstream UUIDs named in the committed corpus inventory are
fetched, plus their own bundle/item records.

    python -I run_acq4.py --root <DATA>/v3-fable/acquisition/r2-acq4-2026-12-10 --config <REPO>/config/sources.yaml \
        targets --release <RELEASE> --corpus <DATA>/v3-fable/corpus
    python -I run_acq4.py ... plan | dry | live
"""
import argparse, csv, hashlib, json, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent
FIXES = HERE.parents[1]
AUDIT = HERE.parents[3]
R2_TOOLS = FIXES / "R2_ACQ" / "tools"
sys.path.insert(0, str(R2_TOOLS))
from acquire_r2 import Run  # noqa: E402

INVENTORY = AUDIT / "C10-RECONCILIATION" / "outputs" / "UNIFIED_CORPUS_INVENTORY.csv"
C5_COPIES = AUDIT / "SOURCE-LIBRARY-C5" / "registers" / "source_copy_register.csv"
STORE_CAP = 1024 ** 3
IC = "https://indiacode.gov.in"
API = f"{IC}/server/api/core"
# The 7 corpus doc_ids named by the owner decision (P1 prep record, origin/claude/v3-r2-b3-miml-index c9ec86d0:
# "7 corpus texts whose raw file is byte-identical to a C5 copy registered PROVENANCE_UNDOCUMENTED_COPY").
DOC_IDS = ["act-army-1950", "rules-army-rules-1954", "act-armed-forces-tribunal-2007", "act-armed-forces-tribunal-2007-hi",
           "act-bnss-2023", "act-bsa-2023", "act-the-tribunals-reforms-act-2026"]
BS_RE = re.compile(r"^https://indiacode\.gov\.in/server/api/core/bitstreams/([0-9a-f-]{36})/content$")


def build_targets(release: pathlib.Path, corpus: pathlib.Path):
    """doc_id -> raw sha256 and source_url from the corpus metadata record (<CORPUS>/data/meta/<doc_id>.json); the C10
    inventory row with that sha256 must carry the same source_url (the inventory leaves doc_id empty for the Rules)."""
    inv = {}
    allinv = list(csv.DictReader(INVENTORY.open(encoding="utf-8")))
    for d in DOC_IDS:
        meta = json.loads((corpus / "data" / "meta" / f"{d}.json").read_text(encoding="utf-8"))
        inv[d] = [dict(r, doc_id=d) for r in allinv if r["sha256"] == meta["sha256"] and r["source_url"] == meta["source_url"]]
    c5 = {}
    for r in csv.DictReader(C5_COPIES.open(encoding="utf-8")):
        c5.setdefault(r["sha256"], []).append(r)
    out = []
    for n, d in enumerate(DOC_IDS, 1):
        rows = inv.get(d, [])
        if len(rows) != 1:
            raise SystemExit(f"{d}: {len(rows)} inventory rows")
        r = rows[0]
        m = BS_RE.match(r["source_url"])
        if not m:
            raise SystemExit(f"{d}: source_url is not an India Code bitstream")
        b = (release / "originals" / f"{r['sha256']}.pdf").read_bytes()
        if hashlib.sha256(b).hexdigest() != r["sha256"]:
            raise SystemExit(f"{d}: release copy does not re-hash")
        cc = [x for x in c5.get(r["sha256"], []) if x["copy_evidence_class"].startswith("PROVENANCE_UNDOCUMENTED")]
        if not cc:
            raise SystemExit(f"{d}: raw sha256 is not a C5 PROVENANCE_UNDOCUMENTED copy")
        out.append({"target_no": n, "doc_id": d, "title": r["title"], "corpus_raw_sha256": r["sha256"],
                    "corpus_raw_md5": hashlib.md5(b).hexdigest(), "corpus_raw_bytes": len(b),
                    "corpus_raw_path": r["gh_raw_data_paths"] or r["hf_paths"], "corpus_source_url": r["source_url"],
                    "corpus_retrieved_at": r["retrieved_at"], "bitstream_uuid": m.group(1),
                    "c5_copy_ids": ";".join(x["copy_id"] for x in cc),
                    "c5_copy_evidence_class": ";".join(sorted({x["copy_evidence_class"] for x in cc})),
                    "c5_acquisition_provenance": ";".join(sorted({x["acquisition_provenance"] for x in cc})),
                    "target_source": "C10 UNIFIED_CORPUS_INVENTORY.csv (doc_id, sha256, source_url); SOURCE-LIBRARY-C5 "
                                     "source_copy_register.csv (class); release originals re-hashed"})
    return out


def load_targets():
    return list(csv.DictReader((OUT / "TARGETS_ACQ4.csv").open(encoding="utf-8")))


def urls(t):
    u = t["bitstream_uuid"]
    return [(f"{API}/bitstreams/{u}", "discovery", "bitstream record (name, sizeBytes, checkSum)"),
            (f"{API}/bitstreams/{u}/bundle?embed=item", "discovery", "bundle of the bitstream with its item embedded"),
            (f"{API}/bitstreams/{u}/content", "document", "bitstream content (only if the bundle is ORIGINAL)")]


def plan():
    rows = [["I-00", "robots", "robots", "indiacode.gov.in", f"{IC}/robots.txt (500 seen; config exception; retries count)", 5]]
    for t in load_targets():
        i = int(t["target_no"])
        for k, (u, p, what) in enumerate(urls(t)):
            rows.append([f"I-{i:02d}{'abc'[k]}", t["doc_id"], p, "indiacode.gov.in", f"{u}  [{what}]", 1])
        rows.append([f"I-{i:02d}d", t["doc_id"], "discovery", "indiacode.gov.in",
                     f"{API}/bundles/<uuid>/item (only if the item was not embedded in I-{i:02d}b)", 1])
    with (OUT / "PLAN_INDIACODE.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["step", "target", "purpose", "host", "url", "max_requests"]); w.writerows(rows)
    counts = {"indiacode.gov.in": sum(r[5] for r in rows), "other hosts": 0}
    counts["total_max"] = counts["indiacode.gov.in"]
    counts["expected_bytes_documents_approx"] = sum(int(t["corpus_raw_bytes"]) for t in load_targets())
    counts["store_cap_bytes"] = STORE_CAP
    counts["request_cap_per_store (acquire_r2.MAX_REQUESTS)"] = 150
    counts["reuse_statement"] = "no new request: India Code statement as observed by R2-ACQ3 on the same day (REUSE_ACQ3.csv)"
    (OUT / "PLAN_COUNTS.json").write_text(json.dumps(counts, indent=1), encoding="utf-8")
    print(json.dumps(counts, indent=1))


def dry(root, config):
    r = Run(root, config)
    res = []
    for t in load_targets():
        for u, p, _ in urls(t):
            res.append({"target": t["doc_id"], "url": u, "status": r.get(u, t["doc_id"], p, "dry run", dry=True)["status"]})
    for u in ("https://backend.indiacode.gov.in/server/api/core/bitstreams/x/content", "http://indiacode.gov.in/",
              "https://indiankanoon.org/", "https://www.scconline.com/"):
        res.append({"target": "negative", "url": u, "status": r.get(u, "negative", "discovery", "dry run", dry=True)["status"]})
    with (OUT / "DRY_RUN.jsonl").open("w", encoding="utf-8") as f:
        for x in res:
            f.write(json.dumps(x, sort_keys=True) + "\n")
    print(json.dumps({s: sum(1 for x in res if x["status"] == s) for s in sorted({x["status"] for x in res})}))


def live(root, config):
    r = Run(root, config)
    out = []

    def emit(step, res, **kw):
        res = dict(res); res.pop("robots", None)
        out.append({"step": step, **res, **kw}); print(json.dumps(out[-1])[:600], flush=True)
        if res["status"].startswith(("STOP", "REFUSED", "REDIRECT_REFUSED", "ROBOTS")):
            raise SystemExit(f"STOP at {step}: {res['status']}")
        return res

    def body(res):
        return (root / res["saved"].replace("<DATA>/", "")).read_bytes()

    try:
        for t in load_targets():
            if sum(p.stat().st_size for p in root.rglob("*") if p.is_file()) > STORE_CAP:
                raise SystemExit("STOP: store exceeds 1 GiB")
            i = int(t["target_no"])
            (u1, _, _), (u2, _, _), (u3, _, _) = urls(t)
            a = emit(f"I-{i:02d}a", r.get(u1, t["doc_id"], "discovery", f"I-{i:02d}a bitstream record", accept="application/json"))
            if a["status"] == "HTTP_200":
                js = json.loads(body(a))
                out[-1]["bitstream"] = {"uuid": js.get("uuid"), "name": js.get("name"), "sizeBytes": js.get("sizeBytes"),
                                        "checkSum": js.get("checkSum"), "bundleName": js.get("bundleName")}
            b = emit(f"I-{i:02d}b", r.get(u2, t["doc_id"], "discovery", f"I-{i:02d}b bundle with item", accept="application/json"))
            bundle = item = None
            if b["status"] == "HTTP_200":
                js = json.loads(body(b))
                bundle = {"uuid": js.get("uuid"), "name": js.get("name")}
                item = (js.get("_embedded") or {}).get("item")
                if not item:
                    href = ((js.get("_links") or {}).get("item") or {}).get("href", "")
                    if href.startswith(f"{API}/bundles/") and href.endswith("/item"):
                        d = emit(f"I-{i:02d}d", r.get(href, t["doc_id"], "discovery", f"I-{i:02d}d item of the bundle", accept="application/json"))
                        item = json.loads(body(d)) if d["status"] == "HTTP_200" else None
            md = (item or {}).get("metadata", {})
            out[-1]["bundle"] = bundle
            out[-1]["item"] = {"uuid": (item or {}).get("uuid"), "handle": (item or {}).get("handle"),
                               **{k: [v.get("value") for v in vs][:3] for k, vs in md.items()
                                  if k.startswith(("dc.title", "dc.rights", "dc.date.issued", "dc.identifier.actno",
                                                   "dc.identifier.act_id", "dc.type", "dc.publisher"))}}
            if not bundle or bundle["name"] != "ORIGINAL":
                out.append({"step": f"I-{i:02d}c", "target": t["doc_id"], "status": "NOT_SENT_BITSTREAM_NOT_IN_AN_ORIGINAL_BUNDLE"})
                continue
            c = emit(f"I-{i:02d}c", r.get(u3, t["doc_id"], "document", f"I-{i:02d}c bitstream content", accept="application/pdf", follow=True))
            out[-1]["equals_corpus_raw"] = c.get("sha256") == t["corpus_raw_sha256"]
    finally:
        p = OUT / "RUN_INDIACODE.jsonl"
        prev = p.read_text(encoding="utf-8") if p.exists() else ""
        with p.open("w", encoding="utf-8") as f:
            f.write(prev)
            for x in out:
                f.write(json.dumps(x, sort_keys=True) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, type=pathlib.Path)
    ap.add_argument("--config", required=True, type=pathlib.Path)
    ap.add_argument("cmd", choices=["targets", "plan", "dry", "live"])
    ap.add_argument("--release", type=pathlib.Path)
    ap.add_argument("--corpus", type=pathlib.Path)
    a = ap.parse_args()
    if a.cmd == "targets":
        t = build_targets(a.release, a.corpus)
        with (OUT / "TARGETS_ACQ4.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(t[0])); w.writeheader(); w.writerows(t)
        print(len(t), "targets")
    elif a.cmd == "plan":
        plan()
    elif a.cmd == "dry":
        dry(a.root, a.config)
    else:
        live(a.root, a.config)


if __name__ == "__main__":
    main()
