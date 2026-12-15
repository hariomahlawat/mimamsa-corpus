"""Producer-generation receipts transport (S1): read contract 2.1 receipts from a deterministic tar archive.

Hugging Face allows at most 10,000 files per folder; contract 2.1 requires a flat <generation>/registers/receipts/
folder. A generation with more receipts than one HF folder allows is transported as one uncompressed POSIX ustar
archive plus a receipt list (sha256 TAB bytes TAB canonical HF path, one line per receipt, sorted, LF-terminated).
This is a transport and storage adaptation only: the receipts S1 hands to later stages are the same canonical
generation-relative paths and the same bytes, and contract 2.1, the generation identity, receipt contents, hashes,
inventories and admission semantics are unchanged.

The transport pin lives in the fetch plan (`producer_generation_transport`, pinned by the spec through the fetch plan's
config_sha256), because the spec schema is closed. Everything here fails closed (BUILD_RECEIPTS_TRANSPORT): archive or
list hash mismatch; non-regular, non-normalised, PAX/GNU, unsafe, non-canonical, duplicate, unsorted or truncated
members; content not hashing to its name; missing, extra or conflicting receipts; a count differing from the pin; and
any loose receipt listed at the pinned revision that is not in the archive or whose git object differs from the
archived bytes (the loose files are a redundant partial transport copy, never a second receipt population).

V3A-15: the transport envelope itself is verified on every read (check_envelope, TAR_ENVELOPE_* reasons): ustar magic
and version, header checksums, zero padding, the two end-of-archive blocks, record padding with no trailing bytes, no
PAX/GNU/link/device/non-regular members, safe unique names, and byte equality with the canonical repack. A new pin is
admitted with `python -m mimamsa_kbuild.receipts_transport admit ...` (read-only, no network).
"""
from __future__ import annotations

import hashlib
import io
import re
import tarfile

from .errors import BuildRefused

RECEIPT_NAME = re.compile(r"registers/receipts/([0-9a-f]{64})\.json")
SHA_HEX = re.compile(r"[0-9a-f]{64}")
NORMALISED = (0o644, 0, 0, "", "", 0)
CODE = "BUILD_RECEIPTS_TRANSPORT"


def _refuse(msg: str, details=None):
    raise BuildRefused(CODE, msg, "S1", details)


def transport_issues(entries, spec: dict) -> list[str]:
    """Plan-level checks of `producer_generation_transport` against the spec's producer-generation pins."""
    if entries is None:
        return []
    if not isinstance(entries, list):
        return ["producer_generation_transport must be a list"]
    out = []
    pins = {g["corpus_generation_id"]: g for g in spec["inputs"]["producer_generations"]}
    seen = set()
    for t in entries:
        if not isinstance(t, dict):
            out.append("a producer_generation_transport entry must be an object")
            continue
        gid = t.get("corpus_generation_id")
        g = pins.get(gid)
        if g is None:
            out.append(f"receipts transport for {gid!r} names no pinned producer generation")
            continue
        if gid in seen:
            out.append(f"receipts transport for {gid} is pinned twice")
        seen.add(gid)
        if (t.get("hf_repo"), t.get("hf_revision")) != (g["hf_repo"], g["hf_revision"]):
            out.append(f"receipts transport for {gid} is not at the generation's pinned repo@revision")
        for k in ("archive_sha256", "receipt_list_sha256"):
            if not (isinstance(t.get(k), str) and SHA_HEX.fullmatch(t[k])):
                out.append(f"receipts transport for {gid}: {k} must be a lower-case sha256")
        for k in ("archive_path", "receipt_list_path"):
            p = t.get(k)
            if not isinstance(p, str) or not p or p.startswith("/") or ".." in p.split("/") or "\\" in p:
                out.append(f"receipts transport for {gid}: {k} must be a relative repository path")
        if not (isinstance(t.get("receipt_count"), int) and t["receipt_count"] > 0):
            out.append(f"receipts transport for {gid}: receipt_count must be a positive integer")
    return out


