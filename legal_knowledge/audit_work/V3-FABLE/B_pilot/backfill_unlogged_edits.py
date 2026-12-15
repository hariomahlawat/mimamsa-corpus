"""One-off (7 December 2026). Between commits b41dc9e7 and 2b30bb0e some fields of knowledge.json were edited without a
log entry, so an earlier system-time state showed the later wording. This appends one CORRECT entry per affected
proposition, carrying the earlier value in `prior` (taken from Git at b41dc9e7), so replay now rebuilds the earlier
state. The entries are marked backfilled: their recorded_at is when they were written, not when the edit was made.
Run once, before sealing."""
import datetime, json, subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
logf = HERE / "evidence" / "knowledge_log.jsonl"
log = [json.loads(l) for l in logf.read_text(encoding="utf-8").splitlines() if l.strip()]
if any(e.get("backfilled") for e in log):
    sys.exit("already backfilled")
new = {p["prop_id"]: p for p in json.loads((HERE / "evidence" / "knowledge.json").read_bytes())["propositions"]}
rel = "legal_knowledge/audit_work/V3-FABLE/B_pilot/evidence/knowledge.json"
old = {p["prop_id"]: p for p in json.loads(subprocess.run(["git", "show", "b41dc9e7:" + rel], capture_output=True, check=True).stdout.decode("utf-8"))["propositions"]}
logged = {(e["prop"], f) for e in log if e["op"] == "CORRECT" for f in e["set"]}
now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
seq = len(log)
for pid in sorted(set(old) & set(new)):
    diff = {f for f in set(old[pid]) | set(new[pid]) if old[pid].get(f) != new[pid].get(f) and (pid, f) not in logged}
    if not diff:
        continue
    seq += 1
    log.append({"seq": seq, "recorded_at": now, "clock": "ACTUAL", "actor": "lead-author-backfill", "op": "CORRECT", "prop": pid,
                "set": {f: new[pid].get(f) for f in sorted(diff)}, "prior": {f: old[pid].get(f) for f in sorted(diff)}, "backfilled": True,
                "reason": "Field edited without a log entry between commits b41dc9e7 and 2b30bb0e (about 2026-12-07T00:30Z). Entry added so that replay shows the earlier value for earlier system times. recorded_at is the time of this backfill, so for system times between the unlogged edit and this entry replay shows the earlier value although the file then held the later one."})
    print("backfilled", pid, sorted(diff))
logf.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in log), encoding="utf-8")
