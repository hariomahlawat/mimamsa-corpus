"""R1 release-media inventory: disposes every file of a frozen offline package by origin, type and notice.

    python -I tools/release/r1_media_inventory.py --package <pkg dir> --nuget <global-packages dir> --out <dir>

Read-only on the package. Writes MEDIA_INVENTORY.json (one row per file) and THIRD_PARTY_NOTICES.md (licence texts of
every shipped third-party component, gathered from the exact NuGet packages whose bytes match the shipped files).
Each row: path, sha256, bytes, kind, origin, evidence, licence, text_scannable. Exit 1 if any file is left undisposed
or any third-party binary does not byte-match its declared NuGet package.
"""
import argparse, gzip, hashlib, json, os, re, sys, xml.etree.ElementTree as ET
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

SPDX_TEXT = {
 "MIT": """Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
documentation files (the "Software"), to deal in the Software without restriction, including without limitation the
rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit
persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the
Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE
WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR
COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR
OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.""",
 "BSD-3-Clause": """Redistribution and use in source and binary forms, with or without modification, are permitted provided that the
following conditions are met:

1. Redistributions of source code must retain the above copyright notice, this list of conditions and the following
   disclaimer.
2. Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following
   disclaimer in the documentation and/or other materials provided with the distribution.
3. Neither the name of the copyright holder nor the names of its contributors may be used to endorse or promote
   products derived from this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES,
INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL,
SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY,
WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.""",
 "PostgreSQL": """Permission to use, copy, modify, and distribute this software and its documentation for any purpose, without fee,
and without a written agreement is hereby granted, provided that the above copyright notice and this paragraph and the
following two paragraphs appear in all copies.

IN NO EVENT SHALL THE COPYRIGHT HOLDERS BE LIABLE TO ANY PARTY FOR DIRECT, INDIRECT, SPECIAL, INCIDENTAL, OR
CONSEQUENTIAL DAMAGES, INCLUDING LOST PROFITS, ARISING OUT OF THE USE OF THIS SOFTWARE AND ITS DOCUMENTATION, EVEN IF
THE COPYRIGHT HOLDERS HAVE BEEN ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

THE COPYRIGHT HOLDERS SPECIFICALLY DISCLAIM ANY WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF
MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE. THE SOFTWARE PROVIDED HEREUNDER IS ON AN "AS IS" BASIS, AND THE
COPYRIGHT HOLDERS HAVE NO OBLIGATIONS TO PROVIDE MAINTENANCE, SUPPORT, UPDATES, ENHANCEMENTS, OR MODIFICATIONS.""",
}


def main():
    a = argparse.ArgumentParser(); a.add_argument("--package", required=True); a.add_argument("--nuget", required=True)
    a.add_argument("--out", required=True); o = a.parse_args()
    pkg = os.path.abspath(o.package)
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
            elif rel.startswith("bin/") and (f.startswith("Mimamsa.") or f in ("web.config",)):
                r.update(origin="project build (dotnet publish of app/b1 at r1-rc3-app)",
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
            elif rel.startswith(("installer/", "config/", "docs/")):
                r.update(origin="project (app/b1/installer, config example, docs/ops/r1)", evidence="tagged source", licence="project")
            else:
                r.update(origin=None, evidence=None, licence=None); problems.append(f"{rel}: undisposed")
            rows.append(r)
    missing = sorted(set(sums) - {r["path"] for r in rows})
    problems += [f"{m}: in SHA256SUMS but absent" for m in missing]
    os.makedirs(o.out, exist_ok=True)
    inv = {"package": os.path.basename(pkg), "package_sha256sums_sha256": sha(os.path.join(pkg, "SHA256SUMS")),
           "files": len(rows), "opaque_files": sum(1 for r in rows if not r["text_scannable"]),
           "third_party_packages": sorted(f"{p} {v}" for p, v in packages), "problems": problems,
           "not_shipped_prerequisite": "Microsoft .NET 10 runtime and ASP.NET Core runtime (framework-dependent publish); installed separately on the host under Microsoft's licence",
           "rows": sorted(rows, key=lambda r: r["path"])}
    json.dump(inv, open(os.path.join(o.out, "MEDIA_INVENTORY.json"), "w", encoding="utf-8", newline="\n"), indent=1)
    # notices
    L = ["# Third-party notices: Mimamsa R1 offline package " + inv["package"], "",
         "Licence texts of the third-party .NET and native components shipped in the package, taken from the exact NuGet "
         "packages whose files are byte-identical to the shipped files (see MEDIA_INVENTORY.json). PDF.js 6.5.438 and its "
         "components carry their own licence files under bin/web/wwwroot/vendor/pdfjs/; the model carries model/LICENSE and "
         "model/NOTICE. The .NET runtime is a host prerequisite and is not shipped.", ""]
    notice_gaps = []
    for (pid, ver), pdir in sorted(packages.items(), key=lambda x: x[0][0].lower()):
        nus = [x for x in os.listdir(pdir) if x.endswith(".nuspec")]
        lic_expr = lic_url = proj = auth = copyright_ = None
        if nus:
            t = ET.parse(os.path.join(pdir, nus[0])); m = t.getroot().find("{*}metadata")
            g = lambda n: (m.find("{*}" + n).text if m is not None and m.find("{*}" + n) is not None else None)
            le = m.find("{*}license") if m is not None else None
            lic_expr = (le.text if le is not None else None); lic_url = g("licenseUrl"); proj = g("projectUrl"); auth = g("authors")
            copyright_ = g("copyright")
        L += [f"## {pid} {ver}", "", f"- Authors: {auth}", f"- Licence: {lic_expr or lic_url or 'see text below'}", f"- Project: {proj}", f"- Copyright (nuspec): {copyright_}", ""]
        texts = [x for x in os.listdir(pdir) if re.match(r"(?i)^(licen[cs]e|thirdpartynotices|third-party-notices|notice)", x)]
        for x in sorted(texts):
            L += [f"### {x}", "", "```", open(os.path.join(pdir, x), encoding="utf-8", errors="replace").read().strip(), "```", ""]
        if not texts:
            if lic_expr in SPDX_TEXT:
                L += [f"The package ships no licence file. Standard SPDX `{lic_expr}` text follows, with the copyright from the package metadata:", "",
                      "```", (copyright_ or f"Copyright (c) {auth}"), "", SPDX_TEXT[lic_expr], "```", ""]
            elif lic_expr == "Apache-2.0":
                L += ["The package ships no licence file. Licence: Apache License 2.0; the full text is in `model/LICENSE` of this package "
                      "(identical standard text). Copyright: " + str(copyright_ or auth), ""]
            else:
                L += ["(No licence text file in the package; the licence is the SPDX expression or URL above.)", ""]
                notice_gaps.append(f"{pid} {ver}")
        if pid == "SQLitePCLRaw.lib.e_sqlite3":
            L += ["`e_sqlite3.dll` is a build of SQLite, which its authors have dedicated to the public domain "
                  "(https://www.sqlite.org/copyright.html).", ""]
    open(os.path.join(o.out, "THIRD_PARTY_NOTICES.md"), "w", encoding="utf-8", newline="\n").write("\n".join(L))
    problems += [f"notice text missing for {g}" for g in notice_gaps]
    inv["problems"] = problems
    json.dump(inv, open(os.path.join(o.out, "MEDIA_INVENTORY.json"), "w", encoding="utf-8", newline="\n"), indent=1)
    print(json.dumps({"files": inv["files"], "opaque": inv["opaque_files"], "packages": len(packages), "problems": problems[:20]}))
    sys.exit(1 if problems else 0)

if __name__ == "__main__":
    main()
