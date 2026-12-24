"""Batch 006: the Army Rules comparison for Astra. stage | upload | verify, with the checks of astra_extracted_upload.py. (Owner, 24 Dec 2026.)

Environment: PKG_STAGE (work folder of Batch 005), CMP_DIR (the prepared comparison).
"""
import hashlib, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent)); cmd, sys.argv[1:] = sys.argv[1], ["none"]
src = (Path(__file__).resolve().parent / "astra_extracted_upload.py").read_text(encoding="utf-8").rsplit("\n{", 1)[0]
exec(compile(src, "astra_extracted_upload.py", "exec"))
MESSAGE = "R1.1: Army Rules passages compared for Astra"; STAGE = X = Path(os.environ["CMP_DIR"]); NAME, FOLDER = os.environ.get("CMP_NAME", "batch_006_army_rules_31_comparison"), os.environ.get("CMP_RECORDS", "army_rules_31"); PREFIX, OUT = f"verification/astra/{NAME}/", HERE / FOLDER
def stage():
    fs = sorted(p for p in X.rglob("*") if p.is_file() and p.name not in ("SHA256SUMS", "comparison.html") and "extracted_check" not in p.parts); rel = lambda p: p.relative_to(X).as_posix()
    (X / "SHA256SUMS").write_bytes("".join(f"{sha(p.read_bytes())}  {rel(p)}\n" for p in fs).encode()); fs.append(X / "SHA256SUMS"); OUT.mkdir(exist_ok=True)
    write(OUT / "HF_STAGED_MANIFEST.csv", [{"hf_path": PREFIX + rel(p), "bytes": p.stat().st_size, "sha256": sha(p.read_bytes())} for p in fs]); print(len(fs), "files", sum(p.stat().st_size for p in fs) // 2**20, "MB")
{"stage": stage, "upload": upload, "verify": verify}[cmd]()
