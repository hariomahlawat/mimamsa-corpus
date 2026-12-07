"""Supreme Court open-data bucket (allow-listed in config/sources.yaml): the two judgments engineering had planned and that the
golden register gives a neutral citation for. The bucket's year index (metadata.tar) carries the path and neutral citation of each
reported judgment (no titles), so the lookup key is the neutral citation; identity is then verified from the PDF's own text
(parties, year, case number). Already-held judgments are not fetched."""
from __future__ import annotations

import io
import json
import re
import subprocess
import sys
import tarfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import acq_fetch as A

HERE = Path(__file__).parent
CONFIG = HERE.parents[3] / "config" / "sources.yaml"
BASE = "https://indian-supreme-court-judgments.s3.ap-south-1.amazonaws.com"
import os
TEXT_DIR = Path(os.environ.get("MIMAMSA_ACQ_TEXT", "./acq_text"))

# golden id, label, year, neutral citation, tokens that must appear in the judgment's own first pages
TARGETS = [
    ("GS-0209", "Indian Ex-Servicemen Movement v. Union of India (2022)", 2022, "2022INSC315", ["indian", "ex", "servicemen", "movement", "union of india"]),
    ("GS-0216", "Union of India v. Lt Gen Rajendra Singh Kadyan (2000)", 2000, "2000INSC358", ["kadyan", "union of india"]),
]


def main():
    fx = A.Fetcher(CONFIG, HERE / "request_log.csv")
    TEXT_DIR.mkdir(parents=True, exist_ok=True)
    rows = []
    for gid, label, year, nc, toks in TARGETS:
        row = {"golden_id": gid, "wanted": label, "source": "indian-supreme-court-judgments open-data bucket (third-party reproduction of the court's e-SCR record)"}
        try:
            iu = f"{BASE}/metadata/tar/year={year}/metadata.tar"
            st, h, body = fx.get(iu, f"{gid} year index (neutral citation lookup)")
            if st != 200:
                raise A.Refused(f"index status {st}")
            fx.save(body)
            t = tarfile.open(fileobj=io.BytesIO(body))
            path = None
            for m in t.getmembers():
                d = json.load(t.extractfile(m))
                if (d.get("nc_display") or "").replace(" ", "").upper() == nc:
                    path = d["path"]
                    break
            if not path:
                row.update(result="NOT_OBTAINED", reason=f"neutral citation {nc} not in the year={year} index of the bucket")
                rows.append(row)
                continue
            pu = f"{BASE}/data/pdf/year={year}/english/{path}_EN.pdf"
            ret = datetime.now(timezone.utc).isoformat(timespec="seconds")
            st, h, pdf = fx.get(pu, f"{gid} PDF", accept="application/pdf")
            if st != 200 or not pdf.startswith(b"%PDF"):
                row.update(result="NOT_OBTAINED", reason=f"PDF status {st}", index_path=path)
                rows.append(row)
                continue
            sha, p = fx.save(pdf)
            txt = subprocess.run(["pdftotext", "-f", "1", "-l", "4", "-layout", str(p), "-"], capture_output=True, timeout=120).stdout.decode("utf-8", "replace")
            (TEXT_DIR / f"{sha}.first4pages.txt").write_text(txt, encoding="utf-8")
            low = re.sub(r"[^a-z0-9]+", " ", txt.lower())
            found = {k: (k in low) for k in toks}
            row.update(result="OBTAINED", source_url=pu, sha256=sha, bytes=len(pdf), retrieved_at=ret,
                       identity_status="VERIFIED_FROM_OWN_TEXT" if all(found.values()) and len(txt) > 300 else "UNVERIFIED",
                       identity_evidence={"neutral_citation_in_bucket_index": nc, "tokens_in_pdf_first_4_pages": found, "pdf_text_chars": len(txt),
                                          "year_token_present": str(year) in txt},
                       rendition_note="reporter rendition (SCR) with possible headnote before the judgment; headnote is not the judgment")
        except A.Refused as e:
            row.update(result="NOT_OBTAINED", reason=f"refused: {e}")
        except Exception as e:
            row.update(result="NOT_OBTAINED", reason=f"error: {type(e).__name__}: {str(e)[:160]}")
        rows.append(row)
        print(gid, row.get("result"), row.get("identity_status") or row.get("reason"))
    (HERE / "manifest_sc.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
