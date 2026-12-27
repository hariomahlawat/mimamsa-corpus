"""R1 release-media inventory: disposes every file of a frozen offline package by origin, type and notice.

    python -I tools/release/r1_media_inventory.py --package <pkg dir> --nuget <global-packages dir> --out <dir>

Read-only on the package. Writes MEDIA_INVENTORY.json (one row per file, plus host prerequisites derived from the
shipped binaries), THIRD_PARTY_NOTICES.md (licence texts from the exact NuGet packages, or verbatim from the pinned
upstream revision in tools/release/upstream_licences/ where a package carries none) and SHA256SUMS of the two.
Exit 2 (nothing written) if --out is in, equal to or aliases the package (symlinks, junctions, existing-file aliases).
Each row: path, sha256, bytes, kind, origin, evidence, licence, text_scannable. Exit 1 if any file is left undisposed
or any third-party binary does not byte-match its declared NuGet package.
"""
import argparse, gzip, hashlib, json, os, re, stat, sys, tempfile, xml.etree.ElementTree as ET
try:
    import brotli  # optional
except ImportError:
    brotli = None
import subprocess


def brotli_decompress(path):
    """Brotli via the brotli module, else via .NET BrotliStream in PowerShell 7 (no extra install)."""
    if brotli:
        return brotli.decompress(open(path, "rb").read())
    ps = ("$i=[IO.File]::OpenRead($args[0]);$b=New-Object IO.Compression.BrotliStream($i,[IO.Compression.CompressionMode]::Decompress);"
          "$o=[Console]::OpenStandardOutput();$b.CopyTo($o);$o.Flush();$b.Dispose();$i.Dispose()")
    q = path.replace("'", "''")
    r = subprocess.run(["pwsh", "-NoProfile", "-NonInteractive", "-Command", ps.replace("$args[0]", "'" + q + "'")],
                       capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode(errors="replace")[:200])
    return r.stdout

def sha(p, algo="sha256"):
    h = hashlib.new(algo)
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()

TEXT_EXT = {".js", ".mjs", ".css", ".html", ".json", ".md", ".ps1", ".config", ".jinja", ""}
OPAQUE = {".dll": "managed or native library", ".exe": "application host", ".pdb": "debug symbols",
          ".lib": "native import library", ".onnx": "model weights", ".wasm": "WebAssembly module",
          ".ttf": "font", ".pfb": "font", ".bcmap": "binary CMap", ".icc": "colour profile",
          ".br": "Brotli-compressed twin", ".gz": "gzip-compressed twin"}

HERE = os.path.dirname(os.path.abspath(__file__))
OUTPUT_NAMES = ("MEDIA_INVENTORY.json", "THIRD_PARTY_NOTICES.md", "SHA256SUMS")
FILE_ATTRIBUTE_REPARSE_POINT = 0x400


class GuardError(Exception):
    pass


def _real(path):
    """Canonical real path: resolves symlinks, junctions and 8.3 names of the deepest existing ancestor."""
    path = os.path.abspath(path)
    rest = []
    while not os.path.lexists(path):
        parent = os.path.dirname(path)
        if parent == path:
            break
        rest.append(os.path.basename(path)); path = parent
    real = os.path.realpath(path, strict=False)
    for part in reversed(rest):
        real = os.path.join(real, part)
    return os.path.normcase(os.path.normpath(real))


def _within(child, parent):
    return child == parent or child.startswith(parent.rstrip("\\/") + os.sep)


def _is_reparse(path):
    try:
        st = os.lstat(path)
    except OSError:
        return False
    return os.path.islink(path) or bool(getattr(st, "st_file_attributes", 0) & FILE_ATTRIBUTE_REPARSE_POINT)


