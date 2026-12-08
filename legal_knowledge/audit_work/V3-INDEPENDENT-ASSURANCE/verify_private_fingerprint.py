"""Run the private-store guard in memory and emit counts only."""

import argparse
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import subprocess
import sys

INTEGRATION = "eb33cf5b10b182f45d416bd882dd459c75c228a4"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--checkout", type=Path, required=True)
    p.add_argument("--store", type=Path, required=True)
    p.add_argument("--public-corpus-data", type=Path, required=True)
    args = p.parse_args()
    root = args.checkout.resolve()
    git = ["git", "-C", str(root)]
    assert subprocess.check_output(git + ["rev-parse", "HEAD"], text=True).strip() == INTEGRATION
    assert not subprocess.check_output(git + ["status", "--porcelain", "--untracked-files=no"])
    sys.path.insert(0, str(root / "tools" / "legal_audit"))
    import miml_leak_guard as guard

    store = guard.miml_store.PrivateTextStore(args.store)
    verification = store.verify_all()
    renditions = store.renditions()
    assert not verification["objects_bad"]
    sources = [f for name in ("sections", "text", "text_ocr")
               for f in guard.iter_dir(args.public_corpus_data / name)]
    key = os.urandom(32)
    fingerprints = guard.build_fingerprints(
        (store.read_text(rid, role="ADMIN", purpose="LOCAL_BUILD")
         for rid, rec in renditions.items() if rec["derived_sha256"]),
        (body for f in sources if (body := guard._read_text(f))),
        key=key,
    )
    paths = guard.tracked_files(root)
    findings = guard.scan(paths, base=root, fps=fingerprints, key=key)
    files = defaultdict(set)
    for finding in findings:
        files[finding.check].add(finding.path)
    result = dict(renditions=len(renditions), objects_ok=verification["objects_ok"],
                  public_files=len(sources), fingerprints=len(fingerprints), words=guard.DEFAULT_N,
                  paths=len(paths), findings=dict(Counter(f.check for f in findings)),
                  files={check: len(group) for check, group in files.items()})
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
