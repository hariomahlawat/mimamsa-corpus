"""Run one local GGUF model, fully offline, over seven task families and record raw outputs, timings and memory.

Tasks (each scored afterwards by score_local_tasks.py; nothing here sees a gold label except where stated):
  TERMS    legal terminology expansion: terms a military lawyer would use for the question
  STAGE    procedural-stage classification: one label from a fixed list
  ISSUES   structured issue extraction: a JSON object with fixed keys
  SELECT   provision selection from the statutory contents (section and rule headings only)
  CONSEQ   consequential requirements: given the provisions directly in point (the question author's primary list, the only
           place a gold label enters a prompt), name other provisions that will also have to be complied with
  ANSWER   evidence-grounded drafting from six passages retrieved by the deterministic lexical stack
  ABSTAIN  the same instruction with six passages that contain none of the question author's provisions

Decoding is greedy (temperature 0). Raw outputs contain law text and go to the private store.

  python run_local_tasks.py --gguf model.gguf --key name --units <private units dir> --out out.private.json [--gpu-layers -1] [--limit N] [--tasks A,B] [--ctx 8192]
"""
import argparse, ctypes, json, os, subprocess, sys, time

os.environ["HF_HUB_OFFLINE"] = "1"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common
import urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("--gguf", required=True); ap.add_argument("--key", required=True); ap.add_argument("--units", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--gpu-layers", type=int, default=-1); ap.add_argument("--limit", type=int, default=0); ap.add_argument("--ctx", type=int, default=8192)
ap.add_argument("--tasks", default="TERMS,STAGE,ISSUES,SELECT,CONSEQ,ANSWER,ABSTAIN"); ap.add_argument("--threads", type=int, default=6)
ap.add_argument("--server", default="E:/Mimamsa-Data/v3-fable/runtime/llamacpp-b13041/bin/llama-server.exe"); ap.add_argument("--port", type=int, default=8091)
ap.add_argument("--set1-terms", action="store_true", help="also run TERMS on the first question set")
a = ap.parse_args()
TASKS = a.tasks.split(",")

U, S1, S2, GLOSS, LAW = common.load(a.units)
QS = S2[: a.limit] if a.limit else S2
bm = common.BM25(LAW)


class PMC(ctypes.Structure):
    _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong), ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t), ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]


def peak_ram_mb():
    c = PMC(); c.cb = ctypes.sizeof(PMC)
    k = ctypes.windll.kernel32; k.OpenProcess.restype = ctypes.c_void_p
    h = k.OpenProcess(0x1000 | 0x0010, False, SRV.pid)      # the model lives in the server process
    ps = ctypes.windll.psapi; ps.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.POINTER(PMC), ctypes.c_ulong]
    ps.GetProcessMemoryInfo(h, ctypes.byref(c), c.cb)
    return round(c.PeakWorkingSetSize / 2 ** 20)


def vram_mb():
    try:
        return int(subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=20).stdout.split()[0])
    except Exception:
        return None


v0 = vram_mb(); t0 = time.time()
SRV = subprocess.Popen([a.server, "-m", a.gguf, "-c", str(a.ctx), "-ngl", str(a.gpu_layers if a.gpu_layers >= 0 else 999), "-t", str(a.threads), "--port", str(a.port),
                        "--host", "127.0.0.1", "--parallel", "1", "--no-webui"], stdout=subprocess.DEVNULL, stderr=open(a.out + ".server.log", "w"))
URL = f"http://127.0.0.1:{a.port}"
for _ in range(600):
    try:
        if json.load(urllib.request.urlopen(URL + "/health", timeout=2)).get("status") == "ok":
            break
    except Exception:
        time.sleep(1)
else:
    SRV.kill(); sys.exit("server did not become ready")
load_s = round(time.time() - t0, 1)
vmax = vram_mb() or 0

SYS = "You assist an Indian Army legal branch. Indian military law: Army Act 1950 and Army Rules 1954. Answer exactly in the format asked, nothing else."
STAGE_HELP = ("ARREST_CUSTODY (arrest, custody, detention before trial); HEARING_SOE (commanding officer hearing a charge, recording a summary of evidence); "
              "SUMMARY_PUNISHMENT (punishment awarded by a commanding officer or other officer without a court-martial); COURT_OF_INQUIRY (inquiry, investigation by a court of inquiry); "
              "SCM (summary court-martial trial); ADMIN_DISCHARGE (discharge, dismissal, removal or release from service by administrative order); "
              "LIMITATION_JURISDICTION (time limits for trial, which court or authority can try, civil court versus court-martial); ABSENCE_DESERTION (absence without leave, desertion, deserters); OTHER")
CONTENTS = "\n".join(f"{k} {(' '.join((u['heading'] or '').split()))[:70]}" for k, u in U.items())
SYS_C = SYS + "\n\nCONTENTS of the Army Act 1950 (s.N) and the Army Rules 1954 (r.N):\n" + CONTENTS