def guard_output(pkg, out, pkg_ids=None):
    """Refuse an output location in, equal to, or aliasing the input package; checked before anything is written.

    Rejects: out equal to or below the package (after resolving symlinks, junctions, case and 8.3 names); any
    existing component of `out` that resolves into the package; an existing output file that is a symlink or other
    reparse point, has more than one hard link, resolves into the package, or is the same file as any package file."""
    real_pkg = _real(pkg)
    real_out = _real(out)
    if _within(real_out, real_pkg):
        raise GuardError(f"output location resolves inside the input package ({real_out})")
    probe = os.path.abspath(out)
    while True:  # every existing ancestor, link or not, must not resolve into the package
        if os.path.lexists(probe) and _within(_real(probe), real_pkg):
            raise GuardError(f"output path component {probe} resolves inside the input package")
        parent = os.path.dirname(probe)
        if parent == probe:
            break
        probe = parent
    for name in OUTPUT_NAMES:
        f = os.path.join(out, name)
        if not os.path.lexists(f):
            continue
        if _is_reparse(f):
            raise GuardError(f"existing output file {f} is a symbolic link or reparse point")
        st = os.stat(f)
        if st.st_nlink > 1:
            raise GuardError(f"existing output file {f} has {st.st_nlink} hard links (possible alias)")
        if _within(_real(f), real_pkg):
            raise GuardError(f"existing output file {f} resolves inside the input package")
        if pkg_ids is not None and (st.st_dev, st.st_ino) in pkg_ids:
            raise GuardError(f"existing output file {f} is the same file as a package file")


def package_file_ids(pkg):
    ids = set()
    for dp, dn, fn in os.walk(pkg):
        for f in fn:
            st = os.stat(os.path.join(dp, f)); ids.add((st.st_dev, st.st_ino))
    return ids


def write_atomic(out, name, data):
    """Publish `data` as out/name without ever opening a pre-existing file for writing.

    tempfile.mkstemp creates a NEW file with O_CREAT|O_EXCL (plus O_NOINHERIT/O_BINARY on Windows) under a random
    name in the validated output directory, so a pre-planted file, hard link, symlink or junction at any name cannot
    be opened or written through. The temporary is checked to be a fresh single-link regular file, written, flushed
    and fsynced, then atomically renamed over the destination entry (os.replace replaces the directory entry; it
    never writes into the old target). The temporary is removed on any failure."""
    fd, tmp = tempfile.mkstemp(prefix=f".{name}.", suffix=".tmp", dir=out)
    try:
        st = os.fstat(fd)
        if st.st_nlink != 1 or not stat.S_ISREG(st.st_mode) or st.st_size != 0:
            raise GuardError(f"temporary file {tmp} is not a fresh single-link regular file")
        with os.fdopen(fd, "wb") as fh:
            fd = None
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, os.path.join(out, name))
        tmp = None
    finally:
        if fd is not None:
            os.close(fd)
        if tmp is not None and os.path.lexists(tmp):
            os.unlink(tmp)


def pe_imports(path):
    """Imported DLL names of a PE file (import directory only), or None if not a native PE with imports."""
    import struct
    b = open(path, "rb").read()
    if b[:2] != b"MZ":
        return None
    pe = struct.unpack_from("<I", b, 0x3C)[0]
    if b[pe:pe + 4] != b"PE\0\0":
        return None
    nsec = struct.unpack_from("<H", b, pe + 6)[0]; optsz = struct.unpack_from("<H", b, pe + 20)[0]
    opt = pe + 24; magic = struct.unpack_from("<H", b, opt)[0]
    dd = opt + (112 if magic == 0x20B else 96)
    imp_rva = struct.unpack_from("<I", b, dd + 8)[0]
    clr_rva = struct.unpack_from("<I", b, dd + 14 * 8)[0]
    secs = []
    for i in range(nsec):
        o = opt + optsz + 40 * i
        vs, va, rs, rp = struct.unpack_from("<IIII", b, o + 8)  # VirtualSize, VirtualAddress, SizeOfRawData, PointerToRawData
        secs.append((va, max(vs, rs), rp))
    def off(rva):
        for va, sz, rp in secs:
            if va <= rva < va + sz:
                return rva - va + rp
        return None
    names = []
    o = off(imp_rva) if imp_rva else None
    while o is not None and o + 20 <= len(b):
        name_rva = struct.unpack_from("<I", b, o + 12)[0]
        if name_rva == 0:
            break
        no = off(name_rva)
        end = b.find(b"\0", no) if no is not None else -1
        if no is None or end < 0:
            raise ValueError(f"{path}: import name RVA {name_rva:#x} outside the file's sections")
        names.append(b[no:end].decode("ascii", "replace"))
        o += 20
    return {"managed": bool(clr_rva), "imports": names}


