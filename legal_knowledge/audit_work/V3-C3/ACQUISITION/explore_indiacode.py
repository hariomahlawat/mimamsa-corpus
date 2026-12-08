"""Exploratory India Code title searches (all collections) to locate records for items not found in the ACT collection."""
import sys, json, urllib.parse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import acq_fetch as A
HERE = Path(__file__).parent
fx = A.Fetcher(HERE.parents[3] / "config" / "sources.yaml", HERE / "request_log.csv")
QUERIES = [("GS-0070", "Indian Army Act"), ("GS-0071", "Indian Air Force Act"), ("GS-0072", "Navy Discipline Act"),
           ("GS-0074", "Code of Criminal Procedure 1898"), ("GS-0038", "Constitution of India"), ("GS-0011", "Air Force Rules"),
           ("GS-0006", "Criminal Courts and Court-Martial Adjustment of Jurisdiction Rules"), ("GS-0009", "Territorial Army Rules"),
           ("GS-0021", "Inter-Services Organisations Rules"), ("GS-0015", "Navy Discipline and Miscellaneous Provisions Regulations"),
           ("GS-0052", "Pension Regulations"), ("ROUTEA-5", "Air Force and Army Laws (Amendment) Act, 1975")]
out = {}
for gid, q in QUERIES:
    try:
        st, h, b = fx.get("https://indiacode.gov.in/server/api/discover/search/objects?query=" + urllib.parse.quote(f'dc.title:"{q}"') + "&size=15", f"{gid} exploratory title search")
        objs = json.loads(b)["_embedded"]["searchResult"].get("_embedded", {}).get("objects", [])
        rows = []
        for o in objs:
            i = o["_embedded"]["indexableObject"]; m = i.get("metadata", {})
            g = lambda k: (m.get(k) or [{}])[0].get("value")
            rows.append({"uuid": i["uuid"], "name": i.get("name"), "collection": g("dc.identifier.collection"), "state": g("dc.identifier.state_name"), "year": g("dc.date.act_year") or g("dc.date.rule_year") or g("dc.date.regulation_year"), "repealed": g("dc.identifier.repealed")})
        out[gid] = {"query": q, "results": rows}
        print(gid, q, len(rows))
        for r in rows: print("   ", r)
    except Exception as e:
        out[gid] = {"query": q, "error": str(e)[:120]}
        print(gid, "ERR", e)
(HERE / "explore_indiacode_results.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