def parse_receipt_list(data: bytes, base: str) -> dict[str, tuple[str, int]]:
    """Receipt list -> {generation-relative name: (sha256, bytes)}. Strict: LF lines, sorted, unique, canonical paths."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        _refuse("receipt list is not UTF-8")
    if not text.endswith("\n") or "\r" in text:
        _refuse("receipt list must be LF-terminated lines")
    out: dict[str, tuple[str, int]] = {}
    prev = None
    for line in text[:-1].split("\n"):
        parts = line.split("\t")
        if len(parts) != 3 or not SHA_HEX.fullmatch(parts[0]) or not parts[1].isdigit() or not parts[2].startswith(base):
            _refuse("receipt list line is malformed or outside the generation directory")
        name = parts[2][len(base):]
        m = RECEIPT_NAME.fullmatch(name)
        if not m or m.group(1) != parts[0]:
            _refuse("receipt list names a non-canonical receipt path")
        if prev is not None and name <= prev:
            _refuse("receipt list is not sorted and unique")
        prev = name
        out[name] = (parts[0], int(parts[1]))
    return out


# ------------------------------------------------------------------------------------------- canonical envelope (V3A-15)
#
# A sha256 pin authorises bytes; it does not by itself establish the promised wire format. Python's tarfile reader is
# lenient (it accepts a missing end-of-archive marker, bytes after the terminator, GNU-format headers, non-zero
# padding), so the member-level checks in read_archive cannot see the envelope. `tar_envelope_reason` parses the raw
# 512-byte blocks itself and then requires the archive to equal, byte for byte, the canonical repack of its own members
# (`canonical_archive`, the producer's documented format). It runs on every archive read, so admitting any new pin
# (S1 of the first build that uses it, the producer's build/verify, and the `admit` command below) fails closed.

BLOCK = 512
RECORD = 20 * BLOCK                       # tarfile.RECORDSIZE: the "default record padding" of the documented format
_ZERO = bytes(BLOCK)
ENVELOPE_REASONS = (
    "TAR_ENVELOPE_EMPTY",                 # no member at all
    "TAR_ENVELOPE_SIZE",                  # length is not a whole number of 512-byte blocks
    "TAR_ENVELOPE_TRUNCATED",             # a header or member data runs past the end
    "TAR_ENVELOPE_MAGIC",                 # magic/version is not POSIX ustar ("ustar\0" "00"), e.g. GNU "ustar  \0"
    "TAR_ENVELOPE_CHECKSUM",              # header checksum does not match the header bytes
    "TAR_ENVELOPE_EXTENSION",             # PAX (x/g), GNU long name/link (L/K) or base-256 numeric extension
    "TAR_ENVELOPE_LINK_OR_DEVICE",        # hard/symbolic link, character/block device or FIFO member
    "TAR_ENVELOPE_NON_REGULAR",           # any other non-regular type (directory, contiguous, old-style '\0', ...)
    "TAR_ENVELOPE_UNSAFE_PATH",           # absolute, '..', backslash, empty, non-ASCII or prefix-split name
    "TAR_ENVELOPE_DUPLICATE",             # the same member name twice
    "TAR_ENVELOPE_HEADER_FIELD",          # linkname set, non-octal number, or bytes after the ustar fields
    "TAR_ENVELOPE_PADDING",               # non-zero bytes in a member's 512-byte data padding
    "TAR_ENVELOPE_END_OF_ARCHIVE",        # the two zero end-of-archive blocks are missing
    "TAR_ENVELOPE_TRAILING_BYTES",        # non-zero bytes after the terminator, or more than the record padding
    "TAR_ENVELOPE_RECORD_PADDING",        # the archive does not end at the 10240-byte record boundary
    "TAR_ENVELOPE_NOT_CANONICAL",         # well-formed, but not byte-equal to the canonical repack of its members
)


def canonical_archive(members: list[tuple[str, bytes]]) -> bytes:
    """The documented transport format for these members, in this order: POSIX ustar, uncompressed, regular files,
    mode 0644, uid/gid 0, empty uname/gname, mtime 0, default record padding (identical to the producer's build)."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.USTAR_FORMAT) as tf:
        for name, data in members:
            ti = tarfile.TarInfo(name)
            ti.size, ti.mode, ti.uid, ti.gid, ti.uname, ti.gname, ti.mtime = len(data), 0o644, 0, 0, "", "", 0
            ti.type = tarfile.REGTYPE
            tf.addfile(ti, io.BytesIO(data))
    return buf.getvalue()


def _octal(field: bytes) -> int | None:
    if field and field[0] & 0x80:
        return None                                              # base-256 (GNU numeric extension)
    s = field.rstrip(b"\0 ").lstrip(b" ")
    if not s or any(c not in b"01234567" for c in s):
        return -1
    return int(s, 8)


def tar_envelope_reason(archive: bytes) -> tuple[str | None, str, list[tuple[str, bytes]]]:
    """(reason code or None, detail, members). None means the archive is a canonical ustar transport envelope."""
    members: list[tuple[str, bytes]] = []
    n = len(archive)
    if n % BLOCK:
        return "TAR_ENVELOPE_SIZE", f"{n} bytes is not a multiple of {BLOCK}", members
    seen: set[str] = set()
    off = 0
    while True:
        if off == n:
            return "TAR_ENVELOPE_END_OF_ARCHIVE", f"archive ends at byte {off} without end-of-archive blocks", members
        hdr = archive[off:off + BLOCK]
        if hdr == _ZERO:
            break
        where = f"header at byte {off}"
        if hdr[257:263] != b"ustar\0" or hdr[263:265] != b"00":
            return "TAR_ENVELOPE_MAGIC", f"{where}: magic/version {hdr[257:265]!r} is not POSIX ustar", members
        stored = _octal(hdr[148:156])
        if stored is None or stored < 0 or stored != sum(hdr[:148]) + 8 * 0x20 + sum(hdr[156:]):
            return "TAR_ENVELOPE_CHECKSUM", f"{where}: header checksum does not match", members
        t = hdr[156:157]
        if t in (b"x", b"g", b"L", b"K"):
            return "TAR_ENVELOPE_EXTENSION", f"{where}: extended header type {t!r}", members
        if t in (b"1", b"2", b"3", b"4", b"6"):
            return "TAR_ENVELOPE_LINK_OR_DEVICE", f"{where}: link or device member type {t!r}", members
        if t != b"0":
            return "TAR_ENVELOPE_NON_REGULAR", f"{where}: non-regular member type {t!r}", members
        raw_name, _sep, rest = hdr[0:100].partition(b"\0")
        try:
            name = raw_name.decode("ascii")
        except UnicodeDecodeError:
            return "TAR_ENVELOPE_UNSAFE_PATH", f"{where}: member name is not ASCII", members
        if (rest.strip(b"\0") or hdr[345:500].strip(b"\0") or not name or name.startswith("/") or "\\" in name
                or any(p in ("", ".", "..") for p in name.split("/"))):
            return "TAR_ENVELOPE_UNSAFE_PATH", f"{where}: unsafe or prefix-split member name {name!r}", members
        if name in seen:
            return "TAR_ENVELOPE_DUPLICATE", f"{where}: duplicate member {name!r}", members
        seen.add(name)
        size = _octal(hdr[124:136])
        if size is None:
            return "TAR_ENVELOPE_EXTENSION", f"{where}: base-256 size field", members
        if size < 0 or hdr[157:257].strip(b"\0") or hdr[500:512].strip(b"\0"):
            return "TAR_ENVELOPE_HEADER_FIELD", f"{where}: malformed size, linkname or reserved bytes", members
        padded = -(-size // BLOCK) * BLOCK
        if off + BLOCK + padded > n:
            return "TAR_ENVELOPE_TRUNCATED", f"{where}: member {name!r} runs past the end of the archive", members
        data = archive[off + BLOCK:off + BLOCK + size]
        if archive[off + BLOCK + size:off + BLOCK + padded].strip(b"\0"):
            return "TAR_ENVELOPE_PADDING", f"{where}: non-zero data padding after {name!r}", members
        members.append((name, data))
        off += BLOCK + padded
    if not members:
        return "TAR_ENVELOPE_EMPTY", "archive holds no member", members
    if off + 2 * BLOCK > n or archive[off + BLOCK:off + 2 * BLOCK] != _ZERO:
        return "TAR_ENVELOPE_END_OF_ARCHIVE", f"the two zero end-of-archive blocks at byte {off} are missing", members
    end = -(-(off + 2 * BLOCK) // RECORD) * RECORD
    if archive[off + 2 * BLOCK:].strip(b"\0") or n > end:
        return "TAR_ENVELOPE_TRAILING_BYTES", f"{n - (off + 2 * BLOCK)} bytes after the terminator exceed the record padding or are non-zero", members
    if n != end:
        return "TAR_ENVELOPE_RECORD_PADDING", f"archive ends at byte {n}, not at the record boundary {end}", members
    if canonical_archive(members) != archive:
        return "TAR_ENVELOPE_NOT_CANONICAL", "archive differs from the canonical repack of its own members", members
    return None, "", members


def check_envelope(archive: bytes) -> list[tuple[str, bytes]]:
    """Fail closed (BUILD_RECEIPTS_TRANSPORT with a TAR_ENVELOPE_* reason) unless the archive is canonical ustar."""
    reason, detail, members = tar_envelope_reason(archive)
    if reason is not None:
        _refuse(f"receipts archive transport envelope is not canonical ustar ({reason}): {detail}",
                [{"reason": reason, "detail": detail}])
    return members


def read_archive(archive: bytes, expected: dict[str, tuple[str, int]], archive_sha256: str) -> dict[str, bytes]:
    """Fail-closed archive reader. Returns {generation-relative receipt name: bytes}, exactly the listed receipts.
    The pin is checked first, then the canonical envelope (check_envelope), then every member."""
    if hashlib.sha256(archive).hexdigest() != archive_sha256:
        _refuse("receipts archive does not hash to its pin")
    check_envelope(archive)
    out: dict[str, bytes] = {}
    prev = None
    try:
        tf = tarfile.open(fileobj=io.BytesIO(archive), mode="r:")
    except tarfile.TarError:
        _refuse("receipts archive is not a readable uncompressed tar")
    with tf:
        try:
            for ti in tf:
                name = ti.name
                if ti.type != tarfile.REGTYPE or ti.pax_headers:
                    _refuse("receipts archive holds a non-regular or extended-header member")
                m = RECEIPT_NAME.fullmatch(name)
                if not m:
                    _refuse("receipts archive holds an unsafe or non-canonical member name")
                if (ti.mode, ti.uid, ti.gid, ti.uname, ti.gname, ti.mtime) != NORMALISED:
                    _refuse("receipts archive member metadata is not normalised", [{"name": name}])
                if name in out or (prev is not None and name <= prev):
                    _refuse("receipts archive members are duplicated or out of order", [{"name": name}])
                prev = name
                fh = tf.extractfile(ti)
                data = fh.read() if fh is not None else b""
                if len(data) != ti.size:
                    _refuse("receipts archive member is truncated", [{"name": name}])
                got = hashlib.sha256(data).hexdigest()
                if got != m.group(1):
                    _refuse("receipts archive member does not hash to its name", [{"name": name}])
                want = expected.get(name)
                if want is None:
                    _refuse("receipts archive holds a receipt the receipt list does not name", [{"name": name}])
                if want != (got, len(data)):
                    _refuse("receipts archive member conflicts with the receipt list", [{"name": name}])
                out[name] = data
        except tarfile.TarError:
            _refuse("receipts archive is truncated or corrupt")
    if set(expected) - set(out):
        _refuse(f"{len(set(expected) - set(out))} listed receipts are missing from the archive")
    return out


def git_blob_sha1(data: bytes) -> str:
    h = hashlib.sha1(b"blob %d\x00" % len(data))
    h.update(data)
    return h.hexdigest()


def check_loose(loose: dict[str, dict], receipts: dict[str, bytes], base: str) -> int:
    """loose: {HF path: tree entry (size, blob_id, lfs_sha256)} under <base>registers/receipts/ at the pinned revision.
    Each must be a byte copy of an archived receipt. Returns how many were checked."""
    for p, e in sorted(loose.items()):
        data = receipts.get(p[len(base):]) if p.startswith(base) else None
        if data is None:
            _refuse("a loose receipt at the pinned revision is not in the receipts archive", [{"path": p}])
        same = e.get("size") == len(data) and (
            e["lfs_sha256"] == hashlib.sha256(data).hexdigest() if e.get("lfs_sha256") else e.get("blob_id") == git_blob_sha1(data))
        if not same:
            _refuse("a loose receipt at the pinned revision differs from the archived bytes", [{"path": p}])
    return len(loose)


# ------------------------------------------------------------------------------------------- admission of a new pin

def admit_archive(archive: bytes, transport_manifest: dict, receipt_list: bytes) -> dict:
    """Admission check for a NEW archive pin (before it is written into a fetch plan or published): the archive and the
    git-held receipt list must match the transport manifest's hashes, size and count, the envelope must be canonical
    ustar, and the members must be exactly the listed receipts (read_archive). Fails closed; read-only; no network."""
    t = transport_manifest
    if t.get("record_kind") != "v3_streamA_hf_receipts_transport" or t.get("contract_unchanged") is not True:
        _refuse("not a receipts transport manifest")
    if hashlib.sha256(receipt_list).hexdigest() != t.get("receipt_list_sha256"):
        _refuse("receipt list does not hash to the transport manifest")
    if "archive_bytes" in t and len(archive) != t["archive_bytes"]:
        _refuse("receipts archive size differs from the transport manifest")
    expected = parse_receipt_list(receipt_list, t["generation_dir"])
    if len(expected) != t.get("receipt_count"):
        _refuse("receipt list count differs from the transport manifest's receipt_count")
    receipts = read_archive(archive, expected, t["archive_sha256"])
    return {"corpus_generation_id": t.get("corpus_generation_id"), "archive_sha256": t["archive_sha256"],
            "archive_bytes": len(archive), "receipts": len(receipts), "envelope": "CANONICAL_USTAR", "admitted": True}


def main(argv=None) -> int:
    import argparse
    import json
    from pathlib import Path
    ap = argparse.ArgumentParser(prog="python -m mimamsa_kbuild.receipts_transport")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("admit", help="admission check of a new receipts archive pin (read-only, no network)")
    p.add_argument("--manifest", type=Path, required=True, help="the git-held HF_TRANSPORT_<batch>.json")
    p.add_argument("--receipt-list", type=Path, required=True, help="the git-held HF_TRANSPORT_RECEIPTS_<batch>.tsv")
    p.add_argument("--archive", type=Path, required=True, help="the archive bytes to admit")
    a = ap.parse_args(argv)
    t = json.loads(a.manifest.read_text(encoding="utf-8"))
    lst = a.receipt_list.read_bytes().replace(b"\r\n", b"\n")      # tolerate a CRLF checkout of the git-held list
    try:
        out = admit_archive(a.archive.read_bytes(), t, lst)
    except BuildRefused as e:
        print(json.dumps({"admitted": False, **e.as_dict()}, sort_keys=True))
        return 2
    print(json.dumps(out, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
