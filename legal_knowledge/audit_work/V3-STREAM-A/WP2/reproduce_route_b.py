"""WP-2: run the route B producer (build_route_b.py) exactly as committed at a given git commit.

build_route_b.py reads its code and repository inputs from `--repo` and writes `git rev-parse HEAD` of that repo into
the generation (manifest pinned_inputs and every receipt's producer.commit). To make a run reproducible from
committed bytes alone, independent of the checkout (a Windows checkout with core.autocrlf=true rewrites text files
to CRLF, which changes their sha256), this wrapper:
  1. exports the commit's tree paths the producer reads (`git -c core.autocrlf=false archive <commit> ...`) into a
     fresh directory under `--workdir` (LF bytes, exactly the git blobs);
  2. loads build_route_b.py from that export (never from the working tree) and points the producer's `--repo` at it;
  3. reports `<commit>` as the producer commit (the export is not a git repository; this is the only substitution).
Every `@P2/<file>` argument is rewritten to that file in the export, so the registers are the commit's bytes too.
`@P2crlf/<file>` passes the CRLF rendering of the committed blob instead (finding R-1: route B 1.0.0 was run from a
core.autocrlf=true checkout and pinned two registers by the hash of their CRLF checkout bytes).

    python -I reproduce_route_b.py --repo <REPO> --commit <sha> --workdir <SCRATCH dir> -- <build_route_b args>
"""
from __future__ import annotations

import argparse
import importlib.util
import io
import subprocess
import sys
import tarfile
from pathlib import Path

P2 = "legal_knowledge/audit_work/V3-STREAM-A/P2"
TOOL = f"{P2}/build_route_b.py"
EXPORT = ["app/contract", "app/kbuild", "app/importer", "config/restricted_material.json",
          "legal_knowledge/audit_work/V3-STREAM-A/P1/BINARY_REGISTER.jsonl", P2]


def export(repo: Path, commit: str, dest: Path) -> None:
    tar = subprocess.run(["git", "-C", str(repo), "-c", "core.autocrlf=false", "archive", "--format=tar", commit, *EXPORT],
                         capture_output=True, check=True).stdout
    dest.mkdir(parents=True, exist_ok=False)
    with tarfile.open(fileobj=io.BytesIO(tar)) as t:
        t.extractall(dest, filter="data")


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--" not in argv:
        raise SystemExit("usage: reproduce_route_b.py --repo R --commit C --workdir W -- <build_route_b args>")
    own, rest = argv[:argv.index("--")], argv[argv.index("--") + 1:]
    ap = argparse.ArgumentParser()
    for k in ("repo", "commit", "workdir"):
        ap.add_argument(f"--{k}", required=True)
    a = ap.parse_args(own)
    repo = Path(a.repo)
    full = subprocess.run(["git", "-C", str(repo), "rev-parse", "--verify", a.commit + "^{commit}"],
                          capture_output=True, text=True, check=True).stdout.strip()
    tree = Path(a.workdir) / f"src-{full[:12]}"
    if not tree.exists():
        export(repo, full, tree)
    args = []
    for x in rest:
        if x.startswith("@P2crlf/"):
            # the CRLF rendering a core.autocrlf=true checkout makes of the committed blob (LF -> CRLF, nothing else):
            # route B 1.0.0 pinned DECORATIVE_IMAGES.json and IMAGE_OCR_REGISTER.jsonl by the hash of those bytes
            src = tree / P2 / x[8:]
            dst = src.with_name(src.name + ".crlf")
            b = src.read_bytes()
            if b"\r" in b:
                raise SystemExit(f"{x}: committed blob already holds CR")
            dst.write_bytes(b.replace(b"\n", b"\r\n"))
            args.append(str(dst))
        else:
            args.append(str(tree / P2 / x[4:]) if x.startswith("@P2/") else x)
    if "--repo" in args:
        raise SystemExit("do not pass --repo to the producer; the export is used")
    args = ["--repo", str(tree)] + args
    spec = importlib.util.spec_from_file_location("build_route_b", tree / TOOL)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["build_route_b"] = mod
    spec.loader.exec_module(mod)
    mod.git_head = lambda _repo: full            # the single substitution (see module docstring)
    print(f"route B tool and repository inputs from git archive {full[:12]}; producer commit reported as {full[:8]}", flush=True)
    return mod.main(args)


if __name__ == "__main__":
    raise SystemExit(main())
