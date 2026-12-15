"""Print the result rows of a stored egazette search page (read-only): subject, category, part/section, issue
date, publish date, Gazette ID; or the page's alert message when there are none.

    python -I egazette_rows.py <page.html> [--json]
"""
import html, json, re, sys, pathlib


def rows(page: str):
    m = re.search(r'<table[^>]*id="gvGazetteList".*?</table>', page, re.S)
    out = []
    if m:
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", m.group(0), re.S)[1:]:
            cells = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
                     for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
            if len(cells) >= 9:
                out.append({"sno": cells[0], "ministry": cells[1], "department": cells[2], "office": cells[3],
                            "subject": cells[4][:300], "category": cells[5], "part_section": cells[6],
                            "issue_date": cells[7], "publish_date": cells[8],
                            "gazette_id": cells[9] if len(cells) > 9 else ""})
    alert = re.findall(r"alert\('([^']*)'\)", page)
    return out, alert


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    r, al = rows(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8", errors="replace"))
    print(json.dumps({"rows": r, "alerts": al}, indent=1))
