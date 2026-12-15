"""C2 step 06: open the official PDF behind one egazette search-result row, exactly as a browser would.

    python -I egazette_download.py --root <DATA>/... --config <REPO>/config/sources.yaml \
        --page <stored result page.html> --action-url <the page's own URL> --row 1 --target <id>

1. POST the result page back with the row's own download image button (gvGazetteList$ctlNN$imgbtndownload);
2. GET ViewPDF.aspx (the page the button opens), with the session cookie and Referer;
3. GET the WriteReadData PDF that ViewPDF.aspx frames (relative src resolved against egazette.gov.in).
Every request goes through acquire_r2.Run (allow-list, robots, rate limit, logging, CAPTCHA stop).
"""
import argparse, json, pathlib, re, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from acquire_r2 import Run  # noqa: E402


def form_from(page: pathlib.Path, row: int) -> dict:
    out = subprocess.run([sys.executable, "-I", str(HERE / "aspnet_form.py"), str(page), "--out", str(page) + ".form.json",
                          "--set", f"gvGazetteList$ctl{row + 1:02d}$imgbtndownload.x=8",
                          "--set", f"gvGazetteList$ctl{row + 1:02d}$imgbtndownload.y=8"], capture_output=True, text=True)
    if out.returncode:
        raise SystemExit(out.stderr or out.stdout)
    p = pathlib.Path(str(page) + ".form.json")
    form = json.loads(p.read_text(encoding="utf-8"))
    p.unlink()
    return form


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, type=pathlib.Path)
    ap.add_argument("--config", required=True, type=pathlib.Path)
    ap.add_argument("--page", required=True, type=pathlib.Path)
    ap.add_argument("--action-url", required=True)
    ap.add_argument("--row", type=int, default=1)
    ap.add_argument("--target", required=True)
    a = ap.parse_args()
    run = Run(a.root, a.config)
    res = {"target": a.target}
    r1 = run.get(a.action_url, a.target, "discovery", f"C2-06 download button, row {a.row}", method="POST",
                 form=form_from(a.page, a.row), follow=True, referer=a.action_url)
    res["download_button"] = r1["status"]
    if r1["status"] != "HTTP_200":
        print(json.dumps(res)); return
    r2 = run.get("https://egazette.gov.in/ViewPDF.aspx", a.target, "discovery", "C2-06 ViewPDF.aspx opened by the download button",
                 follow=True, referer=a.action_url)
    res["viewpdf"] = r2["status"]
    if r2["status"] != "HTTP_200":
        print(json.dumps(res)); return
    html = (a.root / r2["saved"].replace("<DATA>/", "")).read_text(encoding="utf-8", errors="replace")
    m = re.search(r'<iframe src="\.\./(WriteReadData/[^"]+\.pdf)"', html)
    if not m:
        res["pdf"] = "NO_PDF_PATH_IN_VIEWPDF"
        print(json.dumps(res)); return
    url = "https://egazette.gov.in/" + m.group(1)
    r3 = run.get(url, a.target, "document", "C2-06 official PDF named by ViewPDF.aspx", accept="application/pdf",
                 follow=True, referer="https://egazette.gov.in/ViewPDF.aspx")
    res.update(pdf_url=url, pdf=r3["status"], sha256=r3.get("sha256"), md5=r3.get("md5"), bytes=r3.get("bytes"),
               etag=(r3.get("headers") or {}).get("etag"), last_modified=(r3.get("headers") or {}).get("last-modified"),
               requests_so_far=r3.get("requests_so_far"))
    print(json.dumps(res))


if __name__ == "__main__":
    main()
