"""Site recomputation of a PDF's embedded-image inventory for the IMAGE_ACCOUNTING (G07) receipt (WP-1).

The producer (V3 Stream A route B, `build_route_b.py` and `image_ocr.py`) enumerates images with PyMuPDF
(`page.get_images(full=True)` per page, in page order) and hashes `Document.extract_image(xref)["image"]`:
  * a DCT (JPEG) image: MuPDF's compressed buffer, i.e. the stream after any filters that precede DCTDecode
    (normally the raw stream bytes);
  * every other image (Flate, CCITT G3/G4, JBIG2, ...): MuPDF decodes it to a pixmap (Indexed expanded, Decode
    applied; an SMask without /Matte is not applied) and re-encodes it as PNG (8-bit gray or RGB; IHDR, pHYs at
    96 dpi, one IDAT compressed with zlib's default level, IEND).
The image sequence is 1-based over every page's list concatenated; repeated XObjects therefore count once per page
that lists them (and twice if a page's resources name them twice), and images in Form XObject resources are listed
after the page's own. Inline images are not listed.

The importer does not use PyMuPDF (AGPL; see requirements.txt), so this module re-implements that enumeration and
those image bytes independently, from the original PDF bytes only:
  * a small, bounded PDF object reader (classic and stream cross-reference sections, object streams, /Prev chains);
    anything it cannot read exactly - a broken cross-reference, encryption, a stream length that does not end at
    `endstream`, nesting or size beyond the limits - is a failure, never a guess or a repair;
  * the MuPDF resource walk (dictionary order, Form XObject recursion, its cycle and repeat rules);
  * JPEG bytes as above; Flate pixel decoding (zlib, PNG/TIFF predictors, bit unpacking, Decode [1 0], Indexed)
    in Python; CCITT and JBIG2 pixels decoded by PDFium (pypdfium2, already pinned) from a one-image PDF built
    around the copied image stream; the PNG written as MuPDF writes it.
Every image class not listed above (CMYK, Lab, Cal*, Separation, DeviceN, JPX, LZW, RunLength, 16-bit, image masks,
colour-key masks, an SMask with /Matte, unknown filters) is UNSUPPORTED, and so is any image the producer itself
could not decode (it hashed empty bytes for those). The mask and class rules are checked for every listed image
before any bytes are taken, JPEG included (`check_class`; V3A-14).

Soft masks (owner decision B2, 2026-12-10: "Fail closed where the soft-mask contribution is not independently
bound"): the hash binds the base image's own samples only; neither the producer nor the receipt (contract 2.1) binds
a soft mask's samples. So an image carrying an /SMask gives no fact - without /Matte `SMASK_NOT_BOUND`, with /Matte
`SMASK_MATTE` (kept) - and so does an image painted while a graphics-state soft mask (`gs` with an ExtGState /SMask
other than /None) is in force (`GSTATE_SMASK_NOT_BOUND`). Binding the mask separately would need a contract rule
(2.2); until then the site refuses.

What G07 protects (V3A-01, V3A-06): the receipt (contract 2.1) binds RESOURCE MEMBERSHIP - the producer's list above,
with each entry's bytes. Membership alone omits inline images and paints outside the page's resources, and it counts
a repeated draw once. So the site also takes an independent RENDER CENSUS of the content streams (page, nested forms,
annotation appearances, tiling patterns, Type 3 glyphs, soft-mask groups; inline BI/ID/EI images; draw order and
transforms) and accepts the membership claim only when every rendered image is a listed resource of its page. An
inline image, an image painted only on another surface, an unreadable surface and every unsupported class are reason
codes (`REASON_CODES`, one per class): `analyse` reports them, `image_hashes` then returns None, the site supplies no
fact and the receipt fails closed (C16_RECEIPT_UNVERIFIABLE). The census does not depend on the producer's list, so an
empty declared list is verified from the bytes too (the importer's `image_issues`). The result is only ever compared
with what the producer asserted; it never passes anything by itself.
"""
from __future__ import annotations

import bisect
import hashlib
import re
import struct
import zlib

MAX_PDF_BYTES = 512 * 1024 * 1024
MAX_DEPTH = 64                      # nesting of arrays / dictionaries
MAX_OBJECTS = 2_000_000
MAX_PAGES = 100_000
MAX_DECODED = 256 * 1024 * 1024     # per stream
MAX_PIXELS = 100_000_000            # per image
MAX_FORM_DEPTH = 32
PNG_PPM = 3780                      # 96 dpi in pixels per metre, as MuPDF writes pHYs for PDF images

# Runtime compatibility (owner decisions R1 B and R2 B, 2026-12-08). The re-encoded PNG bytes depend on the zlib
# deflate implementation, and the producer's enumeration and image bytes depend on the PyMuPDF/MuPDF release. Only
# the combinations below were verified byte for byte against the producer (WP-1, V3 Stream A); anything else gives no
# fact, never a guess. Adding a version is a verification exercise, not a configuration change.
VERIFIED_ZLIB_RUNTIMES = frozenset({"1.3.1"})
VERIFIED_EXTRACTION_RUNTIMES = frozenset({(("PyMuPDF", "1.26.6"), ("MuPDF", "1.26.11"))})
EXTRACTION_TOOL_NAMES = ("PyMuPDF", "MuPDF")


def zlib_runtime_verified() -> bool:
    """R1 B: the site's zlib is one the PNG re-encoding was verified with (`zlib.ZLIB_RUNTIME_VERSION`)."""
    return getattr(zlib, "ZLIB_RUNTIME_VERSION", None) in VERIFIED_ZLIB_RUNTIMES


def extraction_runtime_state(generation_manifest) -> str:
    """R2 B: the producer's image-extraction runtime as the corpus generation records it, as `pinned_inputs.tools`
    entries named PyMuPDF and MuPDF (contract 2.1 `tool` objects; receipts themselves carry no configuration body).
      VERIFIED    both recorded, and the pair is in VERIFIED_EXTRACTION_RUNTIMES;
      UNVERIFIED  either recorded, but not a verified pair (including one recorded without the other, or a name
                  recorded twice with different versions): the site gives no PDF image fact (fail closed);
      UNRECORDED  neither recorded (generations produced before R2): the site recomputes as before; this legacy case
                  is documented, not silently promoted."""
    tools = ((generation_manifest or {}).get("pinned_inputs") or {}).get("tools") if isinstance(generation_manifest, dict) else None
    seen: dict[str, set] = {}
    for t in tools if isinstance(tools, list) else []:
        if isinstance(t, dict) and t.get("name") in EXTRACTION_TOOL_NAMES:
            seen.setdefault(t["name"], set()).add(t.get("version"))
    if not seen:
        return "UNRECORDED"
    if any(len(v) != 1 for v in seen.values()) or set(seen) != set(EXTRACTION_TOOL_NAMES):
        return "UNVERIFIED"
    pair = tuple((n, next(iter(seen[n]))) for n in EXTRACTION_TOOL_NAMES)
    return "VERIFIED" if pair in VERIFIED_EXTRACTION_RUNTIMES else "UNVERIFIED"


class PdfError(ValueError):
    """The PDF cannot be read exactly: no fact (fail closed)."""


class Unsupported(PdfError):
    """An image class the site does not reproduce: no fact (fail closed). `code` is the class's reason code
    (REASON_CODES), reported as `C16_IMAGE_CLASS_<code>` by the importer."""

    def __init__(self, msg: str = "", code: str = "UNSUPPORTED_CLASS"):
        super().__init__(msg)
        self.code = code


# ----------------------------------------------------------------------------------------------- objects

class Name(str):
    __slots__ = ()


class Ref(tuple):
    __slots__ = ()

    def __new__(cls, num: int, gen: int):
        return tuple.__new__(cls, (num, gen))

    @property
    def num(self) -> int:
        return self[0]


class PdfDict(dict):
    """A dictionary with MuPDF's key order: insertion order, except that once a dictionary holds more than 100
    keys MuPDF sorts it (pdf_dict_put) and keeps later inserts in sorted position. A repeated key replaces the value
    in place."""
    __slots__ = ("_sorted",)

    def __init__(self):
        super().__init__()
        self._sorted = False

    def put(self, k: Name, v) -> None:
        if len(self) > 100 and not self._sorted:      # MuPDF sorts before the lookup, on a replacement too
            items = sorted(self.items(), key=lambda kv: kv[0].encode("latin-1"))
            self.clear()
            dict.update(self, items)
            self._sorted = True
        if k in self:
            self[k] = v
            return
        if self._sorted:
            keys = [x.encode("latin-1") for x in self]
            i = bisect.bisect_left(keys, k.encode("latin-1"))
            items = list(self.items())
            items.insert(i, (k, v))
            self.clear()
            dict.update(self, items)
        else:
            self[k] = v


