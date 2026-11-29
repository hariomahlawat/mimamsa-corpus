"""Build a complete local, typed preservation inventory without uploading bytes."""
import argparse,hashlib,json
from pathlib import Path

def sha_file(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
    return h.hexdigest()

def jsonl(path):return [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines() if x]

def verify_authorised_rows(rows):
    verified=[]
    for row in rows:
        if row.get("preservation")!="AUTHORISED_EXTERNAL_STORAGE" or not row.get("external_authority_id"):
            raise ValueError("held or unassessed material has no external-storage authority")
        path=Path(row.get("local_path") or "")
        if not path.is_file() or path.stat().st_size!=row.get("bytes") or sha_file(path)!=row.get("sha256"):
            raise ValueError(f"authorised artifact recoverability mismatch: {row.get('kind')}")
        verified.append(row)
    return verified

def reconcile_typed_remote(rows,remote_rows):
    remote={(row.get("identity_type"),row.get("sha256"),row.get("bytes")):row for row in remote_rows}
    result=[]
    for row in rows:
        match=remote.get((row.get("identity_type"),row.get("sha256"),row.get("bytes")))
        result.append({**row,"remote_disposition":"REMOTE_IDENTICAL" if match else "UPLOAD_REQUIRED",
                       "remote_path":match.get("path") if match else None})
    return result

def sanitised_summary(rows,remote_revision):
    def group(dispositions):
        selected=[row for row in rows if row.get("preservation") in dispositions]
        return {"count":len(selected),"bytes":sum(row.get("bytes") or 0 for row in selected),
                "by_kind":{kind:sum(row.get("kind")==kind for row in selected)
                           for kind in sorted({row.get("kind") for row in selected})}}
    return {"remote_revision":remote_revision,
            "authorised":group({"AUTHORISED_EXTERNAL_STORAGE"}),
            "held":group({"HELD_LOCAL","LOCAL_ONLY_UNASSESSED"}),
            "pending":group({"PENDING_EXTERNAL_STORAGE_ELIGIBILITY","PENDING_INDEPENDENT_ACCEPTANCE"}),
            "remote_identical":sum(row.get("remote_disposition")=="REMOTE_IDENTICAL" for row in rows),
            "upload_required":sum(row.get("remote_disposition")=="UPLOAD_REQUIRED" for row in rows)}

def build(source,inventory,access,package,canonical_index,output,artifact_roots=()):
    source=Path(source);package=Path(package);access_by={r["inventory_id"]:r for r in jsonl(access)}
    remote=json.loads(Path(canonical_index).read_text(encoding="utf-8"));remote_hashes=set(remote.get("typed_original_sha256",[]))
    rows=[]
    for item in jsonl(inventory):
        decision=access_by[item["inventory_id"]];path=source/Path(item["relative_path"]);digest=sha_file(path)
        if digest!=item["sha256"]:raise ValueError(f"source changed: {item['inventory_id']}")
        held=decision["document_access_disposition"]!="SCREENED_NO_MARKING_DETECTED"
        rows.append({"kind":"ORIGINAL","sha256":digest,"bytes":path.stat().st_size,"inventory_id":item["inventory_id"],
                     "identity_type":"original_sha256","local_path":str(path.resolve()),
                     "access":decision["document_access_disposition"],"preservation":"HELD_LOCAL" if held else "PENDING_EXTERNAL_STORAGE_ELIGIBILITY",
                     "remote":"REMOTE_IDENTICAL" if digest in remote_hashes else "UPLOAD_REQUIRED_IF_AUTHORISED"})
        if item.get("text_available") and item.get("normalized_text_sha256"):
            rows.append({"kind":"NATIVE_TEXT_IDENTITY","identity_type":"normalized_text_sha256",
                         "sha256":item["normalized_text_sha256"],"bytes":None,"inventory_id":item["inventory_id"],
                         "preservation":"IDENTITY_ONLY_NO_PERSISTED_BYTES","remote":"NOT_AN_ARTEFACT"})
    for path in sorted(p for p in package.rglob("*") if p.is_file()):
        rel=path.relative_to(package).as_posix();kind="EXCHANGE" if rel.startswith("exchange/") else "DERIVATIVE" if rel.startswith("derivatives/") else "ASSURANCE"
        rows.append({"kind":kind,"sha256":sha_file(path),"bytes":path.stat().st_size,"logical_path":rel,
                     "identity_type":"representation_sha256","local_path":str(path.resolve()),
                     "preservation":"PENDING_INDEPENDENT_ACCEPTANCE","remote":"NOT_RECONCILED_AS_TYPED_OBJECT"})
    for root in map(Path,artifact_roots):
        for path in sorted(p for p in root.rglob("*") if p.is_file()):
            name=path.name.lower();kind=("OCR_COORDINATES" if "word_boxes" in name else
                                        "OCR_TEXT" if path.suffix.lower()==".txt" else
                                        "PROCESSING_EVIDENCE")
            rows.append({"kind":kind,"sha256":sha_file(path),"bytes":path.stat().st_size,
                         "identity_type":"representation_sha256","local_path":str(path.resolve()),
                         "logical_path":f"{root.name}/{path.relative_to(root).as_posix()}",
                         "preservation":"LOCAL_ONLY_UNASSESSED","remote":"NOT_ELIGIBLE_FOR_RECONCILIATION"})
    rows.sort(key=lambda r:(r["kind"],r.get("sha256",""),r.get("inventory_id",r.get("logical_path",""))))
    data=b"".join((json.dumps(r,sort_keys=True,separators=(",",":"))+"\n").encode() for r in rows)
    out=Path(output);out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes(data)
    summary={"records":len(rows),"bytes":sum(r["bytes"] or 0 for r in rows),"manifest_sha256":hashlib.sha256(data).hexdigest(),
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
