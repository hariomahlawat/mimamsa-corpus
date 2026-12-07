"""Fetch the GGUF models used in the offline model experiments and record exactly what was fetched (repository, pinned revision, file, size, SHA-256).

Models are public weights; nothing is uploaded. Run with the research venv:  python fetch_models.py <models_dir> <record.json>
"""
import hashlib, json, os, sys, time
from huggingface_hub import HfApi, hf_hub_download

MODELS = [
    # key, repository, file pattern, parameters (billions), licence as stated on the model card (to be re-checked before any deployment)
    ("llama32-3b", "bartowski/Llama-3.2-3B-Instruct-GGUF", "Llama-3.2-3B-Instruct-Q4_K_M.gguf", 3.2, "Llama 3.2 Community License"),
    ("qwen25-3b", "Qwen/Qwen2.5-3B-Instruct-GGUF", "qwen2.5-3b-instruct-q4_k_m.gguf", 3.1, "Qwen Research License (non-commercial)"),
    ("phi4-mini", "bartowski/microsoft_Phi-4-mini-instruct-GGUF", "microsoft_Phi-4-mini-instruct-Q4_K_M.gguf", 3.8, "MIT"),
    ("gemma3-4b", "bartowski/google_gemma-3-4b-it-GGUF", "google_gemma-3-4b-it-Q4_K_M.gguf", 4.3, "Gemma Terms of Use"),
    ("qwen25-7b", "bartowski/Qwen2.5-7B-Instruct-GGUF", "Qwen2.5-7B-Instruct-Q4_K_M.gguf", 7.6, "Apache-2.0"),
    ("llama31-8b", "bartowski/Meta-Llama-3.1-8B-Instruct-GGUF", "Meta-Llama-3.1-8B-Instruct-Q4_K_M.gguf", 8.0, "Llama 3.1 Community License"),
]


def main():
    out_dir, record = sys.argv[1], sys.argv[2]
    only = set(sys.argv[3:])
    api = HfApi()
    rec = json.load(open(record, encoding="utf-8")) if os.path.exists(record) else {}
    for key, repo, fn, params, lic in MODELS:
        if only and key not in only:
            continue
        if key in rec and rec[key].get("path") and os.path.exists(rec[key]["path"]):
            print("have", key); continue
        try:
            info = api.model_info(repo)
            files = [s.rfilename for s in info.siblings]
            if fn not in files:
                cand = [f for f in files if f.lower() == fn.lower() or f.lower().endswith("q4_k_m.gguf")]
                print(key, "file not found; candidates", cand[:5]); rec[key] = {"repo": repo, "error": "file not found", "candidates": cand[:5]}; continue
            t = time.time()
            p = hf_hub_download(repo, fn, revision=info.sha, local_dir=os.path.join(out_dir, key))
            h = hashlib.sha256()
            with open(p, "rb") as f:
                for b in iter(lambda: f.read(1 << 22), b""):
                    h.update(b)
            rec[key] = {"repo": repo, "revision": info.sha, "file": fn, "path": p.replace("\\", "/"), "bytes": os.path.getsize(p), "sha256": h.hexdigest(),
                        "parameters_billion": params, "quantisation": "Q4_K_M", "licence_as_stated": lic, "fetch_seconds": round(time.time() - t)}
            print("ok", key, rec[key]["bytes"])
        except Exception as e:  # recorded, not hidden
            rec[key] = {"repo": repo, "error": repr(e)[:300]}; print("FAILED", key, repr(e)[:200])
        json.dump(rec, open(record, "w", encoding="utf-8", newline="\n"), indent=1)


if __name__ == "__main__":
    main()
