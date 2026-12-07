"""India Code records located by exploratory search (uuid known): download every ORIGINAL file, hash, verify identity from the
PDF's own first pages. For the route A recovery the sha256 is compared with the sha256 of the copy engineering holds."""
import json, re, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import acq_fetch as A
HERE = Path(__file__).parent
fx = A.Fetcher(HERE.parents[3] / "config" / "sources.yaml", HERE / "request_log.csv")
BASE = "https://indiacode.gov.in/server/api"
import os
TEXT = Path(os.environ.get("MIMAMSA_ACQ_TEXT", "./acq_text")); TEXT.mkdir(parents=True, exist_ok=True)
ITEMS = [
 ("GS-0071", "e2cf41b3-2777-4a30-9401-ddcc49796044", ["indian air force act", "1932"], None),
 ("GS-0072", "1f53dc3f-0325-4ea0-b79b-4f9c42aec5a3", ["navy", "discipline", "1934"], None),
 ("GS-0011", "8468b5a9-eb33-4815-ae15-d408fe155f4f", ["air force rules", "1969"], None),
 ("GS-0038", "d5475e8d-1998-4ac8-8694-82f941074bb7", ["constitution of india", "preamble"], None),
 ("ROUTEA-ACT13-1975", "b76d8b1b-b2aa-423e-bb73-42324b612451", ["air force and army laws", "1975"], "8358d2b3882b2a7407655fe5f0cd469879b2b9d27bf458b129020af17de9b7f4"),
 ("ROUTEA-ACT13-1975", "eff2c36e-1e1a-4b16-8b58-043bcb86e596", ["air force and army laws", "1975"], "8358d2b3882b2a7407655fe5f0cd469879b2b9d27bf458b129020af17de9b7f4"),
 ("ROUTEA-ACT13-1975", "83da9287-1a3e-40d6-8542-9e38de918290", ["air force and army laws", "1975"], "8358d2b3882b2a7407655fe5f0cd469879b2b9d27bf458b129020af17de9b7f4"),
]
rows = []
for gid, uuid, toks, held in ITEMS:
    row = {"golden_id": gid, "record_uuid": uuid, "record_api_url": f"{BASE}/core/items/{uuid}", "files": []}
    try:
        st, h, b = fx.get(f"{BASE}/core/items/{uuid}", f"{gid} record metadata")
        it = json.loads(b); m = it.get("metadata", {})
        row["record_title"] = it.get("name"); row["record_collection"] = (m.get("dc.identifier.collection") or [{}])[0].get("value")
        row["record_page"] = f"https://indiacode.gov.in/handle/{it.get('handle')}" if it.get("handle") else None
        st, h, b = fx.get(f"{BASE}/core/items/{uuid}/bundles?embed=bitstreams&size=20", f"{gid} file list")
        files = []
        for bd in json.loads(b).get("_embedded", {}).get("bundles", []):
            if bd.get("name") == "ORIGINAL":
                for bs in bd.get("_embedded", {}).get("bitstreams", {}).get("_embedded", {}).get("bitstreams", []):
                    files.append((bs["_links"]["content"]["href"], bs.get("name"), bs.get("sizeBytes")))
        for url, name, size in files[:3]:
            ret = datetime.now(timezone.utc).isoformat(timespec="seconds")
            st, h, body = fx.get(url, f"{gid} download", accept="application/pdf")
            f = {"source_url": url, "status": st, "bytes": len(body), "retrieved_at": ret}
            if st == 200 and body.startswith(b"%PDF"):
                sha, p = fx.save(body)
                txt = subprocess.run(["pdftotext", "-f", "1", "-l", "3", "-layout", str(p), "-"], capture_output=True, timeout=120).stdout.decode("utf-8", "replace")
                (TEXT / f"{sha}.first3pages.txt").write_text(txt, encoding="utf-8")
                low = re.sub(r"[^a-z0-9]+", " ", txt.lower())
                f.update(sha256=sha, tokens_in_own_text={t: (t in low) for t in toks}, pdf_text_chars=len(txt),
                         equals_engineering_held_copy=(sha == held) if held else None)
            row["files"].append(f)
    except A.Refused as e:
        row["error"] = f"refused: {e}"
    except Exception as e:
        row["error"] = f"{type(e).__name__}: {str(e)[:150]}"
    rows.append(row); print(gid, uuid[:8], row.get("record_title"), [(f.get("sha256", "")[:10], f.get("bytes"), f.get("equals_engineering_held_copy")) for f in row["files"]], row.get("error"))
(HERE / "manifest_items.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
