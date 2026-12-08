"""V3 S6 experiment input: search terms written by a local 4B model (Gemma 3 4B, Q4_K_M, greedy) for both development
question sets, taken from the research run's private output (D_local_models/run_local_tasks.py, TERMS task) and parsed
exactly as the research scorer does (score_local_tasks.py `lines`: split on newlines and semicolons, strip list marks,
keep 2-80 characters, at most 12). The model is not re-run here.

The output holds model-written terms only (no law text), but stays in the private scratch area with the source; only
aggregates are committed. Usage:
  python -I extract_local_terms.py --src <DATA>/v3-fable/local_models_out/gemma3-4b_gpu.private.json --out <scratch>/gemma3-4b_terms.json
"""
import argparse, hashlib, json, re

ap = argparse.ArgumentParser()
ap.add_argument("--src", required=True); ap.add_argument("--out", required=True)
a = ap.parse_args()
raw = open(a.src, "rb").read()
d = json.loads(raw.decode("utf-8"))


def lines(text):
    out = []
    for l in re.split(r"[\n;]", text or ""):
        l = re.sub(r"^[\s\-\*\d\.\)]+", "", l).strip(" .\"'")
        if 2 <= len(l) <= 80:
            out.append(l)
    return out[:12]


def text_of(item):
    return item["text"] if "text" in item else item.get("TERMS", {}).get("text", "")


terms = {qid: lines(text_of(it)) for qid, it in d["items"].items()}
terms.update({qid: lines(text_of(it)) for qid, it in d.get("set1_terms", {}).items()})
out = {"model_key": d.get("model_key"), "gguf": d.get("gguf", "").replace("\\", "/").split("/")[-1], "decoding": d.get("decoding"),
       "source_sha256": hashlib.sha256(raw).hexdigest(), "questions": len(terms), "terms": terms}
json.dump(out, open(a.out, "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
print(out["model_key"], out["gguf"], out["questions"], "questions;", sum(1 for t in terms.values() if not t), "with no terms; source sha256", out["source_sha256"][:16])
