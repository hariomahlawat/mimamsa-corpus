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
could not decode (it hashed empty bytes for those). `image_hashes` then returns None: the site supplies no fact and
the receipt fails closed (C16_RECEIPT_UNVERIFIABLE). The result is only ever compared with what the producer
asserted; it never passes anything by itself.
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
    """An image class the site does not reproduce: no fact (fail closed)."""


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
            raise Unsupported("TIFF predictor with bpc other than 8")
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
        raise Unsupported("external stream file or abbreviated filter key")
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
    raise Unsupported(f"filter {name}")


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
        raise Unsupported("colour space nesting")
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
            raise Unsupported("ICC colour space with N other than 1 or 3")
        if head in ("Indexed", "I") and len(cs) == 4:
            base = _cs_info(doc, cs[1], depth + 1)
            if base[0] not in ("gray", "rgb"):
                raise Unsupported("Indexed over an unsupported base")
            hival = doc.resolve(cs[2])
            lut = doc.resolve(cs[3])
            if isinstance(lut, Stream):
                lut = doc._decode_all(lut)
            if not (isinstance(hival, int) and 0 <= hival <= 255 and isinstance(lut, bytes)):
                raise PdfError("bad Indexed colour space")
            return ("indexed", 1, (base, hival, lut))
    raise Unsupported("colour space")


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
        raise Unsupported("zlib runtime not verified for PNG re-encoding (R1)")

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
        raise Unsupported(f"bits per component {bpc}")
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
        raise Unsupported("non-default Decode on an Indexed image")
    if all(decode[2 * i] == 0 and decode[2 * i + 1] == 1 for i in range(n)):
        return px
    if not all(decode[2 * i] == 1 and decode[2 * i + 1] == 0 for i in range(n)):
        raise Unsupported("Decode other than the default or [1 0]")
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
                    raise Unsupported("too many referenced streams")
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
            raise Unsupported("direct stream")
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
                    raise Unsupported("PDFium did not decode to 8-bit gray of the image's size")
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


def _image_bytes(doc: PdfDoc, num: int) -> bytes:
    """The bytes the producer hashed for image object `num` (see the module docstring), or Unsupported/PdfError."""
    s = doc.get(num)
    if not isinstance(s, Stream) or s.dict.get("Subtype") != "Image":
        raise PdfError("image entry is not an image stream")
    d = s.dict
    names, parms = _filters(d, doc)
    last = names[-1] if names else None
    data = s.raw
    for n_, p_ in zip(names[:-1], parms[:-1]):
        if n_ in IMAGE_FILTERS:
            raise Unsupported("image filter before the last filter")
        data = _apply(n_, data, p_)
    if d.get("ImageMask") is True or d.get("IM") is True:
        raise Unsupported("image mask")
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
            raise Unsupported("CMYK JPEG (MuPDF re-encodes it)")
        if n is None:
            raise Unsupported("JPEG without a readable component count")
        return data
    if last in ("JPXDecode",) or (last and last not in ("FlateDecode", "ASCIIHexDecode", "ASCII85Decode",
                                                        "CCITTFaxDecode", "JBIG2Decode")):
        raise Unsupported(f"filter {last}")
    if "Mask" in d:
        raise Unsupported("colour-key or stencil Mask")
    kind, n, extra = _cs_info(doc, csobj)
    bpc = doc.resolve(d.get("BitsPerComponent", d.get("BPC")))
    if last in ("CCITTFaxDecode", "JBIG2Decode"):
        if kind != "gray" or bpc not in (1, None) or d.get("Decode", d.get("D")) is not None or names[:-1]:
            raise Unsupported("CCITT/JBIG2 image other than plain 1-bit gray")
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
        # MuPDF keeps an SMask apart from the colour pixels (no alpha in the PNG) unless the mask has a Matte, in which
        # case it un-blends the colours and adds alpha: that case is not reproduced
        smd = doc.dict_of(sm)
        if smd is None or "Matte" in smd:
            raise Unsupported("SMask with Matte, or an SMask that is not an image")
    return _png(w, h, 2 if n == 3 else 0, px, n)


def _is_cmyk(doc: PdfDoc, cs) -> bool:
    cs = doc.resolve(cs)
    if cs in ("DeviceCMYK", "CMYK"):
        return True
    if isinstance(cs, list) and len(cs) == 2 and doc.resolve(cs[0]) == "ICCBased":
        s = doc.resolve(cs[1])
        return isinstance(s, Stream) and s.dict.get("N") == 4
    return False


# ----------------------------------------------------------------------------------------------- entry point

def image_hashes(original: bytes) -> list[str] | None:
    """sha256 of every embedded-image occurrence, in the producer's enumeration order (occurrence k is
    IMG:<copy sha256>:k); None when the PDF or any listed image cannot be reproduced exactly (fail closed)."""
    try:
        return _image_hashes(original)
    except (PdfError, KeyError, IndexError, TypeError, ValueError, OverflowError, MemoryError, RecursionError):
        return None


def _image_hashes(original: bytes) -> list[str]:
    doc = PdfDoc(original)
    out: list[str] = []
    memo: dict[int, str] = {}
    for page in doc.pages():
        for v in page_image_refs(doc, page):
            if not isinstance(v, Ref) or v.num <= 0:
                raise Unsupported("direct image dictionary (the producer hashed nothing for it)")
            if v.num not in memo:
                memo[v.num] = hashlib.sha256(_image_bytes(doc, v.num)).hexdigest()
            out.append(memo[v.num])
    return out
