"""Build the form body for an ordinary ASP.NET post-back from a stored page (read-only on the page).

    python -I aspnet_form.py <page.html> --out <form.json> [--target EVENTTARGET] [--set name=value ...]
                             [--button name=value] [--list]

Copies the page's own hidden fields (__VIEWSTATE, __EVENTVALIDATION, ...) and the current values of its text
inputs and selects, then applies --target / --set / --button. --list prints the form's controls (inputs,
selects with their options, post-back links) so the operator can pick the public search control. Nothing here
reads or fills a CAPTCHA, a password or a login control: the tool refuses if the page has one.
"""
import argparse, html, json, pathlib, re, sys

CAPTCHA = re.compile(r"captcha|txtPassword|type=[\"']password", re.I)


def attrs(tag: str) -> dict:
    return {k.lower(): html.unescape(v) for k, v in re.findall(r'([\w:-]+)\s*=\s*"([^"]*)"', tag)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("page", type=pathlib.Path)
    ap.add_argument("--out", type=pathlib.Path)
    ap.add_argument("--target", default="")
    ap.add_argument("--argument", default="")
    ap.add_argument("--set", action="append", default=[])
    ap.add_argument("--button", default="")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    page = a.page.read_text(encoding="utf-8", errors="replace")
    form = {}
    for tag in re.findall(r"<input\b[^>]*>", page, re.I):
        at = attrs(tag)
        t = at.get("type", "text").lower()
        if "name" not in at:
            continue
        if a.list:
            print("input", t, at["name"], repr(at.get("value", ""))[:80])
        if t in ("hidden", "text"):
            form[at["name"]] = at.get("value", "")
    for m in re.finditer(r"<select\b([^>]*)>(.*?)</select>", page, re.I | re.S):
        at = attrs(m.group(1))
        opts = re.findall(r"<option\b([^>]*)>(.*?)</option>", m.group(2), re.I | re.S)
        sel = [attrs(o)["value"] for o, _ in opts if "selected" in o.lower() and "value" in attrs(o)]
        if a.list:
            print("select", at.get("name"), [(attrs(o).get("value"), re.sub(r"\s+", " ", txt).strip()) for o, txt in opts][:40])
        if "name" in at:
            form[at["name"]] = sel[0] if sel else (attrs(opts[0][0]).get("value", "") if opts else "")
    if a.list:
        for t in sorted(set(re.findall(r"__doPostBack\(&#39;([^&]+)&#39;", page))):
            print("postback", t)
        print("captcha_or_login_control_present", bool(CAPTCHA.search(page)))
        return
    if CAPTCHA.search(page):
        raise SystemExit("REFUSED: page has a CAPTCHA or login control; stop this source")
    form["__EVENTTARGET"] = a.target
    form["__EVENTARGUMENT"] = a.argument
    for kv in a.set:
        k, v = kv.split("=", 1)
        form[k] = v
    if a.button:
        k, v = a.button.split("=", 1)
        form[k] = v
    a.out.write_text(json.dumps(form), encoding="utf-8")
    print(json.dumps({k: (v if len(v) < 60 else f"<{len(v)} chars>") for k, v in form.items()}))


if __name__ == "__main__":
    main()