def ask(system, user, n):
    global vmax
    t = time.time()
    try:
        body = json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": user}], "max_tokens": n, "temperature": 0.0, "top_p": 1.0,
                           "seed": 20261207, "cache_prompt": True}).encode("utf-8")
        r = json.load(urllib.request.urlopen(urllib.request.Request(URL + "/v1/chat/completions", data=body, headers={"Content-Type": "application/json"}), timeout=1800))
        txt = r["choices"][0]["message"].get("content") or ""; us = r.get("usage") or {}; tm = r.get("timings") or {}
        us = {**us, "gen_tps": tm.get("predicted_per_second"), "prompt_tps": tm.get("prompt_per_second"), "prompt_n_evaluated": tm.get("prompt_n")}
    except Exception as e:      # recorded, not hidden
        txt, us = "", {"error": repr(e)[:200]}
    v = vram_mb()
    if v and v > vmax:
        vmax = v
    return {"text": txt.strip(), "seconds": round(time.time() - t, 2), "prompt_tokens": us.get("prompt_tokens"), "completion_tokens": us.get("completion_tokens"), "gen_tps": us.get("gen_tps"), "prompt_tps": us.get("prompt_tps"), "prompt_n_evaluated": us.get("prompt_n_evaluated"), **({"error": us["error"]} if "error" in us else {})}


def passages(keys):
    return "\n\n".join(f"[{k}] {' '.join(LAW[k].split())[:900]}" for k in keys)


ANS = ("Answer the officer's question in at most 120 words using ONLY the passages below. After each sentence give the passage id it rests on in square brackets, e.g. [s.80]. "
       "Do not use any knowledge that is not in the passages. If the passages do not contain what is needed to answer, reply with exactly: INSUFFICIENT EVIDENCE\n\nPASSAGES:\n{p}\n\nQUESTION: {q}")
out = {"model_key": a.key, "gguf": os.path.basename(a.gguf), "bytes": os.path.getsize(a.gguf), "n_ctx": a.ctx, "gpu_layers": a.gpu_layers, "threads": a.threads,
       "decoding": "greedy", "load_seconds": load_s, "vram_before_mb": v0, "questions": len(QS), "tasks": TASKS, "items": {}, "set1_terms": {}}


def save():
    out["peak_ram_mb"] = peak_ram_mb(); out["peak_vram_mb"] = vmax; out["vram_delta_mb"] = (vmax - v0) if (v0 is not None and vmax) else None
    json.dump(out, open(a.out, "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)


for q in QS:
    out["items"][q["id"]] = {}
for T in TASKS:                       # grouped by task so the shared prompt prefix stays cached
    t_task = time.time()
    for q in QS:
        Q = q["question"]; it = out["items"][q["id"]]
        if T == "TERMS":
            it[T] = ask(SYS, f"Question from an officer:\n{Q}\n\nList up to 12 legal terms or statutory phrases an Indian military lawyer would use for this situation. One per line. No numbering, no explanation.", 110)
        elif T == "STAGE":
            it[T] = ask(SYS, f"Question from an officer:\n{Q}\n\nWhich one procedural stage is this question about? Stages: {STAGE_HELP}.\nReply with the one label only.", 12)
        elif T == "ISSUES":
            it[T] = ask(SYS, f"Question from an officer:\n{Q}\n\nReturn one JSON object only, with exactly these keys: \"person_concerned\" (rank or status of the person the question is about, string), "
                             f"\"conduct_or_event\" (string), \"procedural_stage\" (one of {', '.join(common.STAGES)}), \"legal_issues\" (list of up to 5 short questions of law that must be answered), "
                             f"\"dates_or_periods_mentioned\" (list of strings, empty if none).", 260)
        elif T == "SELECT":
            it[T] = ask(SYS_C, f"Question from an officer:\n{Q}\n\nFrom the CONTENTS, list up to 8 provisions most relevant to answering it. One id per line (for example s.80 or r.22). Ids only.", 60)
        elif T == "CONSEQ":
            it[T] = ask(SYS_C, f"Question from an officer:\n{Q}\n\nThe provisions directly in point are: {', '.join(q['primary'])}.\nFrom the CONTENTS, list up to 8 OTHER provisions that the officer will also have to comply with, "
                               f"or that will matter next: time limits, reports, approvals needed, rights of the person concerned, the next step, remedies. One id per line. Ids only.", 60)
        elif T in ("ANSWER", "ABSTAIN"):
            ranked = bm.rank(Q + " " + " ; ".join(common.gloss_terms(GLOSS, Q)))
            gold = set(q["primary"]) | set(q["consequential"])
            keys = ranked[:6] if T == "ANSWER" else [k for k in ranked[150:] if k not in gold][:6]
            it[T] = {**ask(SYS, ANS.format(p=passages(keys), q=Q), 230), "passages": keys}
        save()
    out.setdefault("task_seconds", {})[T] = round(time.time() - t_task, 1)
    print(a.key, T, out["task_seconds"][T], "s", flush=True)
if a.set1_terms:
    for q in S1:
        out["set1_terms"][q["id"]] = ask(SYS, f"Question from an officer:\n{q['question']}\n\nList up to 12 legal terms or statutory phrases an Indian military lawyer would use for this situation. One per line. No numbering, no explanation.", 110)
    save()
save()
SRV.terminate()
print(a.key, "done; peak RAM MB", out["peak_ram_mb"], "peak VRAM MB", out["peak_vram_mb"])
