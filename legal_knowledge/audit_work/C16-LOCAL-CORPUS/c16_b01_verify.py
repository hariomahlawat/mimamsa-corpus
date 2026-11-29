"""Run the pinned B01 importer against an exact held-only Contract 2.1 package."""
import argparse,hashlib,json,subprocess,sys,tempfile
from pathlib import Path

def sha(data):return hashlib.sha256(data).hexdigest()

def expected_copy_keys(admissions_path):
    rows=[json.loads(line) for line in Path(admissions_path).read_text(encoding="utf-8").splitlines() if line]
    return {(row["subject"]["doc_id"],row["subject"]["source_copy_sha256"]) for row in rows}

def verify_transfer_checksums(package):
    package=Path(package);manifest=package/"TRANSFER_SHA256SUMS";data=manifest.read_bytes()
    declared={}
    for line in data.decode("utf-8").splitlines():
        digest,separator,relative=line.partition("  ")
        if not separator or len(digest)!=64 or relative in declared:
            raise ValueError("invalid transfer checksum manifest")
        path=(package/relative).resolve()
        if package.resolve() not in path.parents or not path.is_file():
            raise ValueError(f"invalid transfer checksum path: {relative}")
        actual=sha(path.read_bytes())
        if actual!=digest:raise ValueError(f"checksum mismatch: {relative}")
        declared[relative]=digest
    actual_files={p.relative_to(package).as_posix() for p in package.rglob("*") if p.is_file()
                  and p.name not in ("TRANSFER_SHA256SUMS","PRODUCER_VALIDATION_REPORT.json")}
    if set(declared)!=actual_files:raise ValueError("checksum manifest is not the exact package population")
    return {"files":len(declared),"transfer_inventory_sha256":sha(data)}

def assess_copy_coverage(expected,copies,release_id,active_release_id):
    if not expected:raise ValueError("expected copy identity set must be nonempty")
    observed={(row.get("doc_id"),row.get("sha256")) for row in copies}
    if observed!=expected or len(observed)!=len(copies):raise ValueError("B01 copy identity coverage mismatch")
    if active_release_id!=release_id:raise ValueError("B01 active release mismatch")
    digest=sha("".join(f"{doc_id}\0{copy_sha}\n" for doc_id,copy_sha in sorted(expected)).encode("utf-8"))
    return {"expected_copies":len(expected),"observed_copies":len(copies),
            "copy_identity_set_sha256":digest,"exact_copy_coverage":True,"active_release_verified":True}

def checked_clean_revision(root,revision):
    head=subprocess.run(["git","-C",str(root),"rev-parse","HEAD"],check=True,capture_output=True,text=True).stdout.strip()
    dirty=subprocess.run(["git","-C",str(root),"status","--porcelain"],check=True,capture_output=True,text=True).stdout
    if head!=revision or dirty:raise ValueError("B01 checkout is not the requested clean revision")

def verify(package,b01_root,b01_revision,output):
    package=Path(package);b01_root=Path(b01_root);checked_clean_revision(b01_root,b01_revision)
    checksum_result=verify_transfer_checksums(package)
    expected=expected_copy_keys(package/"exchange"/"admissions.jsonl")
    sys.path[:0]=[str(b01_root/"app/importer"),str(b01_root/"app/contract")]
    from mimamsa_contract.devbundle import new_dev_keypair,write_bundle
    from mimamsa_contract.restricted import load_register
    from mimamsa_importer import configure_site,import_release,active_generation
    register=load_register(b01_root/"config/restricted_material.json")
    exchange={p.name:p.read_bytes() for p in (package/"exchange").iterdir() if p.is_file()}
    accounting=(package/"registers/source_accounting.json").read_bytes();decl=json.loads(accounting)
    manifest=json.loads((b01_root/"app/contract/examples/release_manifest.example.json").read_text(encoding="utf-8"))
    manifest["release_id"]=decl["release_id"];manifest["release_sequence"]=1
    manifest["restricted_material"].update(config_sha256=register.config_sha256,
                                             restriction_ids_applied=sorted(register.restriction_ids))
    key,pub=new_dev_keypair();extra={f"corpus-v2/{name}":(data,"other") for name,data in exchange.items()}
    extra["registers/source_accounting.json"]=(accounting,"other")
    for path in sorted((package/"derivatives").glob("*.txt")):
        extra[f"text/{path.name}"]=(path.read_bytes(),"text")
    with tempfile.TemporaryDirectory() as td:
        root=Path(td);bundle=root/"bundle";site=root/"site"
        write_bundle(bundle,manifest,documents=[],derived=[],extra_files=extra,signing_key=key,public_key_raw=pub)
        configure_site(site,exclusion_channel="none")
        result=import_release(bundle,site,trusted_public_key=pub,mode="development",register=register,exclusions=None)
        active=active_generation(site)
        verdict=json.loads((site/"generations"/manifest["release_id"]/"c16/verdicts.json").read_text(encoding="utf-8")) if result.activated else {}
        copies=verdict.get("copies",[])
        active_release_id=(active or {}).get("release_id")
        coverage=assess_copy_coverage(expected,copies,manifest["release_id"],active_release_id)
        transcript={"consumer":"B01","consumer_revision":b01_revision,"release_id":manifest["release_id"],
                    "verification_scope":"METADATA_AND_HELD_ONLY_COMPATIBILITY_NOT_ORIGINAL_OR_DERIVATIVE_RECOVERY",
                    "package_generation_sha256":sha(exchange["GENERATION.json"]),"activated":result.activated,
                    "active_release_id":active_release_id,"copies":len(copies),
                    "served":sum(bool(x.get("served")) for x in copies),
                    "held":sum(str(x.get("decision","")).startswith("HELD_") for x in copies),
                    "rejected":sum(str(x.get("decision","")).startswith(("REJECTED_","EXCLUDED_")) for x in copies),
                    "quarantined":sum(x.get("outcome")=="QUARANTINED" for x in copies),
                    "refused_reasons":result.refused_reasons,"contract_errors":result.contract_errors,
                    **checksum_result,**coverage}
        transcript["accepted_held_only"]=(transcript["activated"] and transcript["served"]==0
                                            and all(x.get("outcome")!="ELIGIBLE" for x in copies)
                                            and transcript["exact_copy_coverage"] and transcript["active_release_verified"]
                                            and not transcript["refused_reasons"] and not transcript["contract_errors"])
    Path(output).write_text(json.dumps(transcript,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    return transcript

def main():
    p=argparse.ArgumentParser();p.add_argument("--package",required=True);p.add_argument("--b01-root",required=True)
    p.add_argument("--b01-revision",required=True);p.add_argument("--output",required=True);a=p.parse_args()
    result=verify(a.package,a.b01_root,a.b01_revision,a.output);print(json.dumps(result,indent=2));return 0 if result["accepted_held_only"] else 1
if __name__=="__main__":raise SystemExit(main())
