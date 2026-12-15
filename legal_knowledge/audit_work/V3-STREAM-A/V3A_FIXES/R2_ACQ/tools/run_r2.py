"""Build, dry-run and run the R2-ACQ plans for B4 (India Code re-fetch of the 19 MD5 mismatches) and C1
(item-scoped archive.org Gazette facsimiles). C2 (egazette form post-backs) is driven step by step with
acquire_r2.py because each post-back depends on the page before it.

    python -I run_r2.py --root <DATA>/... --config <REPO>/config/sources.yaml plan          # writes PLAN_*.csv
    python -I run_r2.py --root ... --config ... dry  --part B4|C1                               # no network
    python -I run_r2.py --root ... --config ... live --part B4|C1                               # sends requests
"""
import argparse, csv, json, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent
sys.path.insert(0, str(HERE))
from acquire_r2 import Run, load_scopes  # noqa: E402

FROZEN = HERE.parents[2].parent / "V3-C3" / "RECONCILE" / "C3_FROZEN_METADATA.json"


def b4_targets():
    d = json.loads(FROZEN.read_text(encoding="utf-8"))
    rows = []
    for it in d["items"]:
        if any(c["check"].startswith("U1") and c["result"] == "DISAGREE" for c in it["checks"]):
            url = it["http"]["source_url"]
            bs = url.rstrip("/").split("/")[-2]
            rows.append({"golden_id": it["golden_id"], "content_url": url,
                         "bitstream_url": url.rsplit("/content", 1)[0], "bitstream_uuid": bs,
                         "held_sha256": it["blob"]["sha256"], "held_bytes": it["blob"]["bytes"],
                         "record_uuid": it["source_record"].get("uuid"), "claimed_identity": it["claimed_identity"]})
    return rows


def plan(config):
    b4 = b4_targets()
    assert len(b4) == 19, len(b4)
    with (OUT / "PLAN_B4.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["step", "target", "purpose", "host", "url", "accept"])
        for i, r in enumerate(b4, 1):
            w.writerow([f"B4-{i:02d}a", r["golden_id"], "discovery", "indiacode.gov.in", r["bitstream_url"], "application/json"])
            w.writerow([f"B4-{i:02d}b", r["golden_id"], "document", "indiacode.gov.in", r["content_url"], "application/pdf"])
    with (OUT / "B4_TARGETS.json").open("w", encoding="utf-8") as f:
        json.dump(b4, f, indent=1)
    sc = load_scopes(config)
    with (OUT / "PLAN_C1.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["step", "target", "purpose", "host", "url", "accept"])
        for i, (ident, fn) in enumerate(sc, 1):
            w.writerow([f"C1-{i:02d}a", ident, "discovery", "archive.org", f"https://archive.org/metadata/{ident}", "application/json"])
            w.writerow([f"C1-{i:02d}b", ident, "document", "<node named by C1-%02da>" % i,
                        f"https://<node>/<n>/items/{ident}/{fn}", "application/pdf"])


def run(root, config, part, live):
    r = Run(root, config)
    rows = list(csv.DictReader((OUT / f"PLAN_{part}.csv").open(encoding="utf-8")))
    results = []
    meta = {}
    for row in rows:
        url = row["url"]
        if part == "C1" and row["purpose"] == "document":
            m = meta.get(row["target"])
            if not live:
                results.append({"step": row["step"], "status": "WOULD_FETCH_AFTER_METADATA", "url": url})
                continue
            if not m or not m["nodes"] or not m["dir"]:
                results.append({"step": row["step"], "status": "NOT_SENT_NO_NODE_FROM_METADATA", "meta": m})
                continue
            fn = url.rsplit("/", 1)[1]
            url = f"https://{m['nodes'][0]}{m['dir']}/{fn}"
        res = r.get(url, row["target"], row["purpose"], row["step"], dry=not live, accept=row["accept"] or None)
        res.pop("robots", None)
        if part == "C1" and row["purpose"] == "discovery" and live and res["status"] == "HTTP_200":
            body = (root / res["saved"].replace("<DATA>/", "")).read_bytes()
            meta[row["target"]] = r.register_archive_metadata(row["target"], body)
            res["metadata"] = meta[row["target"]]
        results.append({"step": row["step"], **res})
        print(json.dumps(results[-1]), flush=True)
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, type=pathlib.Path)
    ap.add_argument("--config", required=True, type=pathlib.Path)
    ap.add_argument("cmd", choices=["plan", "dry", "live"])
    ap.add_argument("--part", choices=["B4", "C1"])
    a = ap.parse_args()
    if a.cmd == "plan":
        plan(a.config)
        return
    res = run(a.root, a.config, a.part, a.cmd == "live")
    name = ("DRY_RUN_" if a.cmd == "dry" else "RUN_") + a.part + ".jsonl"
    with (OUT / name).open("w", encoding="utf-8") as f:
        for x in res:
            f.write(json.dumps(x, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
