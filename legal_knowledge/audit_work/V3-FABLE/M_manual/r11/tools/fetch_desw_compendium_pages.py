"""Polite, resumable fetch of page images from the pensions department's published compendium reader.

Usage: fetch_desw_compendium_pages.py <out_dir> <volume> <first-last>[,<first-last>...]
One request every 2 seconds, declared User-Agent, up to 5 tries with backoff, every request logged.
Raw files are never modified; a page already saved is skipped. Writes manifest.jsonl and requests.log in <out_dir>.
The site's robots.txt answered 403 on 17 December 2026 (no file available); only the listed pages are fetched.
"""
import sys, os, time, json, hashlib, urllib.request, urllib.error, datetime
out, vol, spec = sys.argv[1], int(sys.argv[2]), sys.argv[3]
BASE = "https://desw.gov.in/sites/default/files/VOL-%d_E-BOOK/files/mobile/%d.jpg"
UA = "MimamsaCorpusBot/1.0 (legal research archive; polite crawler)"
pages = []
for part in spec.split(","):
    a, b = part.split("-"); pages += list(range(int(a), int(b) + 1))
raw = os.path.join(out, "raw", "vol%d" % vol); os.makedirs(raw, exist_ok=True)
log = open(os.path.join(out, "requests.log"), "a", encoding="utf-8")
man = open(os.path.join(out, "manifest.jsonl"), "a", encoding="utf-8")
done = failed = skipped = 0
for p in pages:
    dst = os.path.join(raw, "%04d.jpg" % p)
    if os.path.exists(dst): skipped += 1; continue
    url = BASE % (vol, p); ok = False
    for attempt in range(5):
        now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60)
            data = r.read(); status = r.status
        except urllib.error.HTTPError as e: data, status = b"", e.code
        except Exception as e: data, status = b"", "ERR " + type(e).__name__
        log.write("%s\t%s\t%s\t%d\n" % (now, url, status, len(data))); log.flush()
        if status == 200 and data[:2] == b"\xff\xd8":
            tmp = dst + ".part"; open(tmp, "wb").write(data); os.replace(tmp, dst)
            man.write(json.dumps({"volume": vol, "file_page": p, "source_url": url, "retrieved_at": now, "bytes": len(data),
                                  "sha256": hashlib.sha256(data).hexdigest(), "path": "raw/vol%d/%04d.jpg" % (vol, p)}) + "\n"); man.flush()
            ok = True; break
        if status in (403, 404): break
        time.sleep(2 * 2 ** attempt)
    done += ok; failed += (not ok)
    if failed >= 5 and done == 0: print("stopping: source refuses"); break
    time.sleep(2)
print("fetched", done, "skipped", skipped, "failed", failed)
