"""Contract 2.2, step 3: the build carries the quotation register, research profile and provision-meaning vectors."""
import hashlib
import json
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from conftest import load_spec  # noqa: E402

from mimamsa_contract.c16 import rules as c16rules  # noqa: E402
from mimamsa_contract.c16 import verification  # noqa: E402
from mimamsa_kbuild import product_inputs as pi  # noqa: E402
from mimamsa_kbuild import stages  # noqa: E402
from mimamsa_kbuild.cli import run_build  # noqa: E402
from mimamsa_kbuild.errors import BuildRefused  # noqa: E402

sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731
E5 = next(m["sha256"] for m in load_spec()["inputs"]["models"] if m["role"] == "EMBEDDER")


def folder(tmp_path, change=None):
    """A complete synthetic product folder. `change(parts)` edits the parts before anything is hashed."""
    d = tmp_path / "product"
    d.mkdir()
    p = {"register": {"format": "mimamsa-quotation-policy/1", "owner_decision": "synthetic", "document_authorisations": [
            {"doc_id": "act-syn-1", "sha256": "a" * 64, "basis": "SYN", "evidence": "SYN"}], "page_restrictions": []},
         "tables": {"facts.json": b'{"rows": []}', "remedies.json": b'{"rows": [1]}'},
         "profile": {"format": pi.PROFILE_FORMAT, "id": "syn", "requires_set": ["Mimamsa:Quotation:PolicyFile", "Mimamsa:Research:Agent:Meaning:VectorsFile"],
                     "settings": {"ClauseCap": 10}},
         "vectors": verification.write_mimvec(2, [(bytes([i]) * 16, struct.pack("<2f", i, 1)) for i in (3, 1, 2)]),
         "batches": {"format": pi.BATCHES_FORMAT, "model_sha256": E5, "max_tokens": 256, "batches": [[(bytes([i]) * 16).hex() for i in g] for g in ((2, 3), (1,))], "others": {}},
         "plan": {"record_kind": pi.RECORD_KIND, "format": pi.FORMAT, "owner_decision": "synthetic fixture"},
         "register_pin": {"entries": 1, "not_applied": {"QUOTE_PERMISSION_CONFLICT": 1}}, "meaning_pin": {"model_sha256": E5, "tokenizer_sha256": "b" * 64, "max_tokens": 256, "pooling": "cls", "passage_prefix": "", "query_prefix": ""}, "omit": []}
    p["profile"]["tables"] = {n.split(".")[0]: {"file": n, "sha256": sha(b)} for n, b in p["tables"].items()}
    if change:
        change(p)
    files = {"register.json": json.dumps(p["register"]).encode(), "wp.json": json.dumps(p["profile"]).encode(), "meaning-x.mvs": p["vectors"], "groups.json": json.dumps(p["batches"]).encode(), **p["tables"]}
    for n, b in files.items():
        (d / n).write_bytes(b)
    pins = {k: {"file": f, "sha256": sha(files[f])} for k, f in (("register", "register.json"), ("profile", "wp.json"), ("meaning", "meaning-x.mvs"))}
    pins["register"].update(p["register_pin"])
    pins["meaning"].update({"batches": "groups.json", "batches_sha256": sha(files["groups.json"]), **p["meaning_pin"]})
    pins["meaning"] = {k: v for k, v in pins["meaning"].items() if k not in p["omit"]}
    plan = json.dumps({**p["plan"], **{k: v for k, v in pins.items() if k not in p["omit"]}}).encode()
    (d / pi.PLAN).write_bytes(plan)
    spec = load_spec()
    spec["inputs"]["contracts"]["corpus"] = "mimamsa-corpus-contract/2.2"
    spec["inputs"]["tools"].append({"name": pi.TOOL, "version": "1", "commit": None, "config_sha256": sha(plan)})
    return spec, d


@pytest.fixture(scope="module")
def product_build(tmp_path_factory, mirror, dev_key, accel_tool):
    base = tmp_path_factory.mktemp("product")
    spec, d = folder(base)
    run_build(spec, base / "out", mirror=mirror, dev_key=dev_key, accel=accel_tool, apply_budget=False, product=d)
    return {"spec": spec, "dir": d, "out": base / "out", "root": base / "out" / spec["output_dir"]}


