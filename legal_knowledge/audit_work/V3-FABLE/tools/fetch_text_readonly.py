"""Read-only fetch of corpus text and section records at a pinned Hugging Face commit.

Uses the credential already saved on the host; prints no credential. Forces IPv4 (the host's IPv6 HTTPS fails).
Writes nothing to the dataset.

  python fetch_text_readonly.py --rev <commit> --out <working folder>
"""
import argparse, socket, json
_orig = socket.getaddrinfo
def _v4(host, port, family=0, *a, **k):
    return _orig(host, port, socket.AF_INET, *a, **k)
socket.getaddrinfo = _v4
from huggingface_hub import snapshot_download

ap = argparse.ArgumentParser()
ap.add_argument("--rev", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--pattern", action="append")
a = ap.parse_args()
p = snapshot_download("hariomahlawat/mimamsa-corpus", repo_type="dataset", revision=a.rev, local_dir=a.out,
                      allow_patterns=a.pattern or ["data/text/*", "data/sections/**", "data/correspondence/*", "data/text_ocr/*"], max_workers=8)
print(json.dumps({"rev": a.rev, "done": True}))
