"""Deterministic builder for the contract 2.2 fixtures under fixtures/c16/v2_2/: a knowledge release that carries the
quotation register, the research profile and the provision-meaning vectors, and the ways such a release is refused.

Additive: the 2.0 and 2.1 fixtures are reused, never changed. Everything is synthetic.
Run:  python -I app/contract/fixtures/c16/build_fixtures_2_2.py [--check]
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "v2_2"
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE))

import build_fixtures as bf  # noqa: E402

C22 = "mimamsa-corpus-contract/2.2"
REGISTER, PROFILE, MEANING = "QUOTATION_REGISTER", "RESEARCH_PROFILE", "PROVISION_MEANING_PACK"


def product_components():
    reg = bf.component("quotation-register", REGISTER, "mimamsa-quotation-policy/2", ["quotation-register/register.json"], count=2745,
                       verify=["SHA256_EACH_FILE", "RESULT_DIGEST", "RESTRICTED_REGISTER", "REGISTER_BOUND_TO_COPIES"], fallback="REFUSE_RELEASE")
    reg["not_applied"] = {"QUOTE_PERMISSION_CONFLICT": 621}
    prof = bf.component("research-profile", PROFILE, "mimamsa-research-profile/1",
                        ["research-profile/profile.json", "research-profile/facts.json", "research-profile/remedies.json"], count=3,
                        verify=["SHA256_EACH_FILE", "RESULT_DIGEST", "PROFILE_SETTINGS_CLOSED", "PROFILE_TABLES_BOUND"], fallback="REFUSE_RELEASE")
    pack = bf.component("provision-meaning", MEANING, "MIMVEC01", ["accelerators/provision-meaning/meaning.mvs", "accelerators/provision-meaning/params.json"],
                        model=bf.E5, count=15638, verify=["SHA256_EACH_FILE", "RESULT_DIGEST", "SOURCE_DIGEST_EQUALS_SITE", "VECTOR_TRAILER",
                                                          "VECTOR_KEYS_RECOMPUTED", "VECTOR_SPOT_REEMBED"], fallback="SERVE_LEXICAL_ONLY")
    pack.update(authority="ACCELERATOR", source_digest=bf.H("source:provision-meaning"), disk_budget_bytes=10 ** 8,
                builder={"name": "provision-meaning-builder", "version": "1.0.0", "commit": "c8fa5290", "config_sha256": None})
    return [reg, prof, pack]


def manifest(shipped=(REGISTER, PROFILE, MEANING)):
    m = bf.knowledge_manifest("FULL")
    m["contract"] = m["compatibility"]["contracts"]["corpus"] = C22
    m["components"] += [c for c in product_components() if c["kind"] in shipped]
    m["capability"]["accounting"] += [{"kind": k, "status": "SHIPPED" if k in shipped else "NOT_APPLICABLE",
                                       "reason": "shipped in this release" if k in shipped else "not part of this release"} for k in (REGISTER, PROFILE, MEANING)]
    return m


def negatives():
    """name -> (manifest, every code it is refused with)"""
    N = {}

    def case(name, codes, change):
        m = copy.deepcopy(manifest())
        change(m, {c["kind"]: c for c in m["components"]}, {a["kind"]: a for a in m["capability"]["accounting"]})
        N[name] = (m, codes.split())

    case("P01_product_component_under_contract_2_1", "KR_CONTRACT_MINOR", lambda m, c, a: m.update(contract="mimamsa-corpus-contract/2.1"))
    case("P02_register_outside_its_folder", "KR_NAMESPACE", lambda m, c, a: c[REGISTER]["files"][0].update(path="registers/register.json"))
    case("P03_profile_left_out_as_degraded", "KR_FULL_CAPABILITY_CLAIM KR_PRODUCT_COMPONENT", lambda m, c, a: (m["components"].remove(c[PROFILE]), a[PROFILE].update(status="OMITTED_DEGRADED")))
    case("P04_profile_not_accounted", "KR_ACCOUNTING", lambda m, c, a: (m["components"].remove(c[PROFILE]), m["capability"]["accounting"].remove(a[PROFILE])))
    case("P05_two_profiles", "KR_PRODUCT_COMPONENT", lambda m, c, a: m["components"].append(
        dict(copy.deepcopy(c[PROFILE]), component_id="research-profile-2", files=[bf.fe("research-profile/other.json")])))
    case("P06_meaning_vectors_of_another_model", "KR_MODEL_NOT_REQUIRED", lambda m, c, a: c[MEANING].update(model_sha256=bf.H("model:other")))
    case("P07_register_without_refused_entry_count", "SCHEMA", lambda m, c, a: c[REGISTER].pop("not_applied"))
    case("P08_register_may_fall_back", "SCHEMA", lambda m, c, a: c[REGISTER].update(fallback="SERVE_LEXICAL_ONLY"))
    case("P09_profile_tables_not_checked", "SCHEMA", lambda m, c, a: c[PROFILE]["verify"].remove("PROFILE_TABLES_BOUND"))
    case("P10_meaning_vectors_not_spot_checked", "SCHEMA", lambda m, c, a: c[MEANING]["verify"].remove("VECTOR_SPOT_REEMBED"))
    case("P11_refused_entry_count_on_another_kind", "SCHEMA", lambda m, c, a: c[PROFILE].update(not_applied={"PERMISSION_CONFLICT": 1}))
    return N


def meaning_contract():
    def chk(cid, verifies, method, sel="FULL", size="ALL", tol="EXACT"):
        return {"check_id": cid, "verifies": verifies, "method": method, "sample": {"selection": sel, "size": size, "tolerance": tol}}
    return {"contract": C22, "record_kind": "component_verification_contract", "kind": MEANING, "on_failure": "SERVE_LEXICAL_ONLY",
            "site_embedding": "NEVER", "checks": [
                chk("SHA256_EACH_FILE", "vector and parameter files are the signed bytes", "sha256 per file"),
                chk("VECTOR_TRAILER", "the vector file's trailer verifies", "SHA-256 trailer check"),
                chk("VECTOR_KEYS_RECOMPUTED", "every vector belongs to a text of this generation and the pinned model",
                    "rebuild the list of provision texts, recompute every key and compare the full set"),
                chk("VECTOR_SPOT_REEMBED", "sampled vectors equal a fresh embedding within tolerance", "re-embed a stratified seeded sample on site",
                    "DETERMINISTIC_STRATIFIED_SEEDED_BY_RELEASE_ID", "UNCALIBRATED", "UNCALIBRATED"),
                chk("SOURCE_DIGEST_EQUALS_SITE", "built for the same provisions, notes and parameters", "recompute the digest of the sorted keys and parameters")]}


def dump(o) -> bytes:
    return json.dumps(o, indent=1, sort_keys=True).encode() + b"\n"


def outputs() -> dict[str, bytes]:
    files = {"positive/release_with_product.json": dump(manifest()), "positive/release_without_product.json": dump(manifest(shipped=()))}
    files["component_contracts/PROVISION_MEANING_PACK.json"] = dump(meaning_contract())
    cases = negatives()
    files |= {f"negative/{n}.json": dump(m) for n, (m, _) in cases.items()}
    files["NEGATIVES.json"] = dump({n: codes for n, (_, codes) in cases.items()})
    return files


def main(argv):
    out = outputs()
    have = {p.relative_to(OUT).as_posix(): p.read_bytes() for p in OUT.rglob("*") if p.is_file()} if OUT.exists() else {}
    if "--check" in argv:
        diff = sorted(k for k in out.keys() | have.keys() if out.get(k) != have.get(k))
        print("2.2 fixtures differ from builder output: " + ", ".join(diff) if diff else "2.2 fixtures match builder output")
        return 1 if diff else 0
    for p, d in out.items():
        (OUT / p).parent.mkdir(parents=True, exist_ok=True)
        (OUT / p).write_bytes(d)
    print("2.2 fixtures written")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