def test_the_signed_release_carries_the_product(product_build):
    bundle = product_build["root"] / "S8" / "bundle"
    m = json.loads((bundle / "KNOWLEDGE_RELEASE.json").read_text("utf-8"))
    assert m["contract"] == "mimamsa-corpus-contract/2.2" and c16rules.record_issues(m) == []
    comps = {c["kind"]: c for c in m["components"]}
    assert {a["kind"]: a["status"] for a in m["capability"]["accounting"] if a["kind"] in pi.KINDS} == dict.fromkeys(pi.KINDS, "SHIPPED")
    assert {f["path"]: f["sha256"] for f in comps["RESEARCH_PROFILE"]["files"]} == {
        f"research-profile/{r}": sha((product_build["dir"] / f).read_bytes()) for r, f in (("profile.json", "wp.json"), ("facts.json", "facts.json"), ("remedies.json", "remedies.json"))}
    assert comps["QUOTATION_REGISTER"]["not_applied"] == {"QUOTE_PERMISSION_CONFLICT": 1} and comps["QUOTATION_REGISTER"]["result_count"] == 1
    pack = comps["PROVISION_MEANING_PACK"]
    assert pack["result_count"] == 3 and pack["source_digest"] == verification.vector_pack_source_digest(E5, 256, [bytes([i]) * 16 for i in (1, 2, 3)])
    assert {Path(f["path"]).name for f in pack["files"]} == {"meaning.mvs", "params.json", "batches.json"}   # signed with the vectors
    params = json.loads((bundle / pi.MEANING_DIR / "params.json").read_text("utf-8"))
    assert (params["format"], params["pooling"], params["passage_prefix"], params["dim"]) == (verification.MEANING_PARAMS_FORMAT, "cls", "", 2)   # as made, never a default
    listed = {f["path"] for f in json.loads((bundle / "RELEASE.json").read_text("utf-8"))["files"]}
    assert {pi.REGISTER_PATH, "research-profile/profile.json"} <= listed   # so the disclosure pre-check read them
    v = json.loads((product_build["root"] / "S9" / "VERIFY.json").read_text("utf-8"))["expected_activation"]
    assert v["components"]["PROVISION_MEANING_PACK"]["input_state"] == "MISSING" and v["result"] == "ACTIVE_DEGRADED"   # never claimed as checked


def test_a_site_receives_the_register_and_profile_with_the_generation(product_build, tmp_path):
    from mimamsa_contract.trust import parse_trust_list
    from mimamsa_importer import configure_site, import_release

    s8, site = product_build["root"] / "S8", tmp_path / "site"
    configure_site(site, exclusion_channel="none")
    trust = parse_trust_list(json.loads((s8 / "dev-trust" / "trust_list.json").read_text("utf-8")))
    res = import_release(s8 / "bundle", site, trust_list=trust, mode="development")
    assert res.activated, res.refused_reasons
    gdir = site / "generations" / res.release_id
    want = {pi.REGISTER_PATH: "register.json", "research-profile/profile.json": "wp.json", "research-profile/facts.json": "facts.json",
            "research-profile/remedies.json": "remedies.json", f"{pi.MEANING_DIR}/meaning.mvs": "meaning-x.mvs", f"{pi.MEANING_DIR}/batches.json": "groups.json"}
    assert {r: sha((gdir / r).read_bytes()) for r in want} == {r: sha((product_build["dir"] / f).read_bytes()) for r, f in want.items()}
    known = json.loads((gdir / "generation.json").read_text("utf-8"))["c16"]["knowledge_release"]
    assert set(known["product"]) == {r for r in want if not r.startswith("accelerators/")}


def test_a_repeat_build_gives_the_same_bytes(product_build, tmp_path, mirror, dev_key, accel_tool):
    run_build(product_build["spec"], tmp_path, mirror=mirror, dev_key=dev_key, accel=accel_tool, apply_budget=False, product=product_build["dir"])
    one, two = (r / "S8" / "bundle" / "SHA256SUMS" for r in (product_build["root"], tmp_path / product_build["spec"]["output_dir"]))
    assert one.read_bytes() == two.read_bytes()


def test_a_2_2_release_without_the_product_says_so():
    spec = load_spec()
    assert pi.accounting(spec, set()) == [] and pi.load_pinned(spec, None) is None
    spec["inputs"]["contracts"]["corpus"] = "mimamsa-corpus-contract/2.2"
    assert [a["status"] for a in pi.accounting(spec, set())] == ["NOT_APPLICABLE"] * 3


