"""Run the pinned B01 importer against an exact held-only Contract 2.1 package."""
import argparse,hashlib,json,subprocess,sys,tempfile
from pathlib import Path

def sha(data):return hashlib.sha256(data).hexdigest()

def checked_clean_revision(root,revision):
    head=subprocess.run(["git","-C",str(root),"rev-parse","HEAD"],check=True,capture_output=True,text=True).stdout.strip()
    dirty=subprocess.run(["git","-C",str(root),"status","--porcelain"],check=True,capture_output=True,text=True).stdout
    if head!=revision or dirty:raise ValueError("B01 checkout is not the requested clean revision")

def verify(package,b01_root,b01_revision,output):
    package=Path(package);b01_root=Path(b01_root);checked_clean_revision(b01_root,b01_revision)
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
        transcript={"consumer":"B01","consumer_revision":b01_revision,"release_id":manifest["release_id"],
                    "package_generation_sha256":sha(exchange["GENERATION.json"]),"activated":result.activated,
                    "active_release_id":(active or {}).get("release_id"),"copies":len(copies),
                    "served":sum(bool(x.get("served")) for x in copies),
                    "held":sum(str(x.get("decision","")).startswith("HELD_") for x in copies),
                    "rejected":sum(str(x.get("decision","")).startswith(("REJECTED_","EXCLUDED_")) for x in copies),
                    "quarantined":sum(x.get("outcome")=="QUARANTINED" for x in copies),
                    "refused_reasons":result.refused_reasons,"contract_errors":result.contract_errors}
        transcript["accepted_held_only"]=(transcript["activated"] and transcript["served"]==0
                                            and all(x.get("outcome")!="ELIGIBLE" for x in copies)
                                            and not transcript["refused_reasons"] and not transcript["contract_errors"])
    Path(output).write_text(json.dumps(transcript,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    return transcript

def main():
    p=argparse.ArgumentParser();p.add_argument("--package",required=True);p.add_argument("--b01-root",required=True)
    p.add_argument("--b01-revision",required=True);p.add_argument("--output",required=True);a=p.parse_args()
    result=verify(a.package,a.b01_root,a.b01_revision,a.output);print(json.dumps(result,indent=2));return 0 if result["accepted_held_only"] else 1
if __name__=="__main__":raise SystemExit(main())
