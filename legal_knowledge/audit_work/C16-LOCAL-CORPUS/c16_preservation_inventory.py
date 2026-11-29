"""Build a complete local, typed preservation inventory without uploading bytes."""
import argparse,hashlib,json
from pathlib import Path

def sha_file(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
    return h.hexdigest()

def jsonl(path):return [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines() if x]

def build(source,inventory,access,package,canonical_index,output,artifact_roots=()):
    source=Path(source);package=Path(package);access_by={r["inventory_id"]:r for r in jsonl(access)}
    remote=json.loads(Path(canonical_index).read_text(encoding="utf-8"));remote_hashes=set(remote.get("typed_original_sha256",[]))
    rows=[]
    for item in jsonl(inventory):
        decision=access_by[item["inventory_id"]];path=source/Path(item["relative_path"]);digest=sha_file(path)
        if digest!=item["sha256"]:raise ValueError(f"source changed: {item['inventory_id']}")
        held=decision["document_access_disposition"]!="SCREENED_NO_MARKING_DETECTED"
        rows.append({"kind":"ORIGINAL","sha256":digest,"bytes":path.stat().st_size,"inventory_id":item["inventory_id"],
                     "access":decision["document_access_disposition"],"preservation":"HELD_LOCAL" if held else "PENDING_EXTERNAL_STORAGE_ELIGIBILITY",
                     "remote":"REMOTE_IDENTICAL" if digest in remote_hashes else "UPLOAD_REQUIRED_IF_AUTHORISED"})
    for path in sorted(p for p in package.rglob("*") if p.is_file()):
        rel=path.relative_to(package).as_posix();kind="EXCHANGE" if rel.startswith("exchange/") else "DERIVATIVE" if rel.startswith("derivatives/") else "ASSURANCE"
        rows.append({"kind":kind,"sha256":sha_file(path),"bytes":path.stat().st_size,"logical_path":rel,
                     "preservation":"PENDING_INDEPENDENT_ACCEPTANCE","remote":"NOT_RECONCILED_AS_TYPED_OBJECT"})
    for root in map(Path,artifact_roots):
        for path in sorted(p for p in root.rglob("*") if p.is_file()):
            name=path.name.lower();kind=("OCR_COORDINATES" if "word_boxes" in name else
                                        "OCR_TEXT" if path.suffix.lower()==".txt" else
                                        "PROCESSING_EVIDENCE")
            rows.append({"kind":kind,"sha256":sha_file(path),"bytes":path.stat().st_size,
                         "logical_path":f"{root.name}/{path.relative_to(root).as_posix()}",
                         "preservation":"LOCAL_ONLY_UNASSESSED","remote":"NOT_ELIGIBLE_FOR_RECONCILIATION"})
    rows.sort(key=lambda r:(r["kind"],r.get("sha256",""),r.get("inventory_id",r.get("logical_path",""))))
    data=b"".join((json.dumps(r,sort_keys=True,separators=(",",":"))+"\n").encode() for r in rows)
    out=Path(output);out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes(data)
    summary={"records":len(rows),"bytes":sum(r["bytes"] for r in rows),"manifest_sha256":hashlib.sha256(data).hexdigest(),
             "by_kind":{k:sum(r["kind"]==k for r in rows) for k in sorted({r["kind"] for r in rows})},
             "held_local":sum(r["preservation"]=="HELD_LOCAL" for r in rows),"uploaded":0}
    out.with_suffix(".summary.json").write_text(json.dumps(summary,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    return summary

def main():
    p=argparse.ArgumentParser()
    for name in ("source","inventory","access","package","canonical-index","output"):p.add_argument("--"+name,required=True)
    p.add_argument("--artifact-root",action="append",default=[])
    a=p.parse_args();print(json.dumps(build(a.source,a.inventory,a.access,a.package,a.canonical_index,a.output,a.artifact_root),indent=2));return 0
if __name__=="__main__":raise SystemExit(main())
