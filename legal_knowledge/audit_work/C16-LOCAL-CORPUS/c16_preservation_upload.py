"""Plan and verify authority-gated, additive Cycle 16 preservation uploads."""
import argparse,hashlib,json
from pathlib import Path

def sha_file(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b""):h.update(chunk)
    return h.hexdigest()

def plan_batches(rows,generation,max_batch_bytes):
    candidates=[]
    for row in rows:
        if row.get("preservation")!="AUTHORISED_EXTERNAL_STORAGE" or not row.get("external_authority_id"):
            raise ValueError("external-storage authority is required for every upload object")
        path=Path(row.get("local_path") or "")
        if not path.is_file() or path.stat().st_size!=row.get("bytes") or sha_file(path)!=row.get("sha256"):
            raise ValueError("authorised upload object failed local read-back")
        if row.get("remote_disposition")=="REMOTE_IDENTICAL":continue
        candidates.append({"kind":row["kind"],"identity_type":row["identity_type"],"sha256":row["sha256"],
                           "bytes":row["bytes"],"local_path":str(path.resolve()),
                           "remote_path":f"{generation}/objects/sha256/{row['sha256'][:2]}/{row['sha256']}"})
    batches=[];current=[];size=0
    for item in sorted(candidates,key=lambda row:(row["sha256"],row["kind"])):
        if current and size+item["bytes"]>max_batch_bytes:
            batches.append({"batch":len(batches)+1,"state":"PENDING","bytes":size,"objects":current});current=[];size=0
        current.append(item);size+=item["bytes"]
    if current:batches.append({"batch":len(batches)+1,"state":"PENDING","bytes":size,"objects":current})
    canonical=json.dumps(batches,sort_keys=True,separators=(",",":")).encode()
    return {"generation":generation,"objects":sum(len(batch["objects"]) for batch in batches),
            "bytes":sum(batch["bytes"] for batch in batches),"batches":batches,
            "plan_sha256":hashlib.sha256(canonical).hexdigest(),"uploaded":0}

def main(argv=None):
    parser=argparse.ArgumentParser();parser.add_argument("--authorised-inventory",required=True)
    parser.add_argument("--generation",required=True);parser.add_argument("--output",required=True)
    parser.add_argument("--max-batch-bytes",type=int,default=512*1024*1024)
    args=parser.parse_args(argv)
    rows=[json.loads(line) for line in Path(args.authorised_inventory).read_text(encoding="utf-8").splitlines() if line]
    plan=plan_batches(rows,args.generation,args.max_batch_bytes)
    Path(args.output).write_text(json.dumps(plan,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(plan,indent=2));return 0

if __name__=="__main__":raise SystemExit(main())