VC_RUNTIME = re.compile(r"^(vcruntime140(_1)?|msvcp140(_1|_2|_atomic_wait|_codecvt_ids)?|concrt140|vcomp140)\.dll$", re.I)
OS_DLLS = {x.lower() for x in """kernel32.dll user32.dll advapi32.dll ole32.dll oleaut32.dll shell32.dll ws2_32.dll
bcrypt.dll crypt32.dll ntdll.dll shlwapi.dll rpcrt4.dll secur32.dll version.dll dbghelp.dll setupapi.dll cfgmgr32.dll
iphlpapi.dll userenv.dll psapi.dll dxgi.dll d3d12.dll dxcore.dll winhttp.dll ncrypt.dll gdi32.dll comctl32.dll
mscoree.dll winmm.dll powrprof.dll bcryptprimitives.dll windowscodecs.dll pdh.dll wintrust.dll imagehlp.dll normaliz.dll mswsock.dll dwmapi.dll
api-ms-win-core-synch-l1-2-0.dll""".split()}


def classify_import(name):
    n = name.lower()
    if VC_RUNTIME.match(n):
        return "vc_runtime"
    if n.startswith("api-ms-win-crt-"):
        return "ucrt"
    if n.startswith(("api-ms-win-", "ext-ms-win-")) or n in OS_DLLS:
        return "os"
    return "unknown"



