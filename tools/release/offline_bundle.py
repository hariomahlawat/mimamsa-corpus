#!/usr/bin/env python3
"""Assemble and verify Mimamsa offline deployment bundles (docs/release/OFFLINE_DISTRIBUTION_STANDARD.md).

  offline_bundle.py assemble --spec <spec.json> --out <dir> [--allow-incomplete]
  offline_bundle.py verify   --bundle <dir>

Assembly only COPIES accepted artefacts (byte-identical) and never rebuilds. Every input is checked against its pinned
identity and its own manifest while it is copied; the copy is re-verified; an exclusion scan refuses private keys,
credentials, protected evaluation material and restricted stores. Output: BUNDLE.json + SHA256SUMS; the bundle
identity is sha256(SHA256SUMS). The output is built in a staging folder and renamed into place only on success.
"""
import argparse, datetime, hashlib, json, os, re, shutil, stat, sys

FORMAT = "mimamsa-offline-bundle/1"
CHUNK = 4 << 20
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))

# §6 of the standard: never in a bundle
BAD_NAME = re.compile(r"(?i)(^|[\\/])(secrets?|private[-_ ]?miml[-_ ]?store|mimamsa-protected-eval|protected[-_ ]?eval)([\\/]|$)"
                      r"|\.(pw|key|pfx|p12|env|pem|kdbx|snk|dump|pgdump|sql|bak|backup|mbk)$|(^|[\\/])\.env|id_(rsa|ed25519)|private[-_]?key")
# a PEM private key is the header FOLLOWED BY key material (optionally after RFC 1421 headers such as Proc-Type);
# a header string alone (library code that parses keys) is not a key
BAD_CONTENT = [re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----\r?\n(?:[A-Za-z-]+:[^\r\n]*\r?\n)*(?:\r?\n)?[A-Za-z0-9+/=]{40,}"), re.compile(rb"\bhf_[A-Za-z0-9]{30,}"),
               re.compile(rb"\bgh[pousr]_[A-Za-z0-9]{30,}"), re.compile(rb"(?i)Mimamsa-Protected-Eval"),
               # a literal password inside a connection string (";Password=value"); a variable, placeholder or keyword
               # argument ("password=args.password") is not a value
               re.compile(rb"(?i);\s*(?:Password|Pwd)\s*=\s*[^$;\"'\s<{%]{6,}")]
SCAN_CHUNK = 16 << 20
SCAN_OVERLAP = 4096
ARCHIVE_EXT = {".zip", ".whl"}
SCAN_SKIP_EXT = {".pdf", ".onnx", ".data", ".bin", ".dll", ".exe", ".msi", ".png", ".jpg", ".woff", ".woff2", ".ttf", ".bcmap", ".pfb", ".pyd"}


class Refused(Exception):
    pass


def now():
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat()


def sha_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(CHUNK), b""):
            h.update(b)
    return h.hexdigest()


def copy_hash(src, dst):
    """Copy src to a NEW dst (exclusive create) and return the sha256 of the bytes copied."""
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    h = hashlib.sha256()
    with open(src, "rb") as fi, open(dst, "xb") as fo:
        for b in iter(lambda: fi.read(CHUNK), b""):
            h.update(b); fo.write(b)
    shutil.copystat(src, dst)
    return h.hexdigest()


def read_sums(path):
    """SHA256SUMS lines '<hex> *<path>' or '<hex>  <path>' (LF or CRLF) -> {relpath: hex}."""
    out = {}
    with open(path, "rb") as f:
        for raw in f.read().decode("utf-8").splitlines():
            if not raw.strip():
                continue
            m = re.match(r"^([0-9a-f]{64}) [ *](.+)$", raw.strip())
            if not m:
                raise Refused(f"{path}: malformed line {raw[:80]!r}")
            out[m.group(2).replace("\\", "/")] = m.group(1)
    return out


def walk(root):
    for dp, dn, fn in os.walk(root):
        dn.sort()
        for f in sorted(fn):
            p = os.path.join(dp, f)
            if os.path.islink(p):
                raise Refused(f"symbolic link in input: {p}")
            yield os.path.relpath(p, root).replace("\\", "/")


def real(p):
    return os.path.normcase(os.path.realpath(os.path.abspath(p)))


def inside(child, parent):
    c, p = real(child), real(parent)
    return c == p or c.startswith(p.rstrip("\\/") + os.sep)


