"""Does an offline package carry every native library its own programs ask for? Installs and runs nothing.

    python tools/release/bundle_dependencies.py <unpacked package or program folder> [--json out.json]

Every .exe, .dll and .pyd below the folder is opened as a file and its import tables are read, delay-loaded ones too. So are those inside
.zip and .whl files, which Setup unpacks (Python and the importer's packages). What an installer (.exe, .msi) holds is not seen. A name is
  carried    it lies somewhere in the package, not necessarily where the asking program looks; 32 and 64 bit are not told apart;
  windows    it belongs to Windows itself (an API set, or one of the system libraries listed below, present on Windows 10 build 19041);
  runtime    the release runtime of Visual C++ 14, which Setup's prerequisites install; counted as missing unless its installer lies in the package;
  MISSING    anything else.
Exit 1 when a name is missing. Libraries that a program loads by name while it runs are not in these tables: only the trial on the second
computer shows those.
"""
import argparse
import json
import re
import struct
import sys
import zipfile
from pathlib import Path

WINDOWS = set("""advapi32 api-ms bcrypt bcryptprimitives cabinet cfgmgr32 combase comctl32 comdlg32 comsvcs crypt32 cryptbase cryptnet cryptsp d3d11 d3d12 d3dcompiler_47
dbgeng dbghelp dnsapi dsparse dwmapi dxcore dxgi dwrite esent fwpuclnt gdi32 gdi32full gdiplus hid httpapi imagehlp imm32 iphlpapi kernel32 kernelbase ktmw32 logoncli mpr mscoree
mscms msi msimg32 msvcp_win msvcrt mswsock ncrypt netapi32 netutils normaliz ntdll ntdsapi odbc32 ole32 oleacc oleaut32 pdh powrprof propsys psapi rpcrt4 rstrtmgr samcli
sechost secur32 setupapi shcore shell32 shlwapi srvcli sspicli synchronization tdh ucrtbase urlmon user32 userenv usp10 uxtheme version vssapi wer wevtapi windowscodecs
winhttp wininet winmm winspool.drv wintrust wkscli wldap32 wldp ws2_32 wsock32 wtsapi32 xmllite directml""".split())
# what the version 14 redistributable installs (as in r1_media_inventory.VC_RUNTIME): no older runtime, no debug one
RUNTIME = re.compile(r"^(vcruntime140(_1)?|msvcp140(_1|_2|_atomic_wait|_codecvt_ids)?|concrt140|vcomp140)$")


PROGRAMS, ARCHIVES = (".exe", ".dll", ".pyd"), (".zip", ".whl")


def imports(b):
    """Names in the import and delay-import tables of a PE file; None when it is not one."""
    if b[:2] != b"MZ" or len(b) < 0x40:
        return None
    pe = struct.unpack_from("<I", b, 0x3C)[0]
    if b[pe:pe + 4] != b"PE\0\0":
        return None
    count, opt = struct.unpack_from("<H", b, pe + 6)[0], struct.unpack_from("<H", b, pe + 20)[0]
    head = pe + 24
    dirs = head + (112 if struct.unpack_from("<H", b, head)[0] == 0x20B else 96)
    sections = [struct.unpack_from("<IIII", b, head + opt + 40 * i + 8) for i in range(count)]      # size, address, raw size, raw offset

    def at(rva):
        for size, address, raw, offset in sections:
            if address <= rva < address + max(size, raw):
                return offset + rva - address
        return None

    def text(rva):
        o = at(rva)
        return b[o:b.index(b"\0", o)].decode("ascii", "replace").lower() if o is not None else None
    found = set()
    for index, size, name in ((1, 20, 12), (13, 32, 4)):      # import table; delay-import table
        if dirs + 8 * index + 8 > head + opt:
            continue
        o = at(struct.unpack_from("<I", b, dirs + 8 * index)[0]) if struct.unpack_from("<I", b, dirs + 8 * index)[0] else None
        while o is not None and struct.unpack_from("<I", b, o + name)[0]:
            n = text(struct.unpack_from("<I", b, o + name)[0])
            if n:
                found.add(n)
            o += size
    return found


def check(root):
    files = [(str(p.relative_to(root)).replace("\\", "/"), p, None) for p in Path(root).rglob("*") if p.is_file()]
    for shown, p, _ in list(files):
        if p.suffix.lower() in ARCHIVES:      # a damaged archive stops the check: it would not install either
            with zipfile.ZipFile(p) as z:
                files += [(f"{shown}!{n}", p, n) for n in z.namelist() if not n.endswith("/")]
    here = {re.split(r"[/!]", shown)[-1].lower() for shown, _, _ in files}
    vc = any(re.fullmatch(r"vc_?redist.*x64.*\.exe", n) for n in here)
    out = {"programs": 0, "in_archives": 0, "carried": 0, "windows": 0, "runtime": 0, "missing": {}}
    for shown, p, member in files:
        if not shown.lower().endswith(PROGRAMS):
            continue
        if member is None:
            b = p.read_bytes()
        else:
            with zipfile.ZipFile(p) as z:
                b = z.read(member)
            out["in_archives"] += 1
        for n in imports(b) or ():
            stem = n.removesuffix(".dll")
            if n in here:
                out["carried"] += 1
            elif RUNTIME.match(stem) and vc:
                out["runtime"] += 1
            elif n.startswith(("api-ms-", "ext-ms-")) or stem in WINDOWS:
                out["windows"] += 1
            else:
                out["missing"].setdefault(n, []).append(shown)
        out["programs"] += 1
    out["runtime_installer"] = vc
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--json")
    a = ap.parse_args()
    r = check(a.folder)
    if not r["programs"]:
        sys.exit("no program or library lies in this folder")
    print(f"{r['programs']} programs and libraries, {r['in_archives']} of them in archives; imports: {r['carried']} carried, {r['windows']} of Windows, {r['runtime']} of the Visual C++ runtime; missing: {len(r['missing'])}")
    for n, by in sorted(r["missing"].items()):
        print(f"MISSING {n}  asked for by {len(by)}: {', '.join(by[:3])}")
    if a.json:
        Path(a.json).write_text(json.dumps(r, indent=1), encoding="utf-8")
    return 1 if r["missing"] else 0


if __name__ == "__main__":
    sys.exit(main())
