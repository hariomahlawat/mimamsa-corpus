"""Run (or dry-run) the discovery steps of DRY_RUN_PLAN.csv through acquire_r4.Run, one request at a time.

    python -I run_plan.py --root <DATA>/... --config <REPO>/config/sources.yaml --plan ../DRY_RUN_PLAN.csv [--live] [--steps P01,P02]

Rows with purpose robots, discovery or document are executed; document rows are written only after the
discovery answers have been read (separate plan file). Query strings are percent-encoded before sending.
"""
import argparse, csv, json, pathlib, sys
from urllib.parse import urlsplit, urlunsplit, quote

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from acquire_r4 import Run  # noqa: E402


def encode(url: str) -> str:
    p = urlsplit(url)
    q = "&".join("=".join(quote(x, safe=":,()-._") for x in kv.split("=", 1)) for kv in p.query.split("&")) if p.query else ""
    return urlunsplit((p.scheme, p.netloc, p.path, q, ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, type=pathlib.Path)
    ap.add_argument("--config", required=True, type=pathlib.Path)
    ap.add_argument("--plan", required=True, type=pathlib.Path)
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--steps", default="")
    a = ap.parse_args()
    run = Run(a.root, a.config)
    only = set(filter(None, a.steps.split(",")))
    for row in csv.DictReader(a.plan.open(encoding="utf-8")):
        if row["purpose"] not in ("robots", "discovery", "document") or (only and row["step"] not in only):
            continue
        url = encode(row["url"])
        if row["purpose"] == "robots":
            host = urlsplit(url).hostname
            if not a.live:
                print(json.dumps({"step": row["step"], "status": run.check(url) or "WOULD_FETCH", "url": url}))
                continue
            rb = run.robots(host)
            print(json.dumps({"step": row["step"], "robots": rb, "decision": run.robots_decision(f"https://{host}/")}))
            continue
        res = run.get(url, row["targets"], row["purpose"], row["step"], dry=not a.live)
        res.pop("robots", None) if not a.live else None
        print(json.dumps({"step": row["step"], **res}))


if __name__ == "__main__":
    main()