# ------------------------------------------------------------------------------------------------- components
def copy_tree_component(c, stage, file_hashes):
    """A directory with its own SHA256SUMS: identity = sha256(SHA256SUMS). Extra files (outside SHA256SUMS) must be pinned."""
    src, dst = c["source"], os.path.join(stage, c["path"])
    sums_name = c.get("manifest", "SHA256SUMS")
    ident = sha_file(os.path.join(src, sums_name))
    if ident != c["identity"]:
        raise Refused(f"{c['name']}: {sums_name} sha256 {ident} != pinned {c['identity']}")
    listed = read_sums(os.path.join(src, sums_name))
    extras = c.get("extra_files", {})
    present = set(walk(src))
    expected = set(listed) | set(extras) | {sums_name}
    if present != expected:
        raise Refused(f"{c['name']}: file set differs from manifest: missing {sorted(expected - present)[:5]} unlisted {sorted(present - expected)[:5]}")
    nbytes = 0
    for rel in sorted(present):
        got = copy_hash(os.path.join(src, rel), os.path.join(dst, rel))
        want = listed.get(rel) or extras.get(rel) or (ident if rel == sums_name else None)
        if got != want:
            raise Refused(f"{c['name']}: {rel} sha256 {got} != {want}")
        file_hashes[f"{c['path']}/{rel}"] = got
        nbytes += os.path.getsize(os.path.join(dst, rel))
    return {"name": c["name"], "path": c["path"], "kind": "tree", "identity": ident, "identity_basis": f"sha256({sums_name})",
            "extra_files": dict(sorted(extras.items())),
            "files": len(present), "bytes": nbytes, **({k: c[k] for k in ("release_id", "commit", "tag", "note") if k in c})}


CRLF_SUFFIXES = (".cmd", ".bat")   # parsed by cmd.exe; mirrors .gitattributes "*.cmd text eol=crlf"


def committed_bytes(commit, path):
    """A repository file's committed blob, converted by this tool alone: batch files get CRLF, everything else is the
    stored bytes. No git filter or attribute runs, so no user or machine setting (core.autocrlf, core.attributesFile,
    info/attributes, filter drivers) can change the shipped bytes or the bundle identity (R1.1 5.7)."""
    import subprocess
    b = subprocess.run(["git", "-C", REPO, "cat-file", "blob", f"{commit}:{path}"], capture_output=True, check=True,
                       env=dict(os.environ, MSYS_NO_PATHCONV="1")).stdout
    if path.lower().endswith(CRLF_SUFFIXES):
        b = b.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    return b


def copy_files_component(c, stage, file_hashes):
    """Individually pinned files {dest_rel: {source, sha256}}: identity = sha256 of the sorted 'sha  rel' lines.
    With "commit" (R1.1 5.7), repository-relative sources are read from that commit, not the working tree."""
    import subprocess
    lines, nbytes = [], 0
    commit = None
    if c.get("commit"):
        commit = subprocess.run(["git", "-C", REPO, "rev-parse", "--verify", c["commit"] + "^{commit}"], capture_output=True, text=True, check=True).stdout.strip()
    for rel, f in sorted(c["files"].items()):
        src = f["source"] if os.path.isabs(f["source"]) else os.path.join(REPO, f["source"])
        dst = os.path.join(stage, c["path"], rel)
        if commit and not os.path.isabs(f["source"]):
            b = committed_bytes(commit, f["source"].replace("\\", "/"))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, "xb") as o:   # exclusive, as copy_hash: a destination two components claim is refused
                o.write(b)
            got = hashlib.sha256(b).hexdigest()
            if f.get("sha256") and got != f["sha256"]:
                raise Refused(f"{c['name']}: {rel} sha256 {got} != pinned {f['sha256']}")
            file_hashes[rel if c["path"] in ("", ".") else f"{c['path']}/{rel}"] = got
            lines.append(f"{got}  {rel}\n")
            nbytes += len(b)
            continue
        got = copy_hash(src, dst)
        if f.get("sha256") and got != f["sha256"]:
            raise Refused(f"{c['name']}: {rel} sha256 {got} != pinned {f['sha256']}")
        file_hashes[rel if c["path"] in ("", ".") else f"{c['path']}/{rel}"] = got
        lines.append(f"{got}  {rel}\n")
        nbytes += os.path.getsize(src)
    ident = hashlib.sha256("".join(lines).encode()).hexdigest()
    return {"name": c["name"], "path": c["path"], "kind": "files", "identity": ident, "identity_basis": "sha256(sorted file list)",
            "files": len(lines), "bytes": nbytes, **({"commit": commit} if commit else {})}