class Stream:
    __slots__ = ("dict", "raw", "num")

    def __init__(self, d: PdfDict, raw: bytes, num: int):
        self.dict, self.raw, self.num = d, raw, num


WS = b"\x00\t\n\x0c\r "
DELIM = b"()<>[]{}/%"
_NUM = re.compile(rb"[+-]?(\d+\.?\d*|\.\d+)")
_INT = re.compile(rb"\d+")


class Lexer:
    def __init__(self, buf: bytes, pos: int = 0):
        self.buf, self.pos = buf, pos

    def skip_ws(self) -> None:
        b, n = self.buf, len(self.buf)
        p = self.pos
        while p < n:
            c = b[p]
            if c in WS:
                p += 1
            elif c == 0x25:  # % comment
                while p < n and b[p] not in b"\r\n":
                    p += 1
            else:
                break
        self.pos = p

    def regular(self) -> bytes:
        b, n, p = self.buf, len(self.buf), self.pos
        s = p
        while p < n and b[p] not in WS and b[p] not in DELIM:
            p += 1
        self.pos = p
        return b[s:p]

    def obj(self, depth: int = 0):
        if depth > MAX_DEPTH:
            raise PdfError("nesting too deep")
        self.skip_ws()
        b, p = self.buf, self.pos
        if p >= len(b):
            raise PdfError("unexpected end of data")
        c = b[p]
        if c == 0x2F:  # /
            self.pos += 1
            return self._name()
        if c == 0x3C:  # <
            if b[p + 1:p + 2] == b"<":
                self.pos += 2
                return self._dict(depth)
            self.pos += 1
            return self._hex()
        if c == 0x28:  # (
            self.pos += 1
            return self._literal()
        if c == 0x5B:  # [
            self.pos += 1
            out = []
            while True:
                self.skip_ws()
                if self.buf[self.pos:self.pos + 1] == b"]":
                    self.pos += 1
                    return out
                out.append(self.obj(depth + 1))
        tok = self.regular()
        if not tok:
            raise PdfError("unexpected delimiter")
        if tok == b"true":
            return True
        if tok == b"false":
            return False
        if tok == b"null":
            return None
        if _INT.fullmatch(tok):
            save = self.pos
            self.skip_ws()
            t2 = self.regular()
            if _INT.fullmatch(t2 or b"-"):
                self.skip_ws()
                if self.buf[self.pos:self.pos + 1] == b"R" and (self.pos + 1 >= len(self.buf) or self.buf[self.pos + 1] in WS + DELIM):
                    self.pos += 1
                    return Ref(int(tok), int(t2))
            self.pos = save
            return int(tok)
        if _NUM.fullmatch(tok):
            return int(tok) if b"." not in tok else float(tok)
        raise PdfError("unknown token")

    def _name(self) -> Name:
        raw = self.regular()
        out = bytearray()
        i = 0
        while i < len(raw):
            if raw[i] == 0x23 and re.fullmatch(rb"[0-9A-Fa-f]{2}", raw[i + 1:i + 3]):
                out.append(int(raw[i + 1:i + 3], 16))
                i += 3
            else:
                out.append(raw[i])
                i += 1
        return Name(bytes(out).decode("latin-1"))

    def _dict(self, depth: int) -> PdfDict:
        d = PdfDict()
        while True:
            self.skip_ws()
            if self.buf[self.pos:self.pos + 2] == b">>":
                self.pos += 2
                return d
            k = self.obj(depth + 1)
            if not isinstance(k, Name):
                raise PdfError("dictionary key is not a name")
            d.put(k, self.obj(depth + 1))   # a null value is kept (MuPDF stores PDF_NULL)

    def _hex(self) -> bytes:
        e = self.buf.find(b">", self.pos)
        if e < 0:
            raise PdfError("unterminated hex string")
        h = bytes(c for c in self.buf[self.pos:e] if c not in WS)
        self.pos = e + 1
        if len(h) % 2:
            h += b"0"
        try:
            return bytes.fromhex(h.decode("ascii"))
        except ValueError as exc:
            raise PdfError("bad hex string") from exc

    def _literal(self) -> bytes:
        b, n = self.buf, len(self.buf)
        out, depth, p = bytearray(), 1, self.pos
        esc = {ord("n"): 10, ord("r"): 13, ord("t"): 9, ord("b"): 8, ord("f"): 12}
        while p < n:
            c = b[p]
            p += 1
            if c == 0x5C:
                if p >= n:
                    break
                d = b[p]
                p += 1
                if d in esc:
                    out.append(esc[d])
                elif 0x30 <= d <= 0x37:
                    v, k = d - 0x30, 1
                    while k < 3 and p < n and 0x30 <= b[p] <= 0x37:
                        v, k, p = v * 8 + b[p] - 0x30, k + 1, p + 1
                    out.append(v & 0xFF)
                elif d == 0x0D:
                    if p < n and b[p] == 0x0A:
                        p += 1
                elif d != 0x0A:
                    out.append(d)
            elif c == 0x28:
                depth += 1
                out.append(c)
            elif c == 0x29:
                depth -= 1
                if depth == 0:
                    self.pos = p
                    return bytes(out)
                out.append(c)
            else:
                out.append(c)
        raise PdfError("unterminated string")


# ----------------------------------------------------------------------------------------------- filters

def _flate(data: bytes) -> bytes:
    d = zlib.decompressobj()
    try:
        out = d.decompress(data, MAX_DECODED + 1)
    except zlib.error as exc:
        raise PdfError("corrupt Flate data") from exc
    if len(out) > MAX_DECODED:
        raise PdfError("decoded stream too large")
    return out