def main():
    a = argparse.ArgumentParser(); a.add_argument("--package", required=True); a.add_argument("--nuget", required=True)
    a.add_argument("--out", required=True)
    a.add_argument("--upstream-licences", default=os.path.join(HERE, "upstream_licences"))
    a.add_argument("--meaning-pin", default=os.path.join(HERE, "..", "..", "app", "b1", "hybrid", "manifests", "bge-m3.json"))
    o = a.parse_args()
    pkg = os.path.abspath(o.package)
    a_ids = package_file_ids(pkg)
    try:
        guard_output(pkg, o.out, a_ids)
    except GuardError as e:
        print(json.dumps({"refused": str(e)})); sys.exit(2)
    sums = {}
    for l in open(os.path.join(pkg, "SHA256SUMS"), encoding="utf-8"):
        if l.strip():
            h, f = l.strip().split(None, 1); sums[f.lstrip("*")] = h
    # third-party map from deps.json
    tp = {}  # package-relative path -> (id, version, asset path)
    for deps in ["bin/web/Mimamsa.Web.deps.json", "bin/activation/Mimamsa.Activation.deps.json"]:
        d = json.load(open(os.path.join(pkg, deps), encoding="utf-8"))
        tgt = list(d["targets"].values())[-1]
        for k, v in tgt.items():
            if d["libraries"].get(k, {}).get("type") != "package":
                continue
            pid, ver = k.split("/")
            for sect in ("runtime", "native", "runtimeTargets"):
                for asset in v.get(sect, {}):
                    tp[os.path.dirname(deps) + "/" + os.path.basename(asset)] = (pid, ver, asset)
    pdfjs_sums = {}
    for l in open(os.path.join(pkg, "bin/web/wwwroot/vendor/pdfjs/SHA256SUMS"), encoding="utf-8"):
        if l.strip():
            h, f = l.strip().split(None, 1); pdfjs_sums[f.lstrip("*").lstrip("./")] = h
    model_sums = {}
    for l in open(os.path.join(pkg, "model/cpu-int4-kld-block-128/MODEL_SHA256SUMS"), encoding="utf-8"):
        if l.strip():
            h, f = l.strip().split(None, 1); model_sums[f.lstrip("*")] = h
    meaning_pin = json.load(open(o.meaning_pin, encoding="utf-8"))
    has_meaning = os.path.isdir(os.path.join(pkg, "meaning"))
    rows, problems, packages = [], [], {}
    for dp, dn, fn in os.walk(pkg):
        for f in sorted(fn):
            full = os.path.join(dp, f); rel = os.path.relpath(full, pkg).replace("\\", "/")
            ext = os.path.splitext(f)[1].lower()
            r = {"path": rel, "sha256": sha(full), "bytes": os.path.getsize(full),
                 "kind": OPAQUE.get(ext, "text"), "text_scannable": ext in TEXT_EXT or f.startswith("LICENSE")}
            if rel != "SHA256SUMS" and sums.get(rel) != r["sha256"]:
                problems.append(f"{rel}: not in or mismatching package SHA256SUMS")
            if rel in ("SHA256SUMS", "PACKAGE_MANIFEST.json", "APPLICATION_RELEASE.json"):
                r.update(origin="package build (r1_package.py)", evidence="package identity files", licence="project")
            elif ext in (".br", ".gz"):
                plain = full[:-len(ext)]
                data = open(full, "rb").read()
                try:
                    dec = gzip.decompress(data) if ext == ".gz" else brotli_decompress(full)
                except Exception as e:
                    dec = None; problems.append(f"{rel}: cannot decompress ({e})")
                ok = dec is not None and os.path.exists(plain) and dec == open(plain, "rb").read()
                r.update(origin="ASP.NET static-asset compression of " + rel[:-len(ext)],
                         evidence=("decompresses byte-identical to its plaintext twin" if ok else "MISMATCH"),
                         licence="as plaintext twin")
                if not ok:
                    problems.append(f"{rel}: compressed twin does not match plaintext")
            elif rel in tp:
                pid, ver, asset = tp[rel]
                pdir = os.path.join(o.nuget, pid.lower(), ver)
                src = os.path.join(pdir, asset.replace("/", os.sep))
                match = os.path.exists(src) and sha(src) == r["sha256"]
                if not match:
                    problems.append(f"{rel}: does not byte-match NuGet {pid} {ver} {asset}")
                meta = os.path.join(pdir, ".nupkg.metadata")
                sha512 = json.load(open(meta, encoding="utf-8")).get("contentHash") if os.path.exists(meta) else None
                signed = os.path.exists(os.path.join(pdir, ".signature.p7s"))
                packages[(pid, ver)] = pdir
                r.update(origin=f"NuGet {pid} {ver} ({asset})",
                         evidence=f"byte-identical to restored package file; nupkg contentHash(sha512) {sha512}; "
                                  f"package {'carries' if signed else 'has no'} NuGet signature (.signature.p7s, not re-validated here)",
                         licence=f"see THIRD_PARTY_NOTICES: {pid}")
            elif rel.startswith("bin/") and (f.startswith("Mimamsa.") or f == "web.config" or rel == "bin/web/library_fit.json"):
                r.update(origin="project build (dotnet publish of app/b1" + (" at r1-rc3-app)" if not has_meaning else "; commit in APPLICATION_RELEASE.json)"),
                         evidence="built from tagged source; identity in PACKAGE_MANIFEST.json", licence="project")
            elif rel.startswith("bin/web/wwwroot/vendor/pdfjs/"):
                sub = rel[len("bin/web/wwwroot/vendor/pdfjs/"):]
                ok = pdfjs_sums.get(sub) == r["sha256"] or sub in ("SHA256SUMS",)
                if not ok:
                    problems.append(f"{rel}: not matching vendored PDF.js SHA256SUMS")
                lic = ("SIL OFL 1.1 (standard_fonts/LICENSE_LIBERATION)" if "Liberation" in f else
                       "Foxit licence (standard_fonts/LICENSE_FOXIT)" if f.startswith("Foxit") else
                       "per wasm/LICENSE_* for the component" if sub.startswith("wasm/") else
                       "per iccs/LICENSE" if sub.startswith("iccs/") else "Apache-2.0 (pdfjs LICENSE); cmaps: Adobe, see LICENSE in cmaps/")
                r.update(origin="pdfjs-dist 6.5.438 (vendored)", evidence="listed in vendored pdfjs SHA256SUMS (checked at packaging)",
                         licence=lic)
            elif rel.startswith("bin/web/wwwroot/"):
                r.update(origin="project web assets (app/b1/src/Mimamsa.Web/wwwroot)", evidence="tagged source", licence="project")
            elif rel.startswith("model/"):
                sub = rel.split("/", 2)[-1] if rel.count("/") >= 2 else None
                ok = rel in ("model/LICENSE", "model/NOTICE") or f == "MODEL_SHA256SUMS" or model_sums.get(sub) == r["sha256"]
                if not ok:
                    problems.append(f"{rel}: not matching MODEL_SHA256SUMS")
                r.update(origin="onnx-community/Qwen3-1.7B-ONNX @3231b522c6e703b2f9b3cd8ea27426a1289a02f2, onnxruntime/cpu_and_mobile/cpu-int4-kld-block-128",
                         evidence="MODEL_SHA256SUMS; upstream Git/LFS object binding verified independently by Codex (d484e3f4)",
                         licence="Apache-2.0 (model/LICENSE, model/NOTICE; base Qwen/Qwen3-1.7B)")
                if f == "model.onnx":
                    r["text_scannable"] = False
            elif rel.startswith("meaning/bge-m3/"):
                if meaning_pin["files"].get(rel[len("meaning/bge-m3/"):], {}).get("sha256") != r["sha256"]:
                    problems.append(f"{rel}: not one of the files pinned for the search-by-meaning model")
                r.update(origin=f"{meaning_pin['repo']} @{meaning_pin['revision']}", evidence="sha256 pinned in app/b1/hybrid/manifests/bge-m3.json",
                         licence="MIT (meaning/LICENSE, meaning/NOTICE; base BAAI/bge-m3)")
                if ext in (".onnx", ".model"):
                    r["text_scannable"] = False
            elif rel in ("meaning/LICENSE", "meaning/NOTICE", "meaning/MODEL.json"):
                r.update(origin="package build (r1_package.py)", evidence="licence, notice and pin of the search-by-meaning model", licence="project; licence text MIT")
            elif rel.startswith(("installer/", "config/", "docs/")):
                r.update(origin="project (app/b1/installer, config example, docs/ops/r1)", evidence="tagged source", licence="project")
            else:
                r.update(origin=None, evidence=None, licence=None); problems.append(f"{rel}: undisposed")
            rows.append(r)
    missing = sorted(set(sums) - {r["path"] for r in rows})
    problems += [f"{m}: in SHA256SUMS but absent" for m in missing]
    # host prerequisites, derived from the shipped binaries (native PE import tables and runtimeconfig frameworks)
    shipped = {r["path"].rsplit("/", 1)[-1].lower() for r in rows}
    vc, ucrt, unknown = {}, set(), {}
    for r in rows:
        if r["path"].lower().endswith((".dll", ".exe")):
            info = pe_imports(os.path.join(pkg, r["path"]))
            if not info or info["managed"]:
                continue
            for imp in info["imports"]:
                if imp.lower() in shipped:
                    continue
                c = classify_import(imp)
                if c == "vc_runtime":
                    vc.setdefault(imp.lower(), []).append(r["path"])
                elif c == "ucrt":
                    ucrt.add(imp.lower())
                elif c == "unknown":
                    unknown.setdefault(imp.lower(), []).append(r["path"])
    problems += [f"unclassified native import {k} (from {', '.join(v)}): host prerequisite not identified" for k, v in unknown.items()]
    frameworks = []
    for rc in ("bin/web/Mimamsa.Web.runtimeconfig.json", "bin/activation/Mimamsa.Activation.runtimeconfig.json"):
        ro = json.load(open(os.path.join(pkg, rc), encoding="utf-8"))["runtimeOptions"]
        for fw in ro.get("frameworks", [ro.get("framework")] if ro.get("framework") else []):
            frameworks.append(f"{fw['name']} {fw['version']} ({rc})")
    prereqs = [
        {"name": "Microsoft .NET runtime and ASP.NET Core runtime, Windows x64", "shipped": False,
         "evidence": sorted(set(frameworks)),
         "deployment_qualification_check": "DQ-1: `dotnet --list-runtimes` on the offline host lists Microsoft.NETCore.App and Microsoft.AspNetCore.App at or above the versions above (roll-forward per runtimeconfig) before first start."},
        {"name": "Microsoft Visual C++ v14 Redistributable, x64 (Visual Studio 2015-2022+ runtime family)", "shipped": False,
         "evidence": {k: sorted(v) for k, v in sorted(vc.items())},
         "deployment_qualification_check": ("DQ-1: before first start, confirm on the offline host that the x64 v14 runtime is installed "
             "(HKLM\\SOFTWARE\\Microsoft\\VisualStudio\\14.0\\VC\\Runtimes\\x64: Installed=1, and its Version) and that the imported DLLs listed here "
             "resolve from %SystemRoot%\\System32; if absent, install Microsoft's latest supported v14 x64 redistributable from offline media obtained "
             "from Microsoft. The minimum build version is not derived by this tool; Microsoft advises the latest supported redistributable. "
             "The package neither ships nor installs it.")},
        {"name": "Universal C Runtime (UCRT, api-ms-win-crt-*)", "shipped": False, "evidence": sorted(ucrt),
         "deployment_qualification_check": "Part of Windows 10 / Windows Server 2016 and later; confirm the host OS version in DQ-1."},
    ]
    inv = {"package": os.path.basename(pkg), "package_sha256sums_sha256": sha(os.path.join(pkg, "SHA256SUMS")),
           "files": len(rows), "opaque_files": sum(1 for r in rows if not r["text_scannable"]),
           "third_party_packages": sorted(f"{p} {v}" for p, v in packages),
           "host_prerequisites": prereqs,
           "model_disposition": ("model.onnx (1,408,943,689 bytes) is disposed by authenticated provenance (immutable upstream revision "
                                 "3231b522c6e703b2f9b3cd8ea27426a1289a02f2, Git/LFS object binding, MODEL_SHA256SUMS), accepted by Codex "
                                 "(5bbbb973). The textual residue scan result for it remains NOT_SCANNED_TOO_LARGE; provenance is not a scan PASS."),
           "problems": problems, "rows": sorted(rows, key=lambda r: r["path"])}
    # notices
    up = json.load(open(os.path.join(o.upstream_licences, "UPSTREAM_LICENCES.json"), encoding="utf-8"))
    def upstream_text(entry):
        fp = os.path.join(o.upstream_licences, entry["file"])
        if not os.path.exists(fp) or sha(fp) != entry["sha256"]:
            problems.append(f"pinned upstream licence {entry['file']} missing or sha256 mismatch"); return None
        return open(fp, encoding="utf-8").read()
    NL = ["# Third-party notices: Mimamsa R1 offline package " + inv["package"], "",
          "Licence and notice texts of the third-party .NET and native components shipped in the package. Where the exact "
          "NuGet package (byte-identical to the shipped files, see MEDIA_INVENTORY.json) carries licence or notice files, "
          "they are reproduced from it. Where it carries none, the complete licence file is reproduced verbatim from the "
          "source revision recorded in that package's nuspec `<repository commit>` (source URL and sha256 given). PDF.js "
          "6.5.438 and its components carry their own licence files under bin/web/wwwroot/vendor/pdfjs/; the model carries "
          "model/LICENSE and model/NOTICE" + ("; the search-by-meaning model carries meaning/LICENSE and meaning/NOTICE" if has_meaning else "")
          + ". Host prerequisites (.NET runtime, Visual C++ v14 x64 runtime, UCRT) are not "
          "shipped; see MEDIA_INVENTORY.json `host_prerequisites`.", ""]
    apache_needed = []
    for (pid, ver), pdir in sorted(packages.items(), key=lambda x: x[0][0].lower()):
        nus = [x for x in os.listdir(pdir) if x.endswith(".nuspec")]
        lic_expr = lic_url = proj = auth = copyright_ = commit = None
        if nus:
            t = ET.parse(os.path.join(pdir, nus[0])); m = t.getroot().find("{*}metadata")
            g = lambda n: (m.find("{*}" + n).text if m is not None and m.find("{*}" + n) is not None else None)
            le = m.find("{*}license") if m is not None else None
            lic_expr = (le.text if le is not None else None); lic_url = g("licenseUrl"); proj = g("projectUrl"); auth = g("authors")
            copyright_ = g("copyright")
            rep = m.find("{*}repository") if m is not None else None
            commit = rep.get("commit") if rep is not None else None
        NL += [f"## {pid} {ver}", "", f"- Licence (package metadata): {lic_expr or lic_url}", f"- Project: {proj}",
               f"- Package metadata attribution: {copyright_}", f"- Source revision (nuspec): {commit}", ""]
        texts = [x for x in os.listdir(pdir) if re.match(r"(?i)^(licen[cs]e|thirdpartynotices|third-party-notices|notice)", x)]
        for x in sorted(texts):
            NL += [f"### {x} (from the package archive)", "", "```", open(os.path.join(pdir, x), encoding="utf-8", errors="replace").read().strip(), "```", ""]
        if texts:
            pass
        else:
            e = next((e for e in up["entries"] if e["package"] == pid and e["version"] == ver), None)
            if e is not None:
                if commit and commit != e["commit"]:
                    problems.append(f"{pid} {ver}: pinned licence commit {e['commit']} differs from nuspec commit {commit}")
                txt = upstream_text(e)
                if txt is not None:
                    NL += [f"### {e['path']} at {e['repository']} commit {e['commit']} (verbatim; sha256 {e['sha256']})", "",
                           f"Source: {e['url']}", "", "```", txt.rstrip("\n"), "```", ""]
            elif lic_expr == "Apache-2.0" and not commit:
                apache_needed.append(f"{pid} {ver}")
                NL += [f"Apache License 2.0; the package archive carries no licence file and its metadata records no source "
                       f"revision. Attribution per package metadata: {copyright_}. The standard Apache-2.0 text is reproduced "
                       f"once at the end of this file.", ""]
            else:
                problems.append(f"notice text missing for {pid} {ver}")
                NL += ["(NO LICENCE TEXT AVAILABLE: refused)", ""]
        if pid == "SQLitePCLRaw.lib.e_sqlite3":
            NL += ["`e_sqlite3.dll` is a build of SQLite, which its authors have dedicated to the public domain "
                   "(https://www.sqlite.org/copyright.html).", ""]
    if apache_needed:
        ref = next(r for r in up["spdx_reference_texts"] if r["spdx"] == "Apache-2.0")
        txt = upstream_text(ref)
        if txt is not None:
            NL += ["## Apache License 2.0 (standard text)", "", f"Applies to: {', '.join(apache_needed)}.", "",
                   f"Source: {ref['url']} (verbatim; sha256 {ref['sha256']})", "", "```", txt.strip("\n"), "```", ""]
    inv["problems"] = problems
    # re-check the destination immediately before writing (closes a swap of `out` after the first check)
    os.makedirs(o.out, exist_ok=True)
    try:
        guard_output(pkg, o.out, a_ids)
    except GuardError as e:
        print(json.dumps({"refused": str(e)})); sys.exit(2)
    inv_bytes = (json.dumps(inv, indent=1) + "\n").encode("utf-8")
    not_bytes = ("\n".join(NL)).encode("utf-8")
    sums_txt = "".join(f"{hashlib.sha256(b).hexdigest()} *{n}\n" for n, b in
                       (("MEDIA_INVENTORY.json", inv_bytes), ("THIRD_PARTY_NOTICES.md", not_bytes)))
    try:
        write_atomic(o.out, "MEDIA_INVENTORY.json", inv_bytes)
        write_atomic(o.out, "THIRD_PARTY_NOTICES.md", not_bytes)
        write_atomic(o.out, "SHA256SUMS", sums_txt.encode("ascii"))
    except GuardError as e:
        print(json.dumps({"refused": str(e)})); sys.exit(2)
    # input integrity after publication: same file identities AND same bytes for every package file
    changed = [r["path"] for r in rows if sha(os.path.join(pkg, r["path"])) != r["sha256"]]
    if package_file_ids(pkg) != a_ids or changed:
        problems.append(f"input package changed during the run: {changed[:10]}")
        print(json.dumps({"problems": problems})); sys.exit(1)
    print(json.dumps({"files": inv["files"], "opaque": inv["opaque_files"], "packages": len(packages),
                      "vc_runtime_imports": sorted(vc), "problems": problems[:20]}))
    sys.exit(1 if problems else 0)

if __name__ == "__main__":
    main()