def _omit(*names):
    return lambda p: p["omit"].extend(names)


@pytest.mark.parametrize("change, part", [
    (lambda p: p["plan"].update(owner_decision=" "), "owner decision"),
    (lambda p: p["plan"].update(extra=1), "is not"),
    (_omit("register", "profile", "meaning"), "names no component"),
    (_omit("register"), "needs the register"),
    (_omit("meaning"), "needs the meaning"),
    (lambda p: p["register"].update(format="other/1"), "unknown format"),
    (lambda p: p["register_pin"].update(entries=2), "declared number"),
    (lambda p: p["register_pin"].update(not_applied={"QUOTE_PERMISSION_CONFLICT": 2}), "refused register entries"),
    (lambda p: p["profile"].update(format="other/1"), "is not mimamsa-research-profile"),
    (lambda p: p["profile"]["tables"]["facts"].update(file="../facts.json"), "plain file name"),
    (lambda p: p["profile"]["tables"]["facts"].update(sha256="0" * 64), "does not hash"),
    (lambda p: p["profile"]["tables"]["facts"].update(file="absent.json"), "missing"),
    (lambda p: p.update(vectors=p["vectors"][:-1] + b"x"), "trailer"),
    (lambda p: p["meaning_pin"].update(model_sha256="1" * 64), "EMBEDDER"),
    (lambda p: p["meaning_pin"].update(max_tokens=True), "max_tokens"),
    (lambda p: p["meaning_pin"].update(pooling="last"), "pooling"),
    (_omit("batches_sha256"), "missing or unknown fields"),
    (lambda p: p["meaning_pin"].update(batches_sha256="0" * 64), "does not hash"),
    (lambda p: p["batches"].update(format="other/1"), "is not mimamsa-embedding-batches"),
    (lambda p: p["batches"].update(max_tokens=128), "another model or length"),
    (lambda p: p["batches"]["batches"].pop(), "in no group"),
    (lambda p: p["batches"]["batches"].append(["01" * 16]), "another group"),
    (lambda p: p["batches"]["batches"].append(["09" * 16]), "unknown text"),
    (lambda p: p["batches"]["batches"].append([]), "empty"),
    (lambda p: p["batches"]["others"].update({"09" * 16: {"doc": "d", "why": "w", "text": "t"}}), "listed under"),
    (lambda p: p["batches"]["others"].update({sha(f"{E5}|256|t".encode())[:32]: {"doc": "d", "why": "", "text": "t"}}), "why it left"),
    (lambda p: p["batches"]["others"].update({sha(f"{E5}|256|t".encode())[:32]: {"doc": "d", "why": "w", "text": "t"}}), "too many"),
    (lambda p: p["meaning_pin"].pop("passage_prefix"), "missing or unknown fields"),
    (lambda p: p["meaning_pin"].update(tokenizer_sha256=None), "tokenizer"),
])
def test_a_faulty_product_folder_is_refused(tmp_path, change, part):
    spec, d = folder(tmp_path, change)
    with pytest.raises(BuildRefused) as e:
        pi.load_pinned(spec, d)
    assert part in e.value.message


def test_the_folder_and_the_pin_go_together(tmp_path):
    spec, d = folder(tmp_path)
    for s, f, code in ((spec, None, "BUILD_INPUT_MISSING"), (load_spec(), d, "BUILD_INPUT_UNPINNED")):
        with pytest.raises(BuildRefused) as e:
            pi.load_pinned(s, f)
        assert e.value.code == code
    (d / pi.PLAN).write_bytes(b"{}")
    with pytest.raises(BuildRefused) as e:
        pi.load_pinned(spec, d)
    assert e.value.code == "BUILD_INPUT_HASH"


def test_an_older_contract_or_a_delta_is_refused(tmp_path):
    spec, _ = folder(tmp_path)
    assert pi.support_issues(spec) == []
    spec["inputs"]["contracts"]["corpus"] = "mimamsa-corpus-contract/2.1"
    spec["release"]["base_mode"] = "DELTA"
    assert [i["code"] for i in stages.spec_support_issues(spec)].count("BUILD_UNSUPPORTED") == 2


def test_the_record_of_embedding_groups_is_optional(tmp_path):
    spec, d = folder(tmp_path, _omit("batches", "batches_sha256"))
    assert f"{pi.MEANING_DIR}/batches.json" not in pi.load_pinned(spec, d)["files"]