def git_component(c, stage, file_hashes):
    """Committed source at an accepted commit (git archive; no build): identity = commit + the tree/blob ids of the paths."""
    import subprocess, tarfile, io
    commit = subprocess.run(["git", "-C", REPO, "rev-parse", "--verify", c["commit"] + "^{commit}"], capture_output=True, text=True, check=True).stdout.strip()
    if c.get("commit_sha") and commit != c["commit_sha"]:
        raise Refused(f"{c['name']}: {c['commit']} resolves to {commit}, pinned {c['commit_sha']}")
    ids = []
    for p in c["paths"]:
        oid = subprocess.run(["git", "-C", REPO, "rev-parse", f"{commit}:{p}"], capture_output=True, text=True, check=True,
                             env=dict(os.environ, MSYS_NO_PATHCONV="1")).stdout.strip()
        ids.append(f"{oid}  {p}")
    # no autocrlf or eol conversion: the archived bytes are the committed blobs whose ids form the identity
    tar = subprocess.run(["git", "-C", REPO, "-c", "core.autocrlf=false", "-c", "core.eol=lf", "archive", "--format=tar", commit, "--", *c["paths"]],
                         capture_output=True, check=True).stdout
    n, nbytes = 0, 0
    with tarfile.open(fileobj=io.BytesIO(tar)) as tf:
        for m in tf.getmembers():
            if not m.isfile():
                if m.isdir() or m.type == tarfile.XGLTYPE or m.type == tarfile.XHDTYPE:
                    continue
                raise Refused(f"{c['name']}: non-regular entry {m.name}")
            if any(seg in ("", ".", "..") for seg in m.name.split("/")) or m.name.startswith("/") or ":" in m.name:
                raise Refused(f"{c['name']}: unsafe archive path {m.name!r}")
            if "__pycache__" in m.name:
                continue
            data = tf.extractfile(m).read()
            dst = os.path.join(stage, c["path"], *m.name.split("/"))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, "xb") as f:
                f.write(data)
            file_hashes[f"{c['path']}/{m.name}"] = hashlib.sha256(data).hexdigest()
            n += 1; nbytes += len(data)
    ident = hashlib.sha256(("commit " + commit + "\n" + "\n".join(ids) + "\n").encode()).hexdigest()
    return {"name": c["name"], "path": c["path"], "kind": "git", "identity": ident, "identity_basis": "sha256(commit + path object ids)",
            "commit": commit, "objects": ids, "files": n, "bytes": nbytes, **({"tag": c["tag"]} if "tag" in c else {})}


def prerequisites_component(c, stage, file_hashes, allow_incomplete):
    src = c["source"]
    spec = json.load(open(os.path.join(src, "PREREQUISITES.json"), encoding="utf-8")) if os.path.exists(os.path.join(src, "PREREQUISITES.json")) else {"items": []}
    items, missing = [], []
    for it in c["required"]:
        entry = next((x for x in spec["items"] if x["name"] == it["name"]), None)
        p = os.path.join(src, entry["file"]) if entry else None
        if not entry or not os.path.exists(p):
            missing.append(it["name"]); items.append({**it, "status": "MISSING"}); continue
        if os.path.isdir(p):
            lines = []
            for rel in walk(p):
                got = copy_hash(os.path.join(p, rel), os.path.join(stage, c["path"], entry["file"], rel))
                file_hashes[f"{c['path']}/{entry['file']}/{rel}"] = got
                lines.append(f"{got}  {rel}\n")
            got = hashlib.sha256("".join(lines).encode()).hexdigest()
        else:
            got = copy_hash(p, os.path.join(stage, c["path"], entry["file"]))
            file_hashes[f"{c['path']}/{entry['file']}"] = got
        if got != entry["sha256"]:
            raise Refused(f"prerequisite {it['name']}: {entry['file']} sha256 {got} != recorded {entry['sha256']}")
        items.append({**it, **entry, "status": "PRESENT"})
    if missing and not allow_incomplete:
        raise Refused(f"missing prerequisites {missing}: obtain them (owner-approved download) or pass --allow-incomplete")
    pj = os.path.join(stage, c["path"], "PREREQUISITES.json")
    os.makedirs(os.path.dirname(pj), exist_ok=True)
    with open(pj, "x", encoding="utf-8", newline="\n") as f:
        json.dump({"format": "mimamsa-prerequisites/1", "items": items}, f, indent=1); f.write("\n")
    file_hashes[f"{c['path']}/PREREQUISITES.json"] = sha_file(pj)
    ident = hashlib.sha256(json.dumps(items, sort_keys=True).encode()).hexdigest()
    return {"name": c["name"], "path": c["path"], "kind": "prerequisites", "identity": ident, "identity_basis": "sha256(items)",
            "files": len([i for i in items if i["status"] == "PRESENT"]) + 1, "missing": missing}, items


