"""Print a compact summary of stored India Code API answers (search results and bundle listings).

    python -I summarise_discovery.py <answer.json> [<answer.json> ...]
Only metadata is printed (record titles, ids, file names, sizes, checksums, content links); no document text.
"""
import json, re, sys


def g(md, k):
    return " | ".join(v["value"] for v in md.get(k, []))


def main():
    for path in sys.argv[1:]:
        j = json.load(open(path, "rb"))
        print("#####", path.split("/")[-1].split("\\")[-1])
        if "searchResult" in j.get("_embedded", {}):
            sr = j["_embedded"]["searchResult"]
            print("  total:", sr.get("page", {}).get("totalElements"))
            for o in sr["_embedded"]["objects"]:
                it = o["_embedded"]["indexableObject"]
                md = it.get("metadata", {})
                print("  -", it.get("uuid"), "|", g(md, "dc.identifier.collection") or g(md, "dc.type"), "|", g(md, "dc.title")[:110],
                      "| yr", g(md, "dc.date.act_year") or g(md, "dc.date.issued")[:10], "| no", g(md, "dc.identifier.act_number"),
                      "| act_id", g(md, "dc.identifier.act_id")[:45], "| act_name", g(md, "dc.identifier.act_name")[:60],
                      "| notif", g(md, "dc.identifier.notification_no")[:40], "| sec", g(md, "dc.identifier.section_number"),
                      "| repealed", g(md, "dc.identifier.repealed"))
                fn = re.sub(r"<[^>]+>", "", g(md, "dc.identifier.section_footnote"))
                if fn:
                    print("      footnote:", fn[:800])
        elif "bundles" in j.get("_embedded", {}):
            for b in j["_embedded"]["bundles"]:
                for bs in b.get("_embedded", {}).get("bitstreams", {}).get("_embedded", {}).get("bitstreams", []):
                    ck = bs.get("checkSum", {})
                    print("  -", b.get("name"), "|", bs.get("name"), "|", bs.get("sizeBytes"), "|", ck.get("checkSumAlgorithm"), ck.get("value"),
                          "|", bs["_links"]["content"]["href"])
        else:
            print("  (unrecognised answer)", list(j.keys())[:10])


if __name__ == "__main__":
    main()