def _predict(data: bytes, parms) -> bytes:
    parms = parms if isinstance(parms, dict) else {}
    pred = parms.get("Predictor", 1)
    if pred == 1:
        return data
    colors, bpc, cols = parms.get("Colors", 1), parms.get("BitsPerComponent", 8), parms.get("Columns", 1)
    if not all(isinstance(x, int) and x > 0 for x in (colors, bpc, cols)) or bpc not in (1, 2, 4, 8, 16) or colors > 32:
        raise PdfError("bad predictor parameters")
    bpp = max(1, colors * bpc // 8)
    row = (colors * bpc * cols + 7) // 8
    if pred == 2:
        if bpc != 8:
            raise Unsupported("TIFF predictor with bpc other than 8", "PREDICTOR_UNSUPPORTED")
        out = bytearray(data[:len(data) - len(data) % row])
        for r in range(0, len(out), row):
            for i in range(r + colors, r + row):
                out[i] = (out[i] + out[i - colors]) & 0xFF
        return bytes(out)
    if not 10 <= pred <= 15:
        raise PdfError("unknown predictor")
    out = bytearray()
    prev = bytearray(row)
    for r in range(0, len(data) // (row + 1)):
        s = r * (row + 1)
        ft, cur = data[s], bytearray(data[s + 1:s + 1 + row])
        if ft == 1:
            for i in range(bpp, row):
                cur[i] = (cur[i] + cur[i - bpp]) & 0xFF
        elif ft == 2:
            for i in range(row):
                cur[i] = (cur[i] + prev[i]) & 0xFF
        elif ft == 3:
            for i in range(row):
                left = cur[i - bpp] if i >= bpp else 0
                cur[i] = (cur[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif ft == 4:
            for i in range(row):
                a = cur[i - bpp] if i >= bpp else 0
                b_, c = prev[i], (prev[i - bpp] if i >= bpp else 0)
                p = a + b_ - c
                pa, pb, pc = abs(p - a), abs(p - b_), abs(p - c)
                cur[i] = (cur[i] + (a if pa <= pb and pa <= pc else b_ if pb <= pc else c)) & 0xFF
        elif ft != 0:
            raise PdfError("bad PNG predictor row type")
        out += cur
        prev = cur
    return bytes(out)


def _ahx(data: bytes) -> bytes:
    e = data.find(b">")
    h = bytes(c for c in (data if e < 0 else data[:e]) if c not in WS)
    if len(h) % 2:
        h += b"0"
    try:
        return bytes.fromhex(h.decode("ascii"))
    except ValueError as exc:
        raise PdfError("bad ASCIIHex data") from exc


def _a85(data: bytes) -> bytes:
    import base64
    s = bytes(c for c in data if c not in WS)
    if s.startswith(b"<~"):
        s = s[2:]
    e = s.find(b"~>")
    s = s if e < 0 else s[:e]
    try:
        return base64.a85decode(s)
    except ValueError as exc:
        raise PdfError("bad ASCII85 data") from exc


FILTER_ALIASES = {"Fl": "FlateDecode", "AHx": "ASCIIHexDecode", "A85": "ASCII85Decode", "LZW": "LZWDecode",
                  "RL": "RunLengthDecode", "CCF": "CCITTFaxDecode", "DCT": "DCTDecode"}
IMAGE_FILTERS = {"DCTDecode", "JPXDecode", "CCITTFaxDecode", "JBIG2Decode"}


def _filters(d: PdfDict, doc: "PdfDoc") -> tuple[list[str], list]:
    if "F" in d and "Filter" not in d:
        raise Unsupported("external stream file or abbreviated filter key", "EXTERNAL_STREAM")
    f = doc.resolve(d.get("Filter"))
    p = doc.resolve(d.get("DecodeParms", d.get("DP")))
    fl = [] if f is None else [f] if isinstance(f, Name) else f
    if not isinstance(fl, list):
        raise PdfError("bad /Filter")
    names = []
    for x in fl:
        x = doc.resolve(x)
        if not isinstance(x, Name):
            raise PdfError("bad filter name")
        names.append(FILTER_ALIASES.get(x, str(x)))
    if isinstance(f, list):       # MuPDF: parameters are the i-th entry of a DecodeParms array, else none
        pl = [doc.resolve(p[i]) if isinstance(p, list) and i < len(p) else None for i in range(len(names))]
    else:                         # a single filter name: a DecodeParms dictionary (an array gives no parameters)
        pl = [p if isinstance(p, dict) else None]
    return names, [x if isinstance(x, dict) else None for x in pl]


def _apply(name: str, data: bytes, parms) -> bytes:
    if name == "FlateDecode":
        return _predict(_flate(data), parms)
    if name == "ASCIIHexDecode":
        return _ahx(data)
    if name == "ASCII85Decode":
        return _a85(data)
    raise Unsupported(f"filter {name}", "FILTER_UNSUPPORTED")


# ----------------------------------------------------------------------------------------------- document

class PdfDoc:
    def __init__(self, buf: bytes):
        if not isinstance(buf, (bytes, bytearray)) or len(buf) > MAX_PDF_BYTES or not bytes(buf[:5]) == b"%PDF-":
            raise PdfError("not a PDF within limits")
        self.buf = bytes(buf)
        self.xref: dict[int, tuple] = {}
        self.trailer: PdfDict | None = None
        self._cache: dict[int, object] = {}
        self._objstm: dict[int, tuple] = {}
        self._loading: set[int] = set()
        self._read_xref()
        if self.trailer is None or "Encrypt" in self.trailer:
            raise PdfError("no trailer, or encrypted")

    # --- cross-reference
    def _read_xref(self) -> None:
        tail = self.buf[-2048:]
        i = tail.rfind(b"startxref")
        if i < 0:
            raise PdfError("no startxref")
        m = re.match(rb"startxref\s+(\d+)", tail[i:])
        if not m:
            raise PdfError("bad startxref")
        off, seen = int(m.group(1)), set()
        while off is not None:
            if off in seen or off >= len(self.buf) or len(seen) > 1000:
                raise PdfError("cross-reference chain loops or points outside the file")
            seen.add(off)
            if self.buf.startswith(b"xref", off):
                trailer, entries = self._read_table(off)
                stm = trailer.get("XRefStm")
                if isinstance(stm, int):          # hybrid file: the stream supplies what the table marks free
                    for num, e in self._read_xref_stream(stm)[1].items():
                        if entries.get(num, (0,))[0] == 0:
                            entries[num] = e
            else:
                trailer, entries = self._read_xref_stream(off)
            for num, e in entries.items():        # newest section first: an older one never overrides it
                self._add(num, e)
            if self.trailer is None:
                self.trailer = trailer
            prev = trailer.get("Prev")
            off = prev if isinstance(prev, int) else None

    def _add(self, num: int, entry: tuple) -> None:
        if num not in self.xref:
            self.xref[num] = entry
        if len(self.xref) > MAX_OBJECTS:
            raise PdfError("too many objects")

    def _read_table(self, off: int) -> tuple[PdfDict, dict]:
        lx = Lexer(self.buf, off + 4)
        entries: dict[int, tuple] = {}
        while True:
            lx.skip_ws()
            if self.buf.startswith(b"trailer", lx.pos):
                lx.pos += 7
                t = lx.obj()
                if not isinstance(t, PdfDict):
                    raise PdfError("bad trailer")
                return t, entries
            m = re.compile(rb"(\d+)[ \t]+(\d+)[ \t]*\r?\n?").match(self.buf, lx.pos)
            if not m:
                raise PdfError("bad cross-reference subsection")
            start, count = int(m.group(1)), int(m.group(2))
            p = m.end()
            ent = re.compile(rb"\s*(\d{10}) (\d{5}) ([nf])[ \t]*\r?\n?")
            if count > MAX_OBJECTS:
                raise PdfError("cross-reference subsection too large")
            for k in range(count):
                e = ent.match(self.buf, p)
                if not e:
                    raise PdfError("bad cross-reference entry")
                p = e.end()
                if start + k not in entries:
                    entries[start + k] = (1, int(e.group(1)), int(e.group(2))) if e.group(3) == b"n" else (0,)
            lx.pos = p

    def _read_xref_stream(self, off: int) -> tuple[PdfDict, dict]:
        num, obj = self._parse_indirect(off, None)
        if not isinstance(obj, Stream) or obj.dict.get("Type") != "XRef":
            raise PdfError("cross-reference offset is not an xref stream")
        d = obj.dict
        w = d.get("W")
        size = d.get("Size")
        if not (isinstance(w, list) and len(w) == 3 and all(isinstance(x, int) and 0 <= x <= 8 for x in w) and isinstance(size, int)):
            raise PdfError("bad xref stream")
        idx = d.get("Index", [0, size])
        if not (isinstance(idx, list) and len(idx) % 2 == 0 and all(isinstance(x, int) and x >= 0 for x in idx)):
            raise PdfError("bad xref /Index")
        data = self._decode_all(obj)
        rec = sum(w)
        if rec == 0:
            raise PdfError("bad xref widths")
        p = 0
        entries: dict[int, tuple] = {}
        for s, c in zip(idx[0::2], idx[1::2]):
            if c > MAX_OBJECTS:
                raise PdfError("xref stream subsection too large")
            for k in range(c):
                if p + rec > len(data):
                    raise PdfError("xref stream too short")
                f = [int.from_bytes(data[p + sum(w[:j]):p + sum(w[:j + 1])], "big") for j in range(3)]
                if w[0] == 0:
                    f[0] = 1
                p += rec
                if s + k in entries:
                    continue
                entries[s + k] = (1, f[1], f[2]) if f[0] == 1 else (2, f[1], f[2]) if f[0] == 2 else (0,)
        return d, entries

    # --- objects
    def _parse_indirect(self, off: int, want: int | None):
        m = re.compile(rb"\s*(\d+)\s+(\d+)\s+obj").match(self.buf, off)
        if not m or (want is not None and int(m.group(1)) != want):
            raise PdfError("object not at its cross-reference offset")
        num = int(m.group(1))
        lx = Lexer(self.buf, m.end())
        obj = lx.obj()
        lx.skip_ws()
        if self.buf.startswith(b"stream", lx.pos):
            if not isinstance(obj, PdfDict):
                raise PdfError("stream without a dictionary")
            p = lx.pos + 6
            if self.buf.startswith(b"\r\n", p):
                p += 2
            elif self.buf[p:p + 1] in (b"\n", b"\r"):
                p += 1
            else:
                raise PdfError("bad stream keyword line end")
            ln = obj.get("Length")
            if isinstance(ln, Ref):
                ln = self.resolve(ln)
            if not isinstance(ln, int) or ln < 0 or p + ln > len(self.buf):
                raise PdfError("bad stream /Length")
            raw = self.buf[p:p + ln]
            e = Lexer(self.buf, p + ln)
            e.skip_ws()
            if not self.buf.startswith(b"endstream", e.pos):
                raise PdfError("stream /Length does not end at endstream")
            return num, Stream(obj, raw, num)
        return num, obj

    def _objstm_obj(self, stm_num: int, index: int, num: int):
        if stm_num not in self._objstm:
            s = self.get(stm_num)
            if not isinstance(s, Stream) or s.dict.get("Type") != "ObjStm":
                raise PdfError("object stream missing")
            n, first = s.dict.get("N"), s.dict.get("First")
            if not (isinstance(n, int) and isinstance(first, int) and 0 <= n <= MAX_OBJECTS):
                raise PdfError("bad object stream")
            data = self._decode_all(s)
            lx = Lexer(data, 0)
            pairs = []
            for _ in range(n):
                a, b = lx.obj(), lx.obj()
                if not (isinstance(a, int) and isinstance(b, int)):
                    raise PdfError("bad object stream header")
                pairs.append((a, b))
            self._objstm[stm_num] = (data, first, pairs)
        data, first, pairs = self._objstm[stm_num]
        if index >= len(pairs) or pairs[index][0] != num:
            raise PdfError("object not at its object-stream index")
        return Lexer(data, first + pairs[index][1]).obj()

    def get(self, num: int):
        if num in self._cache:
            return self._cache[num]
        e = self.xref.get(num)
        if e is None or e[0] == 0:
            return None
        if num in self._loading:
            raise PdfError("object refers to itself while loading")
        self._loading.add(num)
        try:
            if e[0] == 1:
                obj = self._parse_indirect(e[1], num)[1]
            else:
                obj = self._objstm_obj(e[1], e[2], num)
        finally:
            self._loading.discard(num)
        self._cache[num] = obj
        return obj

    def resolve(self, o, depth: int = 0):
        while isinstance(o, Ref):
            depth += 1
            if depth > 32:
                raise PdfError("reference chain too long")
            o = self.get(o.num)
        return o

    def dict_of(self, o) -> PdfDict | None:
        o = self.resolve(o)
        if isinstance(o, Stream):
            return o.dict
        return o if isinstance(o, PdfDict) else None

    def _decode_all(self, s: Stream) -> bytes:
        names, parms = _filters(s.dict, self)
        data = s.raw
        for n, p in zip(names, parms):
            data = _apply(n, data, p)
        return data

    # --- pages
    def pages(self) -> list[PdfDict]:
        root = self.dict_of(self.trailer.get("Root"))
        top = self.dict_of(root.get("Pages")) if root else None
        if top is None:
            raise PdfError("no page tree")
        out: list[PdfDict] = []
        seen: set[int] = set()

        def walk(node: PdfDict, depth: int) -> None:
            if depth > 64 or len(out) > MAX_PAGES:
                raise PdfError("page tree too deep or too large")
            if id(node) in seen:
                raise PdfError("page tree loops")
            seen.add(id(node))
            kids = self.resolve(node.get("Kids"))
            if node.get("Type") == "Pages" or (node.get("Type") != "Page" and isinstance(kids, list)):
                if not isinstance(kids, list):
                    raise PdfError("page tree node without kids")
                for k in kids:
                    kd = self.dict_of(k)
                    if kd is None:
                        raise PdfError("page tree kid is not a dictionary")
                    walk(kd, depth + 1)
            else:
                out.append(node)

        walk(top, 0)
        return out

    def inheritable(self, page: PdfDict, key: str):
        node, seen = page, set()
        while node is not None:
            if key in node:
                return node[key]
            if id(node) in seen or len(seen) > 64:
                raise PdfError("cycle in the page tree's Parent chain")
            seen.add(id(node))
            node = self.dict_of(node.get("Parent"))
        return None


# ----------------------------------------------------------------------------------------------- the MuPDF walk

def _ident(o):
    return ("r", o.num) if isinstance(o, Ref) else ("d", id(o))


def page_image_refs(doc: PdfDoc, page: PdfDict) -> list:
    """The image entries `page.get_images(full=True)` lists for this page: the stored values (an indirect
    reference, or a direct object, whose xref is then 0) in MuPDF's order."""
    out: list = []
    rsrc = doc.inheritable(page, "Resources")
    if rsrc is None:
        return out
    tracer: list[int] = []
    marked: set = set()

    def scan(rs, depth: int) -> None:
        if depth > MAX_FORM_DEPTH:
            raise PdfError("form XObjects nested too deep")
        key = _ident(rs)
        if key in marked:
            return                       # circular resources: MuPDF warns and returns
        marked.add(key)
        try:
            rd = doc.dict_of(rs)
            xobj = doc.dict_of(rd.get("XObject")) if rd is not None else None
            items = list(xobj.items()) if xobj is not None else []
            for _k, v in items:
                vd = doc.dict_of(v)
                if vd is None:
                    continue
                if doc.resolve(vd.get("Subtype")) != "Image":
                    continue
                out.append(v)
            for _k, v in items:
                rv = doc.resolve(v)
                sxref = v.num if isinstance(v, Ref) and isinstance(rv, Stream) else 0
                vd = doc.dict_of(v)
                if vd is not None and "Resources" in vd:
                    if sxref in tracer:
                        return           # MuPDF: 'Circular dependencies!' and the rest of this level is skipped
                    tracer.append(sxref)
                    scan(vd["Resources"], depth + 1)
        finally:
            marked.discard(key)

    scan(rsrc, 0)
    return out


# ----------------------------------------------------------------------------------------------- image bytes

def _cs_info(doc: PdfDoc, cs, depth: int = 0) -> tuple:
    """(kind, n, extra): kind gray | rgb | indexed | unsupported."""
    if depth > 4:
        raise Unsupported("colour space nesting", "COLORSPACE_UNSUPPORTED")
    cs = doc.resolve(cs)
    if cs in ("DeviceGray", "G"):
        return ("gray", 1, None)
    if cs in ("DeviceRGB", "RGB"):
        return ("rgb", 3, None)
    if isinstance(cs, list) and cs:
        head = doc.resolve(cs[0])
        if head == "ICCBased" and len(cs) == 2:
            s = doc.resolve(cs[1])
            n = s.dict.get("N") if isinstance(s, Stream) else None
            if n == 1:
                return ("gray", 1, None)
            if n == 3:
                return ("rgb", 3, None)
            raise Unsupported("ICC colour space with N other than 1 or 3", "COLORSPACE_UNSUPPORTED")
        if head in ("Indexed", "I") and len(cs) == 4:
            base = _cs_info(doc, cs[1], depth + 1)
            if base[0] not in ("gray", "rgb"):
                raise Unsupported("Indexed over an unsupported base", "COLORSPACE_UNSUPPORTED")
            hival = doc.resolve(cs[2])
            lut = doc.resolve(cs[3])
            if isinstance(lut, Stream):
                lut = doc._decode_all(lut)
            if not (isinstance(hival, int) and 0 <= hival <= 255 and isinstance(lut, bytes)):
                raise PdfError("bad Indexed colour space")
            return ("indexed", 1, (base, hival, lut))
    raise Unsupported("colour space", "COLORSPACE_UNSUPPORTED")


def _jpeg_components(data: bytes) -> int | None:
    i = 2
    while i + 4 <= len(data):
        if data[i] != 0xFF:
            return None
        m = data[i + 1]
        if m in (0xD8, 0x01) or 0xD0 <= m <= 0xD7:
            i += 2
            continue
        ln = struct.unpack(">H", data[i + 2:i + 4])[0]
        if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
            return data[i + 9] if i + 9 < len(data) else None
        i += 2 + ln
    return None


def _png(w: int, h: int, ct: int, pixels: bytes, ch: int) -> bytes:
    if not zlib_runtime_verified():
        raise Unsupported("zlib runtime not verified for PNG re-encoding (R1)", "ZLIB_RUNTIME_UNVERIFIED")

    def chunk(t: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + t + body + struct.pack(">I", zlib.crc32(t + body) & 0xFFFFFFFF)
    stride = w * ch
    rows = bytearray((stride + 1) * h)
    for y in range(h):
        rows[y * (stride + 1) + 1:(y + 1) * (stride + 1)] = pixels[y * stride:(y + 1) * stride]
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, ct, 0, 0, 0))
            + chunk(b"pHYs", struct.pack(">IIB", PNG_PPM, PNG_PPM, 1))
            + chunk(b"IDAT", zlib.compress(bytes(rows), 6)) + chunk(b"IEND", b""))


def _unpack(data: bytes, w: int, h: int, n: int, bpc: int, scale: bool) -> bytes:
    """Packed samples (rows padded to a byte) -> one byte per sample; scaled to 0..255 unless indexed."""
    row = (w * n * bpc + 7) // 8
    if len(data) < row * h:
        raise PdfError("image data shorter than its dimensions")
    if bpc == 8:
        if row == w * n:
            return data[:row * h]
        return b"".join(data[y * row:y * row + w * n] for y in range(h))
    if bpc not in (1, 2, 4):
        raise Unsupported(f"bits per component {bpc}", "BPC_UNSUPPORTED")
    maxv = (1 << bpc) - 1
    table = [(v * 255 // maxv) if scale else v for v in range(maxv + 1)]
    per = 8 // bpc
    lut = []
    for byte in range(256):
        lut.append(bytes(table[(byte >> (8 - bpc * (k + 1))) & maxv] for k in range(per)))
    out = bytearray()
    cnt = w * n
    for y in range(h):
        r = data[y * row:(y + 1) * row]
        out += b"".join(lut[c] for c in r)[:cnt]
    return bytes(out)


def _mul255(a: int, b: int) -> int:
    x = a * b + 128
    x += x >> 8
    return x >> 8


def _decode_array(px: bytes, decode, n: int, bpc: int, indexed: bool) -> bytes:
    if decode is None:
        return px
    if not (isinstance(decode, list) and len(decode) == 2 * n and all(isinstance(v, (int, float)) for v in decode)):
        raise PdfError("bad /Decode")
    maxv = (1 << bpc) - 1
    if indexed:
        if decode == [0, maxv]:
            return px
        raise Unsupported("non-default Decode on an Indexed image", "DECODE_UNSUPPORTED")
    if all(decode[2 * i] == 0 and decode[2 * i + 1] == 1 for i in range(n)):
        return px
    if not all(decode[2 * i] == 1 and decode[2 * i + 1] == 0 for i in range(n)):
        raise Unsupported("Decode other than the default or [1 0]", "DECODE_UNSUPPORTED")
    table = bytes(255 + _mul255(v, -255) for v in range(256))
    return px.translate(table)


def _pdfium_gray(doc: PdfDoc, s: Stream) -> bytes:
    """CCITT / JBIG2 pixels (8-bit gray, one byte per pixel) decoded by PDFium from a one-page PDF that holds a copy
    of the image stream (indirect stream parameters such as JBIG2Globals copied as their own objects)."""
    import pypdfium2 as pdfium
    import pypdfium2.raw as R
    extra: list[bytes] = []

    def ser(o, depth=0) -> bytes:
        if depth > MAX_DEPTH:
            raise PdfError("nesting too deep")
        if isinstance(o, Ref):
            r = doc.resolve(o)
            if isinstance(r, Stream):
                if len(extra) > 16:
                    raise Unsupported("too many referenced streams", "CCITT_JBIG2_UNSUPPORTED")
                num = 6 + len(extra)
                extra.append(b"")
                body = (b"<<" + b"".join(ser(Name(k)) + b" " + ser(v, depth + 1) for k, v in r.dict.items()
                                          if k != "Length") + b"/Length %d>>stream\n" % len(r.raw) + r.raw + b"\nendstream")
                extra[num - 6] = body
                return b"%d 0 R" % num
            return ser(r, depth + 1)
        if isinstance(o, Name):
            return b"/" + "".join(c if c.isascii() and c.isalnum() else "#%02X" % ord(c) for c in o).encode("ascii")
        if isinstance(o, bool):
            return b"true" if o else b"false"
        if o is None:
            return b"null"
        if isinstance(o, int):
            return b"%d" % o
        if isinstance(o, float):
            return b"%.6f" % o
        if isinstance(o, bytes):
            return b"<" + o.hex().encode() + b">"
        if isinstance(o, list):
            return b"[" + b" ".join(ser(x, depth + 1) for x in o) + b"]"
        if isinstance(o, dict):
            return b"<<" + b"".join(ser(Name(k)) + b" " + ser(v, depth + 1) for k, v in o.items()) + b">>"
        if isinstance(o, Stream):
            raise Unsupported("direct stream", "CCITT_JBIG2_UNSUPPORTED")
        raise PdfError("unknown object")

    keep = {k: v for k, v in s.dict.items() if k not in ("Length", "SMask", "Mask", "Name", "Metadata", "OC", "Alternates")}
    w, h = s.dict["Width"], s.dict["Height"]
    img = b"<<" + b"".join(ser(Name(k)) + b" " + ser(v) for k, v in keep.items()) + b"/Length %d>>stream\n" % len(s.raw) + s.raw + b"\nendstream"
    content = b"q %d 0 0 %d 0 0 cm /Im0 Do Q" % (w, h)
    objs = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
            b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 %d %d]/Resources<</XObject<</Im0 4 0 R>>>>/Contents 5 0 R>>" % (w, h),
            img, b"<</Length %d>>stream\n" % len(content) + content + b"\nendstream"] + extra
    out = bytearray(b"%PDF-1.7\n")
    offs = []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    x = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1) + b"".join(b"%010d 00000 n \n" % o for o in offs)
    out += b"trailer\n<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, x)
    pdf = pdfium.PdfDocument(bytes(out))
    try:
        page = pdf[0]
        try:
            objs_ = [o for o in page.get_objects() if o.type == R.FPDF_PAGEOBJ_IMAGE]
            if len(objs_) != 1:
                raise PdfError("PDFium did not load the image")
            bm = objs_[0].get_bitmap(render=False)
            try:
                if bm.format != R.FPDFBitmap_Gray or bm.width != w or bm.height != h:
                    raise Unsupported("PDFium did not decode to 8-bit gray of the image's size", "DECODER_FAILED")
                buf = bytes(bm.buffer)
                if len(buf) < bm.stride * h:
                    raise PdfError("short PDFium bitmap")
                return b"".join(buf[y * bm.stride:y * bm.stride + w] for y in range(h))
            finally:
                bm.warn_on_close = False     # the pixels were copied above; free PDFium's buffer now
                bm.close()
        finally:
            page.close()
    finally:
        pdf.close()


SITE_FILTERS = ("FlateDecode", "ASCIIHexDecode", "ASCII85Decode")


def check_class(doc: PdfDoc, s) -> None:
    """The class and mask rules of one image XObject, from its dictionary only (no pixel decoding): raises Unsupported
    with the class's reason code, or PdfError. Run for every listed image BEFORE any bytes are taken, so that the DCT
    (JPEG) return in `_image_bytes` can never skip a mask (V3A-14).

    G07 binding (contract 2.1, documented in V3A_FIXES/WP1_IMAGE_OCCURRENCE.md and R2_B2_SOFTMASK.md): the hash binds
    the base image's own samples - the compressed JPEG stream, or MuPDF's PNG of the decoded colour samples - and no
    mask's samples. So every mask is unsupported for every filter: a stencil image mask, a /Mask colour-key array or
    stencil stream, an SMask that is not an image, an SMask carrying /Matte (MuPDF un-blends the colours), and - owner
    decision B2 (2026-12-10) - an SMask without /Matte (`SMASK_NOT_BOUND`; accepted with colour-only binding before)."""
    if not isinstance(s, Stream) or doc.resolve(s.dict.get("Subtype")) != "Image":
        raise PdfError("image entry is not an image stream")
    d = s.dict
    if doc.resolve(d.get("ImageMask", d.get("IM"))) is True:
        raise Unsupported("stencil image mask", "IMAGE_MASK_STENCIL")
    if "Mask" in d:
        m = doc.resolve(d["Mask"])
        if isinstance(m, list):
            raise Unsupported("colour-key /Mask", "MASK_COLOR_KEY")
        raise Unsupported("stencil /Mask", "MASK_STENCIL")
    if isinstance(d.get("SMask"), Ref) and doc.resolve(d["SMask"]) is None:
        # a reference to a missing object (was refused later, mislabelled SMASK_MATTE, by `_image_bytes`)
        raise Unsupported("an SMask reference that does not resolve", "SMASK_INVALID")
    if "SMask" in d and doc.resolve(d["SMask"]) is not None:
        sm = doc.resolve(d["SMask"])
        if not isinstance(sm, Stream) or doc.resolve(sm.dict.get("Subtype")) not in ("Image", None):
            raise Unsupported("an SMask that is not an image", "SMASK_INVALID")
        if "Matte" in sm.dict:
            raise Unsupported("SMask with /Matte (MuPDF un-blends the colours)", "SMASK_MATTE")
        raise Unsupported("SMask without /Matte: the mask's samples are not bound by the image hash (B2)",
                          "SMASK_NOT_BOUND")
    if "SMaskInData" in d and doc.resolve(d["SMaskInData"]) not in (0, None):
        raise Unsupported("SMaskInData", "FILTER_UNSUPPORTED")
    names, _parms = _filters(d, doc)
    last = names[-1] if names else None
    for n_ in names[:-1]:
        if n_ in IMAGE_FILTERS:
            raise Unsupported("image filter before the last filter", "FILTER_ORDER")
        if n_ not in SITE_FILTERS:
            raise Unsupported(f"filter {n_}", "FILTER_UNSUPPORTED")
    csobj = d.get("ColorSpace", d.get("CS"))
    if last == "DCTDecode":
        if csobj is not None:
            if _is_cmyk(doc, csobj):
                raise Unsupported("CMYK JPEG (MuPDF re-encodes it)", "JPEG_CMYK")
            _cs_info(doc, csobj)
        return
    if last is not None and last not in SITE_FILTERS + ("CCITTFaxDecode", "JBIG2Decode"):
        raise Unsupported(f"filter {last}", "FILTER_UNSUPPORTED")
    kind, n, _extra = _cs_info(doc, csobj)
    bpc = doc.resolve(d.get("BitsPerComponent", d.get("BPC")))
    if last in ("CCITTFaxDecode", "JBIG2Decode"):
        if kind != "gray" or bpc not in (1, None) or d.get("Decode", d.get("D")) is not None or names[:-1]:
            raise Unsupported("CCITT/JBIG2 image other than plain 1-bit gray", "CCITT_JBIG2_UNSUPPORTED")
        return
    if not isinstance(bpc, int):
        raise PdfError("bad BitsPerComponent")
    if bpc not in (1, 2, 4, 8):
        raise Unsupported(f"bits per component {bpc}", "BPC_UNSUPPORTED")
    dec = doc.resolve(d.get("Decode", d.get("D")))
    if dec is not None:
        if not (isinstance(dec, list) and len(dec) == 2 * n and all(isinstance(v, (int, float)) for v in dec)):
            raise PdfError("bad /Decode")
        maxv = (1 << bpc) - 1
        ok = (dec == [0, maxv]) if kind == "indexed" else (
            all(dec[2 * i] == 0 and dec[2 * i + 1] == 1 for i in range(n))
            or all(dec[2 * i] == 1 and dec[2 * i + 1] == 0 for i in range(n)))
        if not ok:
            raise Unsupported("Decode other than the default or [1 0]", "DECODE_UNSUPPORTED")


def _image_bytes(doc: PdfDoc, num: int) -> bytes:
    """The bytes the producer hashed for image object `num` (see the module docstring), or Unsupported/PdfError."""
    s = doc.get(num)
    if not isinstance(s, Stream) or s.dict.get("Subtype") != "Image":
        raise PdfError("image entry is not an image stream")
    check_class(doc, s)            # V3A-14: every class and mask rule first, before the JPEG return below
    d = s.dict
    names, parms = _filters(d, doc)
    last = names[-1] if names else None
    data = s.raw
    for n_, p_ in zip(names[:-1], parms[:-1]):
        if n_ in IMAGE_FILTERS:
            raise Unsupported("image filter before the last filter", "FILTER_ORDER")
        data = _apply(n_, data, p_)
    if d.get("ImageMask") is True or d.get("IM") is True:
        raise Unsupported("image mask", "IMAGE_MASK_STENCIL")
    w, h = doc.resolve(d.get("Width", d.get("W"))), doc.resolve(d.get("Height", d.get("H")))
    if not (isinstance(w, int) and isinstance(h, int) and 0 < w and 0 < h and w * h <= MAX_PIXELS):
        raise PdfError("bad image size")
    csobj = d.get("ColorSpace", d.get("CS"))
    if last == "DCTDecode":
        if csobj is not None:
            kind, n, _ = _cs_info(doc, csobj) if not _is_cmyk(doc, csobj) else ("cmyk", 4, None)
        else:
            n = _jpeg_components(data)
        if n == 4:
            raise Unsupported("CMYK JPEG (MuPDF re-encodes it)", "JPEG_CMYK")
        if n is None:
            raise Unsupported("JPEG without a readable component count", "JPEG_COMPONENTS_UNKNOWN")
        return data
    if last in ("JPXDecode",) or (last and last not in ("FlateDecode", "ASCIIHexDecode", "ASCII85Decode",
                                                        "CCITTFaxDecode", "JBIG2Decode")):
        raise Unsupported(f"filter {last}", "FILTER_UNSUPPORTED")
    if "Mask" in d:
        raise Unsupported("colour-key or stencil Mask", "MASK_COLOR_KEY" if isinstance(doc.resolve(d["Mask"]), list) else "MASK_STENCIL")
    kind, n, extra = _cs_info(doc, csobj)
    bpc = doc.resolve(d.get("BitsPerComponent", d.get("BPC")))
    if last in ("CCITTFaxDecode", "JBIG2Decode"):
        if kind != "gray" or bpc not in (1, None) or d.get("Decode", d.get("D")) is not None or names[:-1]:
            raise Unsupported("CCITT/JBIG2 image other than plain 1-bit gray", "CCITT_JBIG2_UNSUPPORTED")
        px = _pdfium_gray(doc, s)
    else:
        if not isinstance(bpc, int):
            raise PdfError("bad BitsPerComponent")
        if last:
            data = _apply(last, data, parms[-1])
        px = _unpack(data, w, h, n, bpc, scale=kind != "indexed")
        px = _decode_array(px, doc.resolve(d.get("Decode", d.get("D"))), n, bpc, kind == "indexed")
    if kind == "indexed":
        base, hival, lut = extra
        bn = base[1]
        lut = lut + bytes(max(0, (hival + 1) * bn - len(lut)))
        if bn == 1:
            table = bytes(lut[min(i, hival)] for i in range(256))
            px, kind, n = px.translate(table), "gray", 1
        else:
            px = b"".join(lut[min(i, hival) * 3:min(i, hival) * 3 + 3] for i in px)
            kind, n = "rgb", 3
    sm = d.get("SMask")
    if sm is not None:
        # Unreachable since B2 (check_class refuses every SMask); kept as a second guard. MuPDF keeps an SMask apart from
        # the colour pixels (no alpha in the PNG) unless the mask has a Matte, in which case it un-blends the colours.
        smd = doc.dict_of(sm)
        if smd is None or "Matte" in smd:
            raise Unsupported("SMask with Matte, or an SMask that is not an image", "SMASK_MATTE")
    return _png(w, h, 2 if n == 3 else 0, px, n)


def _is_cmyk(doc: PdfDoc, cs) -> bool:
    cs = doc.resolve(cs)
    if cs in ("DeviceCMYK", "CMYK"):
        return True
    if isinstance(cs, list) and len(cs) == 2 and doc.resolve(cs[0]) == "ICCBased":
        s = doc.resolve(cs[1])
        return isinstance(s, Stream) and s.dict.get("N") == 4
    return False


# ----------------------------------------------------------------------------------------------- render census (V3A-01/06)
#
# The membership walk above reproduces the producer's list (resource membership, MuPDF semantics). It is blind to
# what a renderer actually paints: inline images (BI ... ID ... EI), repeated draws of one XObject, images painted by
# annotation appearances, tiling patterns, Type 3 glyphs and soft-mask groups. The census below reads the content
# streams themselves, independently of both the producer's list and the membership walk, and records every image
# paint in drawing order with its transform. `analyse` then requires that every painted image is a listed resource
# of its page; anything else is a reason code, and the site gives no fact (fail closed).

CENSUS_SURFACES = ("PAGE", "FORM", "ANNOTATION", "PATTERN", "TYPE3_GLYPH", "SOFTMASK_GROUP")
UNLISTED_REASON = {"PAGE": "IMAGE_DRAW_UNLISTED", "FORM": "IMAGE_DRAW_UNLISTED", "ANNOTATION": "IMAGE_ON_ANNOTATION",
                   "PATTERN": "IMAGE_IN_PATTERN", "TYPE3_GLYPH": "IMAGE_IN_TYPE3_GLYPH",
                   "SOFTMASK_GROUP": "IMAGE_IN_SOFTMASK_GROUP"}
MAX_CENSUS_OPS = 20_000_000          # operators interpreted per document (forms are re-interpreted per draw)
MAX_CENSUS_OCCURRENCES = 1_000_000

# Every reason code `analyse` can report (the importer reports each as C16_IMAGE_CLASS_<code>).
REASON_CODES = frozenset({
    # document and census level
    "PDF_UNREADABLE", "CONTENT_UNREADABLE", "FORM_RECURSION", "CENSUS_LIMIT", "INTERNAL_PARSE_FAILURE",
    "INLINE_IMAGE", "DIRECT_IMAGE", *UNLISTED_REASON.values(),
    # image class level
    "IMAGE_MASK_STENCIL", "MASK_COLOR_KEY", "MASK_STENCIL", "SMASK_MATTE", "SMASK_INVALID", "JPEG_CMYK",
    "SMASK_NOT_BOUND", "GSTATE_SMASK_NOT_BOUND",                   # owner decision B2 (2026-12-10)
    "JPEG_COMPONENTS_UNKNOWN", "FILTER_UNSUPPORTED", "FILTER_ORDER", "EXTERNAL_STREAM", "COLORSPACE_UNSUPPORTED",
    "BPC_UNSUPPORTED", "DECODE_UNSUPPORTED", "PREDICTOR_UNSUPPORTED", "CCITT_JBIG2_UNSUPPORTED", "DECODER_FAILED",
    "ZLIB_RUNTIME_UNVERIFIED", "IMAGE_DATA_INVALID", "UNSUPPORTED_CLASS"})

_WS_RE = rb"[\x00\t\n\x0c\r ]"
_EI = re.compile(_WS_RE + rb"EI(?=" + _WS_RE + rb"|$|[/\[<(])")
_INLINE_KEYS = {"BPC": "BitsPerComponent", "CS": "ColorSpace", "D": "Decode", "DP": "DecodeParms", "F": "Filter",
                "H": "Height", "IM": "ImageMask", "I": "Interpolate", "W": "Width", "L": "Length"}
_INLINE_CS_N = {"G": 1, "DeviceGray": 1, "RGB": 3, "DeviceRGB": 3, "CMYK": 4, "DeviceCMYK": 4, "I": 1, "Indexed": 1}


def _mul(m, n):
    """m x n for PDF matrices [a b c d e f]."""
    a, b, c, d, e, f = m
    A, B, C, D, E, F = n
    return [a * A + b * C, a * B + b * D, c * A + d * C, c * B + d * D, e * A + f * C + E, e * B + f * D + F]


def _matrix(o) -> list | None:
    return [float(x) for x in o] if isinstance(o, list) and len(o) == 6 and all(
        isinstance(x, (int, float)) and not isinstance(x, bool) for x in o) else None


class _Census:
    def __init__(self, doc: PdfDoc):
        self.doc = doc
        self.occ: list[dict] = []
        self.reasons: set[str] = set()
        self.n_ops = 0
        self.missing_xobjects = 0
        self._content_cache: dict = {}
        self._aux_done: set = set()

    # --- content bytes
    def stream_bytes(self, o) -> bytes:
        """A content stream, or an array of them joined as one stream (graphics state carries across the parts)."""
        o = self.doc.resolve(o)
        if isinstance(o, Stream):
            if o.num in self._content_cache:
                return self._content_cache[o.num]
            try:
                data = self.doc._decode_all(o)
            except Unsupported as exc:
                raise PdfError(f"content stream: {exc}") from exc
            if len(self._content_cache) < 256:
                self._content_cache[o.num] = data
            return data
        if isinstance(o, list):
            return b"\n".join(self.stream_bytes(x) for x in o if self.doc.resolve(x) is not None)
        if o is None:
            return b""
        raise PdfError("content is not a stream")

    # --- the content tokenizer: (operator, operands); BI yields the inline dictionary
    def ops(self, data: bytes):
        lx = Lexer(data, 0)
        n = len(data)
        operands: list = []
        while True:
            lx.skip_ws()
            if lx.pos >= n:
                return
            c = data[lx.pos]
            if c in b"/<([":
                operands.append(lx.obj())
                continue
            if c in b")>]{}":
                lx.pos += 1                  # a stray delimiter: renderers skip it
                continue
            tok = lx.regular()
            if not tok:
                lx.pos += 1
                continue
            if _NUM.fullmatch(tok):
                operands.append(float(tok) if b"." in tok else int(tok))
                continue
            if tok in (b"true", b"false", b"null"):
                operands.append({b"true": True, b"false": False, b"null": None}[tok])
                continue
            self.n_ops += 1
            if self.n_ops > MAX_CENSUS_OPS:
                raise _CensusLimit()
            if tok == b"BI":
                yield b"BI", [self._inline(lx)]
            else:
                yield tok, operands
            operands = []

    def _inline(self, lx: Lexer) -> dict:
        data, d = lx.buf, {}
        while True:
            lx.skip_ws()
            if data.startswith(b"ID", lx.pos) and (lx.pos + 2 >= len(data) or data[lx.pos + 2] in WS):
                lx.pos += 3                  # "ID" and the single white-space byte that ends it
                break
            k = lx.obj()
            if not isinstance(k, Name):
                raise PdfError("inline image key is not a name")
            d[_INLINE_KEYS.get(k, str(k))] = lx.obj()
        start = lx.pos
        need = None
        if d.get("Filter") is None:          # unfiltered: the sample count fixes the length (as renderers do)
            w, h = d.get("Width"), d.get("Height")
            if d.get("ImageMask") is True:
                ncomp, bpc = 1, 1
            else:
                ncomp, bpc = _INLINE_CS_N.get(d.get("ColorSpace") if isinstance(d.get("ColorSpace"), str) else None), d.get("BitsPerComponent")
                if isinstance(d.get("ColorSpace"), list) and d["ColorSpace"] and d["ColorSpace"][0] in ("I", "Indexed"):
                    ncomp = 1
            if all(isinstance(x, int) and x > 0 for x in (w, h, ncomp, bpc)):
                need = (w * ncomp * bpc + 7) // 8 * h
        m = _EI.search(data, max(start, start + (need or 0) - 1))
        if not m:
            raise PdfError("inline image without EI")
        lx.pos = m.end()
        f = d.get("Filter")
        return {"filter": [str(x) for x in f] if isinstance(f, list) else (str(f) if f is not None else None),
                "width": d.get("Width"), "height": d.get("Height"), "image_mask": d.get("ImageMask") is True}

    # --- interpretation
    def run(self, data: bytes, resources, ctm: list, page: int, surface: str, stack: tuple, gsm: bool = False) -> None:
        """`gsm`: a graphics-state soft mask is in force on entry (a form inherits the state it is drawn in)."""
        doc = self.doc
        if b"Do" not in data and b"BI" not in data:
            self.aux(resources, page, stack)
            return
        rd = doc.dict_of(resources)
        xobjs = doc.dict_of(rd.get("XObject")) if rd is not None else None
        egs = doc.dict_of(rd.get("ExtGState")) if rd is not None else None
        gstack: list[tuple] = []
        cur = list(ctm)
        for op, args in self.ops(data):
            if op == b"q":
                gstack.append((cur, gsm))
                if len(gstack) > 4096:
                    raise PdfError("graphics state stack too deep")
            elif op == b"Q":
                if gstack:
                    cur, gsm = gstack.pop()
            elif op == b"gs":
                # B2: an ExtGState /SMask other than /None puts a soft mask in force until Q or another gs with /SMask
                # replaces it. A malformed or unresolvable /SMask value counts as in force (fail closed); an unknown
                # ExtGState name or one without /SMask leaves the state unchanged, as renderers do.
                g = doc.dict_of(egs.get(args[-1])) if egs is not None and args and isinstance(args[-1], Name) else None
                if g is not None and "SMask" in g:
                    gsm = doc.resolve(g["SMask"]) != "None"
            elif op == b"cm":
                m = _matrix(args[-6:]) if len(args) >= 6 else None
                if m is not None:
                    cur = _mul(m, cur)
            elif op == b"BI":
                self.add({"page": page, "surface": surface, "kind": "INLINE", "num": None, "ctm": cur, "gs_smask": gsm,
                          **args[0]})
            elif op == b"Do":
                if not args or not isinstance(args[-1], Name):
                    continue
                v = xobjs.get(args[-1]) if xobjs is not None else None
                xo = doc.resolve(v)
                if not isinstance(xo, Stream):
                    self.missing_xobjects += 1
                    continue
                st = doc.resolve(xo.dict.get("Subtype"))
                if st == "Image":
                    sm = doc.resolve(xo.dict.get("SMask"))
                    mk = doc.resolve(xo.dict.get("Mask"))
                    self.add({"page": page, "surface": surface, "kind": "XOBJECT",
                              "num": v.num if isinstance(v, Ref) else None, "ctm": cur,
                              "image_mask": doc.resolve(xo.dict.get("ImageMask")) is True,
                              "smask": isinstance(sm, Stream), "gs_smask": gsm,
                              "mask": "COLOR_KEY" if isinstance(mk, list) else "STENCIL" if isinstance(mk, Stream) else None})
                elif st == "Form":
                    self.form(xo, v, resources, cur, page, "FORM" if surface == "PAGE" else surface, stack, gsm)
        self.aux(resources, page, stack)

    def form(self, xo: Stream, ref, parent_res, ctm, page, surface, stack, gsm: bool = False) -> None:
        key = ref.num if isinstance(ref, Ref) else id(xo)
        if key in stack or len(stack) > MAX_FORM_DEPTH:
            self.reasons.add("FORM_RECURSION")
            return
        m = _matrix(self.doc.resolve(xo.dict.get("Matrix"))) or [1.0, 0.0, 0.0, 1.0, 0.0, 0.0]
        res = xo.dict.get("Resources")
        self.run(self.stream_bytes(xo), res if res is not None else parent_res, _mul(m, ctm), page, surface,
                 stack + (key,), gsm)

    def aux(self, resources, page: int, stack: tuple) -> None:
        """Surfaces reachable from a resource dictionary that the content may paint without a Do in this stream:
        tiling patterns, Type 3 glyph procedures and soft-mask groups. Conservative: every one defined is read once per
        page, whether or not the content selects it."""
        doc = self.doc
        rd = doc.dict_of(resources)
        if rd is None:
            return
        for cat, surface in (("Pattern", "PATTERN"), ("Font", "TYPE3_GLYPH"), ("ExtGState", "SOFTMASK_GROUP")):
            group = doc.dict_of(rd.get(cat))
            for _k, v in list(group.items()) if group is not None else []:
                key = (page, v.num) if isinstance(v, Ref) else (page, id(doc.resolve(v)))
                if key in self._aux_done:
                    continue
                self._aux_done.add(key)
                o = doc.resolve(v)
                if cat == "Pattern" and isinstance(o, Stream) and doc.resolve(o.dict.get("PatternType")) == 1:
                    self.form(o, v, resources, [1.0, 0.0, 0.0, 1.0, 0.0, 0.0], page, surface, stack)
                elif cat == "Font":
                    fd = doc.dict_of(o)
                    if fd is None or doc.resolve(fd.get("Subtype")) != "Type3":
                        continue
                    procs = doc.dict_of(fd.get("CharProcs"))
                    fres = fd.get("Resources")
                    for _g, pv in list(procs.items()) if procs is not None else []:
                        ps = doc.resolve(pv)
                        if isinstance(ps, Stream):
                            self.run(self.stream_bytes(ps), fres if fres is not None else resources,
                                     [1.0, 0.0, 0.0, 1.0, 0.0, 0.0], page, surface, stack + ((pv.num if isinstance(pv, Ref) else id(ps)),))
                elif cat == "ExtGState":
                    gd = doc.dict_of(o)
                    smd = doc.dict_of(gd.get("SMask")) if gd is not None else None
                    g = doc.resolve(smd.get("G")) if smd is not None else None
                    if isinstance(g, Stream):
                        self.form(g, smd.get("G"), resources, [1.0, 0.0, 0.0, 1.0, 0.0, 0.0], page, surface, stack)

    def annotations(self, page_dict: PdfDict, page: int) -> None:
        doc = self.doc
        annots = doc.resolve(page_dict.get("Annots"))
        for a in annots if isinstance(annots, list) else []:
            ad = doc.dict_of(a)
            ap = doc.dict_of(ad.get("AP")) if ad is not None else None
            if ap is None:
                continue
            n = ap.get("N")
            no = doc.resolve(n)
            streams = [(n, no)] if isinstance(no, Stream) else [
                (v, doc.resolve(v)) for v in (no.values() if isinstance(no, PdfDict) else [])]
            for ref, s in streams:
                if isinstance(s, Stream):
                    self.form(s, ref, None, [1.0, 0.0, 0.0, 1.0, 0.0, 0.0], page, "ANNOTATION", ())

    def add(self, o: dict) -> None:
        if len(self.occ) >= MAX_CENSUS_OCCURRENCES:
            raise _CensusLimit()
        o["ctm"] = [round(x, 4) for x in o["ctm"]]
        o["order"] = len(self.occ) + 1
        self.occ.append(o)


class _CensusLimit(Exception):
    pass


# ----------------------------------------------------------------------------------------------- entry points

def analyse(original: bytes, *, hashes: bool = True) -> dict:
    """The site's whole image account of one PDF, from its bytes only (never from the producer's list).

      membership   the producer-semantics sequence (image object numbers, page by page; MuPDF's walk);
      census       every image paint, in drawing order: page (1-based), surface, kind (XOBJECT or INLINE), object
                   number, transform, mask information; `order` is 1-based over the document;
      reasons      sorted reason codes (REASON_CODES); non-empty means the site gives no fact;
      hashes       sha256 of each membership entry's bytes (as the producer hashes them) when `hashes` and no reason,
                   else None.

    The rule (V3A-01, V3A-06): G07 under contract 2.1 binds RESOURCE MEMBERSHIP (the producer's list, one entry per
    listed resource per page, with its bytes); the site accepts that binding only when every RENDERED occurrence is
    explained by it - each painted image is a listed resource of the same page (a repeated draw is then the same
    bytes, already accounted; the census records it). An inline image, an image painted only by an annotation,
    pattern, Type 3 glyph or soft-mask group, an unreadable surface, and every unsupported class are reasons."""
    out = {"membership": [], "census": [], "reasons": [], "hashes": None, "pages": 0, "missing_xobjects": 0}
    reasons: set[str] = set()
    try:
        doc = PdfDoc(original)
        pages = doc.pages()
    except (PdfError, KeyError, IndexError, TypeError, ValueError, OverflowError, RecursionError, AttributeError):
        out["reasons"] = ["PDF_UNREADABLE"]
        return out
    except MemoryError:
        out["reasons"] = ["CENSUS_LIMIT"]
        return out
    out["pages"] = len(pages)
    census = _Census(doc)
    classes: dict[int, str | None] = {}
    membership: list[int] = []
    for p, page in enumerate(pages, 1):
        try:
            refs = page_image_refs(doc, page)
        except (PdfError, KeyError, IndexError, TypeError, ValueError, OverflowError, RecursionError, AttributeError):
            reasons.add("PDF_UNREADABLE")
            refs = []
        listed = set()
        for v in refs:
            if not isinstance(v, Ref) or v.num <= 0:
                reasons.add("DIRECT_IMAGE")          # the producer hashed nothing for a direct image dictionary
                continue
            membership.append(v.num)
            listed.add(v.num)
            if v.num not in classes:
                try:
                    check_class(doc, doc.get(v.num))
                    classes[v.num] = None
                except Unsupported as exc:
                    classes[v.num] = exc.code
                except (PdfError, KeyError, IndexError, TypeError, ValueError, OverflowError, RecursionError, AttributeError):
                    classes[v.num] = "IMAGE_DATA_INVALID"
            if classes[v.num]:
                reasons.add(classes[v.num])
        first = len(census.occ)
        try:
            res = doc.inheritable(page, "Resources")
            census.run(census.stream_bytes(page.get("Contents")), res, [1.0, 0.0, 0.0, 1.0, 0.0, 0.0], p, "PAGE", ())
            census.annotations(page, p)
        except _CensusLimit:
            reasons.add("CENSUS_LIMIT")
            break
        except MemoryError:
            reasons.add("CENSUS_LIMIT")
            break
        except (PdfError, KeyError, IndexError, TypeError, ValueError, OverflowError, RecursionError, AttributeError):
            reasons.add("CONTENT_UNREADABLE")
        for o in census.occ[first:]:
            if o["kind"] == "INLINE":
                reasons.add("INLINE_IMAGE")
            elif o["num"] not in listed:
                reasons.add(UNLISTED_REASON[o["surface"]])
            if o.get("gs_smask"):
                reasons.add("GSTATE_SMASK_NOT_BOUND")      # B2: the graphics-state soft mask is not bound
    reasons |= census.reasons
    out.update(membership=membership, census=census.occ, missing_xobjects=census.missing_xobjects)
    if hashes and not reasons:
        memo: dict[int, str] = {}
        try:
            for num in membership:
                if num not in memo:
                    memo[num] = hashlib.sha256(_image_bytes(doc, num)).hexdigest()
            out["hashes"] = [memo[n] for n in membership]
        except Unsupported as exc:
            reasons.add(exc.code)
        except MemoryError:
            reasons.add("CENSUS_LIMIT")
        except (PdfError, KeyError, IndexError, TypeError, ValueError, OverflowError, RecursionError, AttributeError):
            reasons.add("IMAGE_DATA_INVALID")
    out["reasons"] = sorted(reasons)
    if reasons:
        out["hashes"] = None
    return out


def census_summary(a: dict) -> dict:
    """Counts only (no positions beyond page numbers): for reports and the corpus audit."""
    occ = a["census"]
    by = {}
    for o in occ:
        k = f'{o["surface"]}:{o["kind"]}'
        by[k] = by.get(k, 0) + 1
    xo = [o["num"] for o in occ if o["kind"] == "XOBJECT"]
    return {"pages": a["pages"], "membership": len(a["membership"]), "distinct_listed": len(set(a["membership"])),
            "rendered": len(occ), "rendered_xobject": len(xo), "rendered_inline": sum(o["kind"] == "INLINE" for o in occ),
            "repeated_draws": len(xo) - len(set((o["page"], o["num"]) for o in occ if o["kind"] == "XOBJECT")),
            "masked_draws": sum(bool(o.get("smask") or o.get("mask") or o.get("image_mask")) for o in occ),
            "smask_draws": sum(bool(o.get("smask")) for o in occ),
            "gstate_smask_draws": sum(bool(o.get("gs_smask")) for o in occ),
            "by_surface": dict(sorted(by.items())), "missing_xobjects": a["missing_xobjects"], "reasons": a["reasons"]}


def _image_hashes(original: bytes) -> list[str]:
    """Raising form kept for the WP-1 audit tools (`wp1_verify_bundle.py`): the hashes, or Unsupported carrying the
    first reason code (all of them in the message)."""
    a = analyse(original)
    if a["reasons"]:
        raise Unsupported(", ".join(a["reasons"]), a["reasons"][0])
    return a["hashes"]


def image_hashes(original: bytes) -> list[str] | None:
    """sha256 of every embedded-image entry, in the producer's enumeration order (occurrence k is
    IMG:<copy sha256>:k); None when the PDF, any listed image or any rendered image cannot be accounted for exactly
    (fail closed; `analyse` gives the reasons)."""
    try:
        return analyse(original)["hashes"]
    except Exception:  # noqa: BLE001 - never raise into the importer; no fact is the fail-closed answer
        return None