def remove_tree(path):
    """Remove an own staging tree. Inputs such as the accepted package are stored read-only and copies keep the
    attribute, which plain rmtree cannot delete on Windows: clear it and retry. Anything left is reported."""
    def clear_and_retry(func, p, _exc):
        os.chmod(p, stat.S_IWRITE)
        func(p)
    if os.path.exists(path):
        shutil.rmtree(path, onerror=clear_and_retry)
    return not os.path.exists(path)


def _scan_stream(f):
    """True if any content pattern occurs; files of any size are read in overlapping chunks (none is skipped)."""
    tail = b""
    for b in iter(lambda: f.read(SCAN_CHUNK), b""):
        buf = tail + b
        if any(rx.search(buf) for rx in BAD_CONTENT):
            return True
        tail = buf[-SCAN_OVERLAP:]
    return False


def exclusion_scan(stage):
    import zipfile
    bad = []
    for rel in walk(stage):
        if BAD_NAME.search(rel):
            bad.append(("name", rel)); continue
        p = os.path.join(stage, rel)
        ext = os.path.splitext(rel)[1].lower()
        if ext in ARCHIVE_EXT:
            # archives shipped as prerequisites (Python runtime, wheels): member names and text members are scanned
            if not zipfile.is_zipfile(p):
                bad.append(("unreadable-archive", rel)); continue      # fail closed: an archive that cannot be scanned
            with zipfile.ZipFile(p) as z:
                for m in z.infolist():
                    if BAD_NAME.search(m.filename):
                        bad.append(("name-in-archive", f"{rel}!{m.filename}")); continue
                    if m.is_dir() or os.path.splitext(m.filename)[1].lower() in SCAN_SKIP_EXT:
                        continue
                    with z.open(m) as f:
                        if _scan_stream(f):
                            bad.append(("content-in-archive", f"{rel}!{m.filename}"))
            continue
        if ext in SCAN_SKIP_EXT:
            continue
        with open(p, "rb") as f:
            if _scan_stream(f):
                bad.append(("content", rel))
    return bad


# ------------------------------------------------------------------------------------------------- commands
def substitute(x, roots):
    if isinstance(x, str):
        for k, v in roots.items():
            x = x.replace(f"<{k}>", v)
        if re.search(r"<[A-Z]+>", x):
            raise Refused(f"unresolved placeholder in spec value {x!r}: pass --root NAME=PATH")
        return x
    if isinstance(x, list):
        return [substitute(i, roots) for i in x]
    if isinstance(x, dict):
        return {k: substitute(v, roots) for k, v in x.items()}
    return x


def library_fit():
    """app/kbuild/mimamsa_kbuild/library_fit.py, loaded by its path (this tool runs isolated)."""
    import importlib.util
    s = importlib.util.spec_from_file_location("library_fit", os.path.join(REPO, "app", "kbuild", "mimamsa_kbuild", "library_fit.py"))
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
    return m


