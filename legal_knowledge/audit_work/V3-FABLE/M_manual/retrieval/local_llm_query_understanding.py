"""Offline query understanding with a small local model. No network at run time (HF_HUB_OFFLINE=1).

For each question the model is asked, with no access to any law text or gold label:
  1 which procedural stage the question is about (one label from a fixed list)
  2 the legal terms an Indian military lawyer would use for the situation (up to 12 short terms)
Output is used by experiments2.py: (1) is scored against the question author's stage label; (2) is appended to the
question for lexical search and compared with no expansion, a fixed glossary, and a large hosted model's blind terms.

Prompt history: the first prompt gave three example terms. On the first ten questions the model copied those three
examples into eight answers and returned nothing for two. The examples were removed (this version). The first-prompt
output is kept privately as a record; it is not used in any result.

  python local_llm_query_understanding.py --model <local model folder> --questions a.json b.json --out local_llm_understanding.json
"""
import argparse, json, os, re, sys, time
os.environ["HF_HUB_OFFLINE"] = "1"; os.environ["TRANSFORMERS_OFFLINE"] = "1"
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

STAGES = ["ARREST_CUSTODY", "HEARING_SOE", "SUMMARY_PUNISHMENT", "COURT_OF_INQUIRY", "SCM", "ADMIN_DISCHARGE", "LIMITATION_JURISDICTION", "ABSENCE_DESERTION", "OTHER"]
STAGE_HELP = ("ARREST_CUSTODY (arrest, custody, detention before trial); HEARING_SOE (commanding officer hearing a charge, recording a summary of evidence); "
              "SUMMARY_PUNISHMENT (punishment awarded by a commanding officer or other officer without a court-martial); COURT_OF_INQUIRY (inquiry, investigation by a court of inquiry); "
              "SCM (summary court-martial trial); ADMIN_DISCHARGE (discharge, dismissal, removal or release from service by administrative order); "
              "LIMITATION_JURISDICTION (time limits for trial, which court or authority can try, civil court versus court-martial); ABSENCE_DESERTION (absence without leave, desertion, deserters); OTHER")
SYS = "You assist an Indian Army legal branch. Indian military law: Army Act 1950 and Army Rules 1954. Answer exactly in the format asked, nothing else."

ap = argparse.ArgumentParser()
ap.add_argument("--model", required=True); ap.add_argument("--questions", nargs="+", required=True); ap.add_argument("--out", required=True)
a = ap.parse_args()
torch.set_num_threads(max(1, (os.cpu_count() or 4) - 1))
tok = AutoTokenizer.from_pretrained(a.model)
model = AutoModelForCausalLM.from_pretrained(a.model, torch_dtype=torch.float32)
model.eval()


def ask(user: str, n: int) -> str:
    ids = tok.apply_chat_template([{"role": "system", "content": SYS}, {"role": "user", "content": user}], add_generation_prompt=True, return_tensors="pt")
    with torch.no_grad():
        out = model.generate(ids, max_new_tokens=n, do_sample=False, temperature=None, top_p=None, top_k=None, pad_token_id=tok.eos_token_id)
    return tok.decode(out[0, ids.shape[1]:], skip_special_tokens=True).strip()


res = json.load(open(a.out, encoding="utf-8")) if os.path.exists(a.out) else {"model": os.path.basename(a.model.rstrip("/\\")), "decoding": "greedy", "prompt_version": 2, "items": {}}
qs = []
for f in a.questions:
    d = json.load(open(f, encoding="utf-8"))
    qs += [(q["id"], q["question"]) for q in (d["questions"] if isinstance(d, dict) else d)]
t0 = time.time()
for i, (qid, q) in enumerate(qs):
    if qid in res["items"]:
        continue
    s = ask(f"Question from a unit commander:\n{q}\n\nWhich ONE of these stages is it mainly about?\n{STAGE_HELP}\n\nReply with the label only.", 12)
    m = re.search("|".join(STAGES), s.upper())
    terms = ask(f"Question from a unit commander:\n{q}\n\nList up to 8 legal terms or phrases that the Army Act 1950 or Army Rules 1954 would use for this specific situation. One per line, no numbering, no explanation, no section numbers.", 70)
    tl = [re.sub(r"^[\-\*\d\.\)\s]+", "", x).strip() for x in terms.split("\n")]
    res["items"][qid] = {"stage_raw": s[:60], "stage": m.group(0) if m else None, "terms": [x for x in tl if 2 < len(x) < 70][:12]}
    json.dump(res, open(a.out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(i + 1, len(qs), qid, res["items"][qid]["stage"], len(res["items"][qid]["terms"]), round(time.time() - t0), "s", flush=True)
res["seconds_total"] = round(time.time() - t0)
json.dump(res, open(a.out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