def check_library_fit(stage):
    """The carried program and the carried library belong together (a repair and the corrected pages it needs). Runs before an
    unchanged component is taken out of an update, so an update is judged by what the site will hold."""
    def held(*names):
        return [os.path.join(stage, r) for r in walk(stage) if ("/" + r).endswith(tuple("/" + n for n in names))]
    own = held("library_fit.json")
    texts = held("data/derived_text.jsonl", "records/derived_text.jsonl")   # the signed release media; an imported library
    if len(own) > 1 or len(texts) > 1:
        raise Refused("library fit: more than one library or list of repairs in the bundle")
    fit = library_fit()
    with open(os.path.join(REPO, *fit.RULES.split("/")), "rb") as f:
        here = f.read()
    if own:   # the program's own list says which repairs it has
        with open(own[0], "rb") as f:
            carried = fit.load(f.read())
    if not texts:
        if own:
            raise Refused("library fit: the program needs corrected pages and the bundle names no library to check")
        return
    known = {r["id"]: r for r in fit.load(here)}
    if own:
        known.update({r["id"]: r for r in carried})
    with open(texts[0], encoding="utf-8") as f:
        found = fit.check(list(known.values()), {r["id"] for r in carried} if own else set(), (json.loads(x) for x in f if x.strip()))
    if found:
        raise Refused(f"library fit: {len(found)} findings, first {found[0]}")


def assemble(o):
    roots = dict(r.split("=", 1) for r in (o.root or []))
    spec = substitute(json.load(open(o.spec, encoding="utf-8")), roots)
    out = os.path.abspath(o.out)
    if os.path.exists(out):
        raise Refused(f"output exists: {out}")
    for c in spec["components"]:
        if "source" in c and inside(out, c["source"]):
            raise Refused(f"output {out} is inside input {c['source']}")
    base = None
    if spec["kind"] == "update":
        base = json.load(open(spec["base_bundle_json"], encoding="utf-8"))
        if base.get("format") != FORMAT:
            raise Refused("base is not a mimamsa-offline-bundle/1 BUNDLE.json")
        base_sums = os.path.join(os.path.dirname(os.path.abspath(spec["base_bundle_json"])), "SHA256SUMS")
        if read_sums(base_sums).get("BUNDLE.json") != sha_file(spec["base_bundle_json"]):
            raise Refused("base BUNDLE.json does not match its bundle's SHA256SUMS")
        base_bundle_id = sha_file(base_sums)
    stage = out + ".staging"
    if os.path.exists(stage):
        raise Refused(f"staging folder exists (an earlier run failed?): {stage}")
    os.makedirs(stage)
    file_hashes, comps, prereq_items = {}, [], []
    try:
        base_ids = {c["name"]: c["identity"] for c in (base or {}).get("components", [])}
        base_extras = {c["name"]: c.get("extra_files", {}) for c in (base or {}).get("components", [])}
        for c in spec["components"]:
            if c["type"] == "tree":
                r = copy_tree_component(c, stage, file_hashes)
            elif c["type"] == "files":
                r = copy_files_component(c, stage, file_hashes)
            elif c["type"] == "git":
                r = git_component(c, stage, file_hashes)
            elif c["type"] == "prerequisites":
                r, prereq_items = prerequisites_component(c, stage, file_hashes, o.allow_incomplete)
            else:
                raise Refused(f"unknown component type {c['type']}")
            comps.append(r)
        check_library_fit(stage)
        for i, (c, r) in enumerate(zip(spec["components"], comps)):
            # update bundles carry only what changed; setup tools and documents are always carried (update_policy always)
            # unchanged = same identity AND same extra files (a re-signed corpus keeps SHA256SUMS but not its .sig)
            if base and c["path"] not in ("", ".") and c.get("update_policy", "if_changed") == "if_changed" \
                    and base_ids.get(c["name"]) == r["identity"] and base_extras.get(c["name"], {}) == r.get("extra_files", {}):
                if not remove_tree(os.path.join(stage, c["path"])):   # copies of read-only accepted inputs
                    raise Refused(f"could not remove the unchanged {c['name']} copy from staging")
                for k in [k for k in file_hashes if k.startswith(c["path"] + "/")]:
                    del file_hashes[k]
                # the extra-file pins (e.g. SHA256SUMS.sig) stay in the record: a later update compares against them
                comps[i] = {"name": c["name"], "path": None, "identity": r["identity"], "extra_files": r.get("extra_files", {}),
                            "unchanged_from_base": True}
        bad = exclusion_scan(stage)
        if bad:
            raise Refused(f"exclusion scan: {bad[:10]}")
        incomplete = [m for c in comps for m in c.get("missing", [])]
        bundle = {
            "format": FORMAT, "release": spec["release"], "kind": spec["kind"], "platform": "win-x64",
            "status": "INCOMPLETE (do not issue)" if incomplete else "COMPLETE",
            "assembled_at": now(), "assembled_from_spec": os.path.relpath(o.spec, REPO).replace("\\", "/") if inside(o.spec, REPO) else os.path.basename(o.spec),
            "components": comps, "prerequisites": prereq_items, "signing": spec["signing"], "qualification": spec["qualification"],
            # what the carried application supports (e.g. activation-pipe-maintenance-identity, R1.1 5.6); only when
            # the spec names it, so earlier specs assemble unchanged
            **({"capabilities": list(spec["capabilities"])} if "capabilities" in spec else {}),
            "restrictions": spec["restrictions"],
            "excluded_and_scanned": ["private keys", "credentials and password files", "protected evaluation material",
                                     "private MIML store and restricted-register content", "database dumps and site data",
                                     "literal connection-string passwords", "members of zip and wheel archives"],
            "applies_to": None if not base else {"bundle_id": base_bundle_id, "release": base["release"],
                                                 "components": {c["name"]: c["identity"] for c in base["components"]}},
            "rebuilt_anything": False,
        }
        bj = os.path.join(stage, "BUNDLE.json")
        with open(bj, "x", encoding="utf-8", newline="\n") as f:
            json.dump(bundle, f, indent=1); f.write("\n")
        file_hashes["BUNDLE.json"] = sha_file(bj)
        present = set(walk(stage))
        if present != set(file_hashes):
            raise Refused(f"staging file set mismatch: {sorted(present ^ set(file_hashes))[:5]}")
        # re-verify every copied byte before sealing
        for rel, want in file_hashes.items():
            if sha_file(os.path.join(stage, rel)) != want:
                raise Refused(f"post-copy verification failed: {rel}")
        sums = "".join(f"{h} *{r}\n" for r, h in sorted(file_hashes.items()))
        with open(os.path.join(stage, "SHA256SUMS"), "x", encoding="ascii", newline="\n") as f:
            f.write(sums)
        bundle_id = hashlib.sha256(sums.encode("ascii")).hexdigest()
        os.rename(stage, out)
    except BaseException:
        if not remove_tree(stage):
            print(f"WARNING: staging folder could not be removed: {stage}", file=sys.stderr)
        raise
    print(json.dumps({"ok": True, "bundle": out, "bundle_id": bundle_id, "status": bundle["status"], "files": len(file_hashes) + 1,
                      "components": [(c["name"], c.get("identity", "")[:12], c.get("unchanged_from_base", False)) for c in comps],
                      "incomplete": incomplete}))


def verify(o):
    b = os.path.abspath(o.bundle)
    sums = read_sums(os.path.join(b, "SHA256SUMS"))
    present = set(walk(b)) - {"SHA256SUMS"}
    bad = [r for r, h in sums.items() if r not in present or sha_file(os.path.join(b, r)) != h]
    extra = sorted(present - set(sums))
    meta = json.load(open(os.path.join(b, "BUNDLE.json"), encoding="utf-8"))
    comp_bad = []
    for c in meta["components"]:
        if c.get("kind") == "tree":
            sub = os.path.join(b, c["path"])
            m = c["identity_basis"][len("sha256("):-1]
            if sha_file(os.path.join(sub, m)) != c["identity"]:
                comp_bad.append(c["name"])
                continue
            inner = read_sums(os.path.join(sub, m))
            if any(sha_file(os.path.join(sub, r)) != h for r, h in inner.items()):
                comp_bad.append(c["name"])
    bundle_id = sha_file(os.path.join(b, "SHA256SUMS"))
    ok = not bad and not extra and not comp_bad
    print(json.dumps({"ok": ok, "bundle_id": bundle_id, "status": meta["status"], "kind": meta["kind"], "release": meta["release"],
                      "files": len(sums) + 1, "mismatch": bad[:20], "unlisted": extra[:20], "component_failures": comp_bad}))
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    a = sp.add_parser("assemble"); a.add_argument("--spec", required=True); a.add_argument("--out", required=True)
    a.add_argument("--allow-incomplete", action="store_true")
    a.add_argument("--root", action="append", help="NAME=PATH for <NAME> placeholders in the spec")
    v = sp.add_parser("verify"); v.add_argument("--bundle", required=True)
    o = ap.parse_args()
    try:
        if o.cmd == "assemble":
            assemble(o); return 0
        return verify(o)
    except Refused as e:
        print(json.dumps({"ok": False, "refused": str(e)})); return 2


if __name__ == "__main__":
    sys.exit(main())
