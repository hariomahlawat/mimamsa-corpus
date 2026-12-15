"""WP-1: the site's own PDF image accounting (mimamsa_importer.pdf_images) for the IMAGE_ACCOUNTING (G07) receipt.

The producer hashes PyMuPDF's `extract_image` bytes in `page.get_images(full=True)` order (V3 Stream A route B). The
importer may not use PyMuPDF, so it re-implements both. The expected hashes below are an INDEPENDENT ORACLE: they were
computed once, outside the importer, with the producer's method (PyMuPDF 1.26.6 / MuPDF 1.26.11,
`[sha256(doc.extract_image(x[0])["image"]) for page in doc for x in page.get_images(full=True)]`) over the exact
bytes these builders produce, and are pinned here. The importer's code never sees PyMuPDF.

Covered: JPEG (name and one-element array filter), Flate RGB with every PNG predictor row type, Flate gray with the
TIFF predictor, 1-bit gray with Decode [1 0], Indexed over RGB and over gray, CCITT G4 (BlackIs1 false and true, via
PDFium), a repeated XObject on several pages and twice through a form, an
unused image in the resources, inherited resources, classic and stream cross-reference
sections with an object stream, MuPDF's dictionary ordering above 100 keys; then the fail-closed cases (Matte, an
SMask without Matte (owner decision B2, 2026-12-10: the mask's samples are not bound),
truncation, broken startxref, wrong stream length, encryption, not a PDF) and the receipt resolution through
c16.site_facts and receipts.resolve_receipts (verified; tampered, dropped, reordered, extra or absent images;
OCR derivative not bundled; unreadable PDF).
"""
from __future__ import annotations

import sys
import zlib
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import c16_cases as cc  # noqa: E402
from mimamsa_contract.c16 import receipts  # noqa: E402
from mimamsa_importer import c16, pdf_images  # noqa: E402

# ------------------------------------------------------------------------------------------------- synthetic assets

JPEG = bytes.fromhex(
    "ffd8ffe000104a46494600010100000100010000ffdb004300100b0c0e0c0a100e0d0e1211101318281a181616183123251d283a333d3c393338"
    "3740485c4e404457453738506d51575f626768673e4d71797064785c656763ffdb0043011112121815182f1a1a2f634238426363636363636363"
    "636363636363636363636363636363636363636363636363636363636363636363636363636363636363ffc00011080008000803012200021101"
    "031101ffc4001f0000010501010101010100000000000000000102030405060708090a0bffc400b5100002010303020403050504040000017d01"
    "020300041105122131410613516107227114328191a1082342b1c11552d1f02433627282090a161718191a25262728292a3435363738393a4344"
    "45464748494a535455565758595a636465666768696a737475767778797a838485868788898a92939495969798999aa2a3a4a5a6a7a8a9aab2b3"
    "b4b5b6b7b8b9bac2c3c4c5c6c7c8c9cad2d3d4d5d6d7d8d9dae1e2e3e4e5e6e7e8e9eaf1f2f3f4f5f6f7f8f9faffc4001f010003010101010101"
    "0101010000000000000102030405060708090a0bffc400b51100020102040403040705040400010277000102031104052131061241510761711322"
    "328108144291a1b1c109233352f0156272d10a162434e125f11718191a262728292a35363738393a434445464748494a535455565758595a6364"
    "65666768696a737475767778797a82838485868788898a92939495969798999aa2a3a4a5a6a7a8a9aab2b3b4b5b6b7b8b9bac2c3c4c5c6c7c8c9"
    "cad2d3d4d5d6d7d8d9dae2e3e4e5e6e7e8e9eaf2f3f4f5f6f7f8f9faffda000c03010002110311003f00c4f9fcdff628a28ae59cf9eda25656d3"
    "f37e67d2c21c97d5bbbbebfd6c7fffd9")
G4 = bytes.fromhex("26a0b970798e1970fc32e13865c5e1972e1977c30b10e0020020")   # 32 x 8, CCITT Group 4 (K -1)


def _png_filter(rows: list[bytes], bpp: int, types: list[int]) -> bytes:
    """PNG predictor encoding (the decoder's inverse), one filter type per row."""
    out, prev = bytearray(), bytes(len(rows[0]))
    for row, t in zip(rows, types):
        enc = bytearray()
        for i, x in enumerate(row):
            a = row[i - bpp] if i >= bpp else 0
            b, c = prev[i], (prev[i - bpp] if i >= bpp else 0)
            if t == 0:
                p = 0
            elif t == 1:
                p = a
            elif t == 2:
                p = b
            elif t == 3:
                p = (a + b) >> 1
            else:
                q = a + b - c
                pa, pb, pc = abs(q - a), abs(q - b), abs(q - c)
                p = a if pa <= pb and pa <= pc else b if pb <= pc else c
            enc.append((x - p) & 0xFF)
        out += bytes([t]) + enc
        prev = row
    return bytes(out)


RGB_ROWS = [bytes((x * 40 + y * 7 + k * 50) % 256 for x in range(6) for k in range(3)) for y in range(5)]
GRAY8 = [bytes((x * 31 + y * 17) % 256 for x in range(5)) for y in range(3)]


def _tiff2(rows):
    out = bytearray()
    for r in rows:
        out += bytes([r[0]] + [(r[i] - r[i - 1]) & 0xFF for i in range(1, len(r))])
    return bytes(out)


def stream(d: bytes, data: bytes) -> bytes:
    assert d.endswith(b">>")
    return d[:-2] + b"/Length %d>>stream\n" % len(data) + data + b"\nendstream"


def image_objects(smask: bool = False) -> dict[int, bytes]:
    """`smask`: object 16 carries /SMask 17 0 R (the WP-1 fixture as first pinned). Since owner decision B2
    (2026-12-10) such an image gives no fact (SMASK_NOT_BOUND), so the positive fixture omits it; object 17 stays."""
    z = zlib.compress
    return {
        10: stream(b"<</Type/XObject/Subtype/Image/Width 8/Height 8/ColorSpace/DeviceRGB/BitsPerComponent 8/Filter/DCTDecode>>", JPEG),
        11: stream(b"<</Type/XObject/Subtype/Image/Width 6/Height 5/ColorSpace/DeviceRGB/BitsPerComponent 8/Filter/FlateDecode"
                   b"/DecodeParms<</Predictor 15/Colors 3/Columns 6>>>>", z(_png_filter(RGB_ROWS, 3, [0, 1, 2, 3, 4]))),
        12: stream(b"<</Type/XObject/Subtype/Image/Width 10/Height 3/ColorSpace/DeviceGray/BitsPerComponent 1/Decode[1 0]"
                   b"/Filter/FlateDecode>>", z(bytes([0b10110010, 0b11000000, 0b01011100, 0b01000000, 0b11111111, 0b11000000]))),
        13: stream(b"<</Type/XObject/Subtype/Image/Width 4/Height 2/ColorSpace[/Indexed/DeviceRGB 3<ff000000ff000000ff808080>]"
                   b"/BitsPerComponent 8/Filter/FlateDecode>>", z(bytes([0, 1, 2, 3, 3, 2, 9, 0]))),
        14: stream(b"<</Type/XObject/Subtype/Image/Width 32/Height 8/ColorSpace/DeviceGray/BitsPerComponent 1/Filter/CCITTFaxDecode"
                   b"/DecodeParms<</K -1/Columns 32/Rows 8>>>>", G4),
        15: stream(b"<</Type/XObject/Subtype/Image/Width 32/Height 8/ColorSpace/DeviceGray/BitsPerComponent 1/Filter/CCITTFaxDecode"
                   b"/DecodeParms<</K -1/Columns 32/Rows 8/BlackIs1 true>>>>", G4),
        16: stream(b"<</Type/XObject/Subtype/Image/Width 6/Height 5/ColorSpace/DeviceRGB/BitsPerComponent 8"
                   + (b"/SMask 17 0 R" if smask else b"") + b"/Filter/FlateDecode>>", z(b"".join(RGB_ROWS))),
        17: stream(b"<</Type/XObject/Subtype/Image/Width 6/Height 5/ColorSpace/DeviceGray/BitsPerComponent 8/Filter/FlateDecode>>",
                   z(bytes(range(0, 240, 8)))),
        18: stream(b"<</Type/XObject/Subtype/Image/Width 5/Height 3/ColorSpace/DeviceGray/BitsPerComponent 8/Filter[/FlateDecode]"
                   b"/DecodeParms[<</Predictor 2/Colors 1/Columns 5>>]>>", z(_tiff2(GRAY8))),
        19: stream(b"<</Type/XObject/Subtype/Image/Width 8/Height 8/ColorSpace/DeviceRGB/BitsPerComponent 8/Filter[/DCTDecode]>>", JPEG),
        20: stream(b"<</Type/XObject/Subtype/Image/Width 3/Height 2/ColorSpace[/Indexed/DeviceGray 2 21 0 R]/BitsPerComponent 2"
                   b"/Filter/FlateDecode>>", z(bytes([0b00011000, 0b10010000]))),
        21: stream(b"<<>>", bytes([0, 128, 255])),
    }


def mixed_objects(inline: bool = False, smask: bool = False) -> dict[int, bytes]:
    """Three pages; `inline` adds an inline image to page 1 (not in the producer's list, so since V3A-01/06 the site
    gives no fact for it: MIXED_INLINE); `smask` gives object 16 its SMask (since B2 no fact: MIXED_SMASK)."""
    o = image_objects(smask)
    inline = b"q 2 0 0 2 0 0 cm BI /W 2 /H 1 /CS /G /BPC 8 ID \x10\x20 EI Q\n" if inline else b""
    o.update({
        1: b"<</Type/Catalog/Pages 2 0 R>>",
        2: b"<</Type/Pages/Kids[3 0 R 4 0 R 5 0 R]/Count 3/Resources<</XObject<</Ix 11 0 R>>>>>>",
        3: b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]/Contents 6 0 R"
           b"/Resources<</XObject<</Im1 10 0 R/Im2 11 0 R/Fm1 7 0 R/Unused 13 0 R/Im9 12 0 R>>>>>>",
        4: b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]/Contents 8 0 R"
           b"/Resources<</XObject<</A 10 0 R/B 14 0 R/C 15 0 R/D 16 0 R/E 18 0 R/F 19 0 R/G 20 0 R/A2 10 0 R>>>>>>",
        5: b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]>>",
        6: stream(b"<<>>", b"q 10 0 0 10 0 0 cm /Im1 Do /Im2 Do /Fm1 Do Q\n" + inline),
        7: stream(b"<</Type/XObject/Subtype/Form/BBox[0 0 10 10]/Resources<</XObject<</Fi 12 0 R/Fj 10 0 R>>>>>>", b"/Fi Do /Fj Do"),
        8: stream(b"<<>>", b"q 10 0 0 10 0 0 cm /A Do /B Do /C Do /D Do /E Do /F Do /G Do Q"),
    })
    return o


def build_pdf(objs: dict[int, bytes], root: int = 1, *, trailer_extra: bytes = b"") -> bytes:
    out = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
    offs = {}
    for n in sorted(objs):
        offs[n] = len(out)
        out += b"%d 0 obj\n" % n + objs[n] + b"\nendobj\n"
    size = max(objs) + 1
    x = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % size
    out += b"".join((b"%010d 00000 n \n" % offs[n]) if n in offs else b"0000000000 65535 f \n" for n in range(1, size))
    out += b"trailer\n<</Size %d/Root %d 0 R%s>>\nstartxref\n%d\n%%%%EOF\n" % (size, root, trailer_extra, x)
    return bytes(out)


def build_pdf_objstm(objs: dict[int, bytes], root: int = 1) -> bytes:
    """The same objects, with every non-stream object in one object stream and a cross-reference stream."""
    packed = {n: b for n, b in objs.items() if b"stream\n" not in b}
    loose = {n: b for n, b in objs.items() if n not in packed}
    stm_num, xnum = max(objs) + 1, max(objs) + 2
    head, body = b"", b""
    for n in sorted(packed):
        head += b"%d %d " % (n, len(body))
        body += packed[n] + b"\n"
    objstm = stream(b"<</Type/ObjStm/N %d/First %d/Filter/FlateDecode>>" % (len(packed), len(head)), zlib.compress(head + body))
    out = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
    entries = {}
    for n in sorted(loose) + [stm_num]:
        entries[n] = (1, len(out), 0)
        out += b"%d 0 obj\n" % n + (loose[n] if n != stm_num else objstm) + b"\nendobj\n"
    for i, n in enumerate(sorted(packed)):
        entries[n] = (2, stm_num, i)
    x = len(out)
    entries[xnum] = (1, x, 0)
    rows = b"".join(bytes([entries[n][0]]) + entries[n][1].to_bytes(4, "big") + entries[n][2].to_bytes(2, "big")
                    if n in entries else b"\x00" + bytes(6) for n in range(xnum + 1))
    out += b"%d 0 obj\n" % xnum + stream(b"<</Type/XRef/Size %d/W[1 4 2]/Root %d 0 R/Filter/FlateDecode>>" % (xnum + 1, root),
                                         zlib.compress(rows)) + b"\nendobj\n"
    out += b"startxref\n%d\n%%%%EOF\n" % x
    return bytes(out)


def many_names_pdf(count: int) -> bytes:
    """One page whose XObject dictionary holds `count` names, not in sorted order: the first half of the entries name
    one image and the second half another, so insertion order and sorted order give different sequences."""
    o = image_objects()
    names = b"".join(b"/N%03d %d 0 R" % ((k * 37) % count, 10 if k < count // 2 else 11) for k in range(count))
    o.update({1: b"<</Type/Catalog/Pages 2 0 R>>", 2: b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
              3: b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 10 10]/Resources<</XObject<<" + names + b">>>>>>"})
    return build_pdf(o)


def matte_pdf() -> bytes:
    o = mixed_objects(smask=True)
    o[17] = o[17].replace(b"/Filter/FlateDecode", b"/Matte[0 0 0]/Filter/FlateDecode")
    return build_pdf(o)


MIXED = build_pdf(mixed_objects())
MIXED_OBJSTM = build_pdf_objstm(mixed_objects())
MIXED_INLINE = build_pdf(mixed_objects(inline=True))
MIXED_SMASK = build_pdf(mixed_objects(smask=True))      # byte for byte the MIXED pinned before B2 (2026-12-10)

# The oracle (see the module docstring): the producer-method hash of each image object, and the producer's
# enumeration order (image object numbers) for each test PDF.
H = {10: "3d82396f5f7d1bb59f479711629416cde68f2fe9779218e11147bb6673d3659e",   # JPEG, raw stream
     11: "83e5200127de799a97d8129d738a895170a1cff5d73210d8947b291c5713d015",   # Flate RGB, PNG predictor rows 0-4
     12: "2cea59695c7721976859d865ca16cb545dff8e43cd44cef54c5bb9301729aeac",   # 1-bit gray, Decode [1 0]
     13: "a735f9a51575a3767de2d7dedb16dbff69d454d1e162ef8dfc49ac9b5dc58674",   # Indexed over RGB (unused on the page)
     14: "7ea5505c09466c9c83e86d3c317b624f09f09338a55bee26e99824ff3cdb3df2",   # CCITT G4
     15: "728f38706df9701d1721e595ccdc2c3493e399900da2b376890ab218d5d731ab",   # CCITT G4, BlackIs1 true
     16: "83e5200127de799a97d8129d738a895170a1cff5d73210d8947b291c5713d015",   # RGB = 11 (with or without its SMask)
     18: "3fc6cf6cfe499da26290f7f468ada95b459964370cd4131e9bee2baa5d65e12f",   # Flate gray, TIFF predictor
     19: "3d82396f5f7d1bb59f479711629416cde68f2fe9779218e11147bb6673d3659e",   # JPEG, [/DCTDecode] = 10
     20: "2aefdb2491383a47ad83fe1f8487da605eed1418efc74c226ac57becc1d73eab"}   # 2-bit Indexed over gray
ORDER_MIXED = [10, 11, 13, 12, 12, 10, 10, 14, 15, 16, 18, 19, 20, 10, 11]
ORDER_MANY = {101: "J" * 50 + "F" * 51,
              102: "JFFFFJJJJJFFFFJJJJJFFFFFJJJJFFFFFJJJJJFFFFJJJJJFFFFFJJJJFFFFFJJJJFFFFFJJJJJFFFFJJJJJFFFFFJJJJFFFFFJJJJ"}


def oracle(order):
    return [H[x] for x in order]


# ------------------------------------------------------------------------------------------------- enumeration and bytes

def test_mixed_pdf_matches_the_producer_oracle():
    """Page order; images before form contents; an unused image listed; a repeated XObject listed per page and twice
    through a form; inherited resources on page 3; all image classes above."""
    assert pdf_images.image_hashes(MIXED) == oracle(ORDER_MIXED)


def test_object_streams_and_xref_streams_give_the_same_inventory():
    assert MIXED_OBJSTM != MIXED
    assert pdf_images.image_hashes(MIXED_OBJSTM) == oracle(ORDER_MIXED)


@pytest.mark.parametrize("count", [101, 102])
def test_dictionary_order_follows_mupdf_above_100_keys(count):
    """MuPDF keeps a dictionary in file order up to 101 keys and sorts it by key from 102 keys on."""
    want = [H[10] if c == "J" else H[11] for c in ORDER_MANY[count]]
    assert pdf_images.image_hashes(many_names_pdf(count)) == want


# ------------------------------------------------------------------------------------------------- fail closed

def _variant(edit) -> bytes:
    o = mixed_objects()
    edit(o)
    return build_pdf(o)


def _startxref_off_by_one() -> bytes:
    i = MIXED.rindex(b"startxref")
    return MIXED[:i] + b"startxref\n%d\n%%%%EOF\n" % (int(MIXED[i + 10:].split()[0]) + 1)


def _short_length() -> bytes:
    """Object 18's /Length one less than its data: the stream no longer ends at `endstream`."""
    o = mixed_objects()
    n = int(o[18].split(b"/Length ")[1].split(b">>")[0])
    o[18] = o[18].replace(b"/Length %d>>" % n, b"/Length %d>>" % (n - 1))
    return build_pdf(o)


def _encrypted() -> bytes:
    o = mixed_objects()
    o[30] = b"<</Filter/Standard/V 1/R 2/O<00>/U<00>/P -4>>"
    return build_pdf(o, trailer_extra=b"/Encrypt 30 0 R/ID[<00><00>]")


FAIL_CLOSED = {
    "SMask with Matte (MuPDF un-blends; not reproduced)": matte_pdf(),
    "SMask without Matte (B2: the mask is not bound)": MIXED_SMASK,
    "an inline image (rendered, not in the producer's list; V3A-01/06)": MIXED_INLINE,
    "truncated to half": MIXED[: len(MIXED) // 2],
    "truncated before startxref": MIXED[: MIXED.rindex(b"startxref")],
    "startxref offset off by one": _startxref_off_by_one(),
    "an image stream /Length one byte short": _short_length(),
    "encrypted": _encrypted(),
    "not a PDF": b"PK\x03\x04" + MIXED[4:],
    "empty": b"",
    "CMYK Flate image": _variant(lambda o: o.update({11: stream(
        b"<</Type/XObject/Subtype/Image/Width 2/Height 1/ColorSpace/DeviceCMYK/BitsPerComponent 8/Filter/FlateDecode>>",
        zlib.compress(bytes(8)))})),
    "CMYK JPEG (MuPDF re-encodes it)": _variant(lambda o: o.update({10: o[10].replace(b"/DeviceRGB", b"/DeviceCMYK")})),
    "JPX image": _variant(lambda o: o.update({19: o[19].replace(b"/Filter[/DCTDecode]", b"/Filter/JPXDecode")})),
    "16-bit image": _variant(lambda o: o.update({18: stream(
        b"<</Type/XObject/Subtype/Image/Width 1/Height 1/ColorSpace/DeviceGray/BitsPerComponent 16/Filter/FlateDecode>>",
        zlib.compress(b"\x01\x02"))})),
    "image data shorter than its size": _variant(lambda o: o.update({18: stream(
        b"<</Type/XObject/Subtype/Image/Width 5/Height 30/ColorSpace/DeviceGray/BitsPerComponent 8/Filter/FlateDecode>>",
        zlib.compress(bytes(20)))})),
    "corrupt Flate image data": _variant(lambda o: o.update({18: stream(
        b"<</Type/XObject/Subtype/Image/Width 5/Height 3/ColorSpace/DeviceGray/BitsPerComponent 8/Filter/FlateDecode>>",
        b"\x78\x9c\xff\xff\xff\xff")})),
    "an image entry that is a direct dictionary": _variant(lambda o: o.update({5: o[5].replace(
        b"/MediaBox[0 0 200 200]", b"/MediaBox[0 0 200 200]/Resources<</XObject<</Q<</Subtype/Image/Width 1/Height 1>>>>>>")})),
}


@pytest.mark.parametrize("name", sorted(FAIL_CLOSED))
def test_unreadable_or_unsupported_pdf_gives_no_fact(name):
    assert pdf_images.image_hashes(FAIL_CLOSED[name]) is None, name


def test_corrupted_pdfs_never_raise():
    """Single-byte corruption across the file: the reader returns None or an inventory; it never raises."""
    step = max(1, len(MIXED) // 400)
    for pos in range(0, len(MIXED), step):
        b = bytearray(MIXED)
        b[pos] ^= 0x5A
        got = pdf_images.image_hashes(bytes(b))
        assert got is None or isinstance(got, list), pos


def test_tampered_image_stream_changes_only_that_images_hash():
    b = bytearray(MIXED)
    b[MIXED.index(JPEG) + len(JPEG) // 2] ^= 0xFF     # inside object 10's JPEG data (object 19 holds the other copy)
    got = pdf_images.image_hashes(bytes(b))
    want = oracle(ORDER_MIXED)
    changed = [k for k, (x, y) in enumerate(zip(got, want)) if x != y]
    assert len(got) == len(want) and changed == [k for k, x in enumerate(ORDER_MIXED) if x == 10]


# ------------------------------------------------------------------------------------------------- receipt resolution

OCR_TEXT = b"Synthetic OCR text of a content image."
DOC = "sc-2020-wp1-pdf-images"


def _claim(data: bytes, hashes: list[str]):
    """The identity a producer would ship for `data` with the image inventory `hashes` (every third image decorative,
    the others OCR'd to OCR_TEXT), and its text derivative."""
    sha = cc.h(data)
    images = []
    for k, x in enumerate(hashes, 1):
        st = "NOT_REQUIRED_DECORATIVE" if k % 3 == 1 else "DONE"
        images.append({"image_sequence_id": f"IMG:{sha}:{k}", "sequence": k, "image_sha256": x,
                       "location": {"kind": "PDF_PAGE_XOBJECT", "container_part": None, "pdf_page": 1, "body_order": k,
                                    "occurrence_ref": None, "relationship_id": None},
                       "mime_type": "image/png", "pixel_width": None, "pixel_height": None, "size_bytes": None,
                       "ocr_state": st, "ocr_derivative_sha256": cc.h(OCR_TEXT) if st == "DONE" else None})
    text = cc.derivative_text(["Synthetic text of the PDF with images."])
    ident = cc.identity(DOC, data, mime="application/pdf", fmt="PDF", pages=3, pagination="PHYSICAL_PAGES",
                        rep=cc.native_rep(), derivs=[cc.deriv(DOC, text, 1, images_total=len(images))], images=images,
                        research=cc._research("SEARCH_ONLY", False, False, False, True, ["COMPLETENESS_NOT_CHECKED"]))
    return ident, text


def _resolve(ident, data: bytes, text: bytes, *, ocr_bundled=True, edit_claim=None, image_runtime="UNRECORDED"):
    """The producer's records (identity, G07 receipt, admission) follow `ident` after `edit_claim`; the site's fact
    comes from `data` through c16.site_facts; the receipt is resolved by receipts.resolve_receipts."""
    if edit_claim:
        edit_claim(ident)
    occ = [{"image_sequence_id": i["image_sequence_id"], "image_sha256": i["image_sha256"], "ocr_state": i["ocr_state"],
            "ocr_derivative_sha256": i.get("ocr_derivative_sha256")} for i in ident["embedded_images"]]
    arts = cc.eligible_artefacts(ident, data, text, {"anchors": [], "relationships": []}, magic=data[:5].hex() or "00",
                                 fmt="PDF", occurrences=occ)
    adm = cc.eligible_admission(ident, arts)
    derivatives = {cc.h(text): text, **({cc.h(OCR_TEXT): OCR_TEXT} if ocr_bundled else {})}
    facts = c16.site_facts(ident, original=data, derivative=text, derivatives=derivatives, register=cc.REGISTER,
                           exclusion_register=None, ledger=0, anchors=[], relationships=[], admissions=[adm],
                           exchange_issue_count=0, image_runtime=image_runtime)
    issues, verification = receipts.resolve_receipts(
        admissions=[adm], identities=[ident], anchors=[], relationships=[],
        artefacts={receipts.artefact_path(a): receipts.artefact_bytes(a) for a in arts.values()},
        exchange_contract=cc.C21, manifest_register_sha256=cc.REGISTER.config_sha256,
        site_register_sha256=cc.REGISTER.config_sha256, site_facts=facts)
    g07 = [i.code for i in issues if i.where.endswith(":G07_EMBEDDED_IMAGES_ACCOUNTED")]
    return g07, verification.get(adm["admission_id"], {}).get("G07_EMBEDDED_IMAGES_ACCOUNTED"), facts


def test_pdf_image_receipt_is_site_verified():
    ident, text = _claim(MIXED, oracle(ORDER_MIXED))
    g07, state, facts = _resolve(ident, MIXED, text)
    assert g07 == [] and state == "SITE_VERIFIED"
    fact = facts[(cc.h(MIXED), "IMAGE_ACCOUNTING")]["occurrences"]
    assert [o["image_sha256"] for o in fact] == oracle(ORDER_MIXED)
    assert [o["image_sequence_id"] for o in fact] == [f"IMG:{cc.h(MIXED)}:{k}" for k in range(1, len(ORDER_MIXED) + 1)]


def _swap_first_distinct(ident):
    ims = ident["embedded_images"]
    a, b = next((x, y) for x in range(len(ims)) for y in range(x + 1, len(ims)) if ims[x]["image_sha256"] != ims[y]["image_sha256"])
    ims[a]["image_sha256"], ims[b]["image_sha256"] = ims[b]["image_sha256"], ims[a]["image_sha256"]


def _drop_and_renumber(ident):
    ims = ident["embedded_images"]
    ims.pop(1)
    for k, i in enumerate(ims, 1):
        i["image_sequence_id"] = i["image_sequence_id"].rsplit(":", 1)[0] + f":{k}"
        i["sequence"] = k


def _extra(ident):
    ims = ident["embedded_images"]
    ims.append(dict(ims[-1], image_sequence_id=ims[-1]["image_sequence_id"].rsplit(":", 1)[0] + f":{len(ims) + 1}"))


CLAIM_EDITS = {
    "tampered image hash claimed": lambda i: i["embedded_images"][4].update(image_sha256="0" * 64),
    "one image dropped from the claim, sequence renumbered": _drop_and_renumber,
    "last image dropped from the claim": lambda i: i["embedded_images"].pop(),
    "two images reordered in the claim": _swap_first_distinct,
    "an image claimed that the PDF does not have": _extra,
    "a sequence id that is not the PDF's position": lambda i: i["embedded_images"][0].update(
        image_sequence_id=i["embedded_images"][0]["image_sequence_id"] + "0"),
    "the same sequence id claimed twice": lambda i: i["embedded_images"][1].update(
        image_sequence_id=i["embedded_images"][0]["image_sequence_id"]),
}


@pytest.mark.parametrize("name", sorted(CLAIM_EDITS))
def test_claims_that_differ_from_the_pdf_are_site_mismatches(name):
    ident, text = _claim(MIXED, oracle(ORDER_MIXED))
    g07, state, _ = _resolve(ident, MIXED, text, edit_claim=CLAIM_EDITS[name])
    assert g07 == ["C16_RECEIPT_SITE_MISMATCH"] and state is None, name


def test_images_claimed_in_a_pdf_without_images_mismatch():
    data = cc.pdf(1, "wp1-no-images")
    ident, text = _claim(data, [H[10], H[11]])
    g07, state, facts = _resolve(ident, data, text)
    assert facts[(cc.h(data), "IMAGE_ACCOUNTING")] == {"occurrences": []}
    assert g07 == ["C16_RECEIPT_SITE_MISMATCH"] and state is None


def test_ocr_derivative_not_bundled_mismatches():
    ident, text = _claim(MIXED, oracle(ORDER_MIXED))
    g07, state, _ = _resolve(ident, MIXED, text, ocr_bundled=False)
    assert g07 == ["C16_RECEIPT_SITE_MISMATCH"] and state is None


@pytest.mark.parametrize("name", ["truncated to half", "SMask with Matte (MuPDF un-blends; not reproduced)",
                                  "SMask without Matte (B2: the mask is not bound)"])
def test_unreadable_pdf_is_unverifiable(name):
    """The claim is what the producer would assert, but the site cannot reproduce it: no fact, fail closed."""
    data = FAIL_CLOSED[name]
    ident, text = _claim(data, oracle(ORDER_MIXED))
    g07, state, facts = _resolve(ident, data, text)
    assert (cc.h(data), "IMAGE_ACCOUNTING") not in facts
    assert g07 == ["C16_RECEIPT_UNVERIFIABLE"] and state is None


# ----------------------------------------------------------------------------------------------- R1 / R2 runtimes

def _gen(*tools):
    return {"pinned_inputs": {"tools": [{"name": "mimamsa-producer", "version": "1"}, *tools]}}


PYMUPDF, MUPDF = {"name": "PyMuPDF", "version": "1.26.6"}, {"name": "MuPDF", "version": "1.26.11"}

RUNTIME_CASES = {
    "verified pair": (_gen(PYMUPDF, MUPDF), "VERIFIED"),
    "nothing recorded (pre-R2 generation)": (_gen(), "UNRECORDED"),
    "no manifest": (None, "UNRECORDED"),
    "other PyMuPDF release": (_gen(dict(PYMUPDF, version="1.26.7"), MUPDF), "UNVERIFIED"),
    "other MuPDF release": (_gen(PYMUPDF, dict(MUPDF, version="1.27.0")), "UNVERIFIED"),
    "PyMuPDF without MuPDF": (_gen(PYMUPDF), "UNVERIFIED"),
    "MuPDF without PyMuPDF": (_gen(MUPDF), "UNVERIFIED"),
    "PyMuPDF recorded twice, different versions": (_gen(PYMUPDF, dict(PYMUPDF, version="1.25.0"), MUPDF), "UNVERIFIED"),
}


@pytest.mark.parametrize("name", sorted(RUNTIME_CASES))
def test_extraction_runtime_state(name):
    manifest, want = RUNTIME_CASES[name]
    assert pdf_images.extraction_runtime_state(manifest) == want


def test_this_site_runs_a_verified_zlib():
    """The oracle hashes in this file were produced with zlib 1.3.1; a site on another zlib fails closed (below)."""
    assert pdf_images.zlib_runtime_verified(), zlib.ZLIB_RUNTIME_VERSION


@pytest.mark.parametrize("state", ["VERIFIED", "UNRECORDED"])
def test_verified_or_legacy_runtime_still_site_verifies(state):
    ident, text = _claim(MIXED, oracle(ORDER_MIXED))
    g07, verified, _ = _resolve(ident, MIXED, text, image_runtime=state)
    assert g07 == [] and verified == "SITE_VERIFIED"


def test_unverified_extraction_runtime_is_unverifiable():
    """R2: a true claim from an unverified PyMuPDF/MuPDF release is not site-verified: no fact, fail closed."""
    ident, text = _claim(MIXED, oracle(ORDER_MIXED))
    g07, verified, facts = _resolve(ident, MIXED, text, image_runtime="UNVERIFIED")
    assert (cc.h(MIXED), "IMAGE_ACCOUNTING") not in facts
    assert g07 == ["C16_RECEIPT_UNVERIFIABLE"] and verified is None


def test_unverified_zlib_fails_closed(monkeypatch):
    """R1: on an unverified zlib the site cannot reproduce re-encoded PNG bytes, so it supplies no fact."""
    monkeypatch.setattr(pdf_images, "VERIFIED_ZLIB_RUNTIMES", frozenset({"0.0.0-not-this-one"}))
    assert pdf_images.image_hashes(MIXED) is None
    ident, text = _claim(MIXED, oracle(ORDER_MIXED))
    g07, verified, facts = _resolve(ident, MIXED, text)
    assert (cc.h(MIXED), "IMAGE_ACCOUNTING") not in facts
    assert g07 == ["C16_RECEIPT_UNVERIFIABLE"] and verified is None


# ----------------------------------------------------------------------------------------------- V3A-01 / 06 / 14
#
# Membership (the producer's list) against the render census (what a renderer paints). The expected membership orders
# (MEMBERSHIP_ORACLE) and rendered-image counts (POPPLER_RENDERED) below are INDEPENDENT ORACLES computed once over
# these exact bytes, outside the importer: PyMuPDF 1.26.6 / MuPDF 1.26.11 `page.get_images(full=True)` for membership
# and Poppler `pdfimages -list` (rows of type image or stencil) for rendered occurrences. Evidence:
# legal_knowledge/audit_work/V3-STREAM-A/V3A_FIXES/WP1_IMAGE_OCCURRENCE.md.

GRAY2 = zlib.compress(b"\x10\x80\xc0\xff")
IM_GRAY = stream(b"<</Type/XObject/Subtype/Image/Width 2/Height 2/ColorSpace/DeviceGray/BitsPerComponent 8/Filter/FlateDecode>>", GRAY2)
IDENT = b"q 10 0 0 10 0 0 cm "


def _pdf(page: bytes, content: bytes | None, extra: dict[int, bytes]) -> bytes:
    """One page (object 3) with page dictionary entries `page`, content `content` (object 4), and objects `extra`."""
    o = {1: b"<</Type/Catalog/Pages 2 0 R>>", 2: b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
         3: b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 100 100]" + page + (b"/Contents 4 0 R" if content is not None else b"") + b">>"}
    if content is not None:
        o[4] = stream(b"<<>>", content)
    o.update(extra)
    return build_pdf(o)


def _jpeg_variant(sm: bytes = b"", mask: bytes = b"", extra: dict | None = None, cs: bytes = b"/DeviceRGB") -> bytes:
    """Codex's jpeg_mask case (V3A-14): one DCT image, optionally with an /SMask or /Mask entry."""
    ex = {10: stream(b"<</Type/XObject/Subtype/Image/Width 8/Height 8/ColorSpace" + cs + b"/BitsPerComponent 8" + sm + mask
                     + b"/Filter/DCTDecode>>", JPEG)}
    ex.update(extra or {})
    return _pdf(b"/Resources<</XObject<</Im0 10 0 R>>>>", IDENT + b"/Im0 Do Q", ex)


SMASK_PLAIN = stream(b"<</Type/XObject/Subtype/Image/Width 8/Height 8/ColorSpace/DeviceGray/BitsPerComponent 8/Filter/FlateDecode>>",
                     zlib.compress(bytes(range(0, 256, 4))))
SMASK_MATTE = SMASK_PLAIN.replace(b"/Filter/FlateDecode", b"/Matte[0 0 0]/Filter/FlateDecode")
STENCIL = stream(b"<</Type/XObject/Subtype/Image/Width 8/Height 8/ImageMask true/Filter/FlateDecode>>", zlib.compress(bytes(8)))
FORM = b"<</Type/XObject/Subtype/Form/BBox[0 0 10 10]"


def _gs_pdf(content: bytes, extra: dict | None = None, xo: bytes = b"") -> bytes:
    """B2: image 10 on a page whose ExtGState G1 sets a luminosity soft mask (group 30, which paints no image), G0 sets
    /SMask /None and G2 only a constant alpha."""
    ex = {10: IM_GRAY, 30: stream(FORM + b"/Group<</S/Transparency/CS/DeviceGray>>>>", b"0.5 g 0 0 10 10 re f")}
    ex.update(extra or {})
    return _pdf(b"/Resources<</XObject<</Im0 10 0 R" + xo + b">>/ExtGState<</G1<</Type/ExtGState/SMask<</Type/Mask"
                b"/S/Luminosity/G 30 0 R>>>>/G0<</Type/ExtGState/SMask/None>>/G2<</Type/ExtGState/ca 0.5>>>>>>",
                content, ex)

OCC = {
    # V3A-01 / 06: Codex's `synthetic` PDF - one XObject drawn twice on one page
    "drawn twice": _pdf(b"/Resources<</XObject<</Im0 10 0 R>>>>",
                        b"q 16 0 0 16 0 0 cm /Im0 Do Q q 8 0 0 8 24 0 cm /Im0 Do Q", {10: IM_GRAY}),
    "drawn once": _pdf(b"/Resources<</XObject<</Im0 10 0 R>>>>", IDENT + b"/Im0 Do Q", {10: IM_GRAY}),
    # nested forms: page -> Fm1 -> Fm2 -> image 11; Fm3 has no /Resources and paints the page's image 10
    "nested forms": _pdf(b"/Resources<</XObject<</Im0 10 0 R/Fm1 20 0 R/Fm3 22 0 R>>>>", IDENT + b"/Fm1 Do /Fm3 Do /Fm1 Do Q",
                         {10: IM_GRAY, 11: image_objects()[11],
                          20: stream(FORM + b"/Resources<</XObject<</Fm2 21 0 R>>>>/Matrix[2 0 0 2 1 1]>>", b"/Fm2 Do"),
                          21: stream(FORM + b"/Resources<</XObject<</In 11 0 R>>>>>>", b"q 0.5 0 0 0.5 0 0 cm /In Do Q"),
                          22: stream(FORM + b">>", b"/Im0 Do")}),
    "listed, never drawn": _pdf(b"/Resources<</XObject<</Im0 10 0 R>>>>", b"0 0 m 10 10 l S", {10: IM_GRAY}),
    "inline gray": _pdf(b"", b"q 2 0 0 2 0 0 cm BI /W 2 /H 1 /CS /G /BPC 8 ID \x10\x20 EI Q", {}),
    "inline CCITT": _pdf(b"", b"q 32 0 0 8 0 0 cm BI /W 32 /H 8 /BPC 1 /CS /G /F /CCF /DP <</K -1/Columns 32/Rows 8>> ID "
                         + G4 + b"\nEI Q", {}),
    "inline beside a listed image": _pdf(b"/Resources<</XObject<</Im0 10 0 R>>>>",
                                         IDENT + b"/Im0 Do Q BI /W 2 /H 1 /CS /G /BPC 8 ID \x10\x20 EI", {10: IM_GRAY}),
    "image on an annotation appearance": _pdf(
        b"/Annots[<</Type/Annot/Subtype/Stamp/Rect[0 0 50 50]/AP<</N 20 0 R>>>>]", b"",
        {10: IM_GRAY, 20: stream(FORM + b"/Resources<</XObject<</Im0 10 0 R>>>>>>", IDENT + b"/Im0 Do Q")}),
    "image in a tiling pattern": _pdf(
        b"/Resources<</Pattern<</P1 20 0 R>>>>", b"/Pattern cs /P1 scn 0 0 100 100 re f",
        {10: IM_GRAY, 20: stream(b"<</PatternType 1/PaintType 1/TilingType 1/BBox[0 0 10 10]/XStep 10/YStep 10"
                                 b"/Resources<</XObject<</Im0 10 0 R>>>>>>", IDENT + b"/Im0 Do Q")}),
    "image in a Type 3 glyph": _pdf(
        b"/Resources<</Font<</T3 20 0 R>>>>", b"BT /T3 12 Tf 10 10 Td (a) Tj ET",
        {10: IM_GRAY, 20: b"<</Type/Font/Subtype/Type3/FontBBox[0 0 10 10]/FontMatrix[0.1 0 0 0.1 0 0]/CharProcs<</a 21 0 R>>"
                          b"/Encoding<</Type/Encoding/Differences[97/a]>>/FirstChar 97/LastChar 97/Widths[10]"
                          b"/Resources<</XObject<</Im0 10 0 R>>>>>>",
         21: stream(b"<<>>", b"10 0 0 0 10 10 d1 q 10 0 0 10 0 0 cm /Im0 Do Q")}),
    "image in a soft-mask group": _pdf(
        b"/Resources<</ExtGState<</G1<</Type/ExtGState/SMask<</Type/Mask/S/Luminosity/G 20 0 R>>>>>>>>",
        b"/G1 gs 0 0 100 100 re f",
        {10: IM_GRAY, 20: stream(FORM + b"/Group<</S/Transparency/CS/DeviceGray>>/Resources<</XObject<</Im0 10 0 R>>>>>>",
                                 IDENT + b"/Im0 Do Q")}),
    "unreadable content (LZW content stream)": _pdf(b"/Resources<</XObject<</Im0 10 0 R>>>>", None,
                                                     {10: IM_GRAY, 3: b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 100 100]"
                                                      b"/Resources<</XObject<</Im0 10 0 R>>>>/Contents 4 0 R>>",
                                                      4: stream(b"<</Filter/LZWDecode>>", b"\x80\x0b\x60\x50\x22\x0c\x0c\x85\x01")}),
    "form that draws itself": _pdf(b"/Resources<</XObject<</Fm1 20 0 R>>>>", b"/Fm1 Do",
                                   {20: stream(FORM + b"/Resources<</XObject<</Fm1 20 0 R>>>>>>", b"/Fm1 Do")}),
    # V3A-14: mask and class support before the JPEG return
    "JPEG": _jpeg_variant(),
    "JPEG + SMask without Matte": _jpeg_variant(sm=b"/SMask 11 0 R", extra={11: SMASK_PLAIN}),
    "JPEG + SMask with Matte": _jpeg_variant(sm=b"/SMask 11 0 R", extra={11: SMASK_MATTE}),
    # owner decision B2 (2026-12-10): a soft mask whose samples are not bound gives no fact
    "Flate + SMask without Matte": _pdf(b"/Resources<</XObject<</Im0 10 0 R>>>>", IDENT + b"/Im0 Do Q",
                                        {10: IM_GRAY.replace(b"/Filter", b"/SMask 11 0 R/Filter"), 11: SMASK_PLAIN}),
    "SMask reference to a missing object": _pdf(b"/Resources<</XObject<</Im0 10 0 R>>>>", IDENT + b"/Im0 Do Q",
                                                {10: IM_GRAY.replace(b"/Filter", b"/SMask 99 0 R/Filter")}),
    "image under a graphics-state soft mask": _gs_pdf(IDENT + b"/G1 gs /Im0 Do Q"),
    "graphics-state soft mask in force on a form's image": _gs_pdf(
        b"/G1 gs /Fm1 Do", {20: stream(FORM + b"/Resources<</XObject<</Im0 10 0 R>>>>>>", IDENT + b"/Im0 Do Q")},
        xo=b"/Fm1 20 0 R"),
    "graphics-state soft mask ended by Q": _gs_pdf(b"q /G1 gs Q " + IDENT + b"/Im0 Do Q"),
    "graphics-state soft mask reset by /SMask /None": _gs_pdf(b"/G1 gs /G0 gs " + IDENT + b"/Im0 Do Q"),
    "ExtGState without a soft mask": _gs_pdf(b"/G2 gs " + IDENT + b"/Im0 Do Q"),
    "JPEG + colour-key Mask": _jpeg_variant(mask=b"/Mask[0 255 0 255 0 255]"),
    "JPEG + stencil Mask": _jpeg_variant(mask=b"/Mask 11 0 R", extra={11: STENCIL}),
    "Flate + colour-key Mask": _pdf(b"/Resources<</XObject<</Im0 10 0 R>>>>", IDENT + b"/Im0 Do Q",
                                    {10: IM_GRAY.replace(b"/Filter", b"/Mask[0 16]/Filter")}),
    "stencil image mask": _pdf(b"/Resources<</XObject<</Im0 10 0 R>>>>", IDENT + b"0 g /Im0 Do Q", {10: STENCIL}),
    "JPX image": _pdf(b"/Resources<</XObject<</Im0 10 0 R>>>>", IDENT + b"/Im0 Do Q",
                      {10: stream(b"<</Type/XObject/Subtype/Image/Width 8/Height 8/ColorSpace/DeviceRGB/BitsPerComponent 8"
                                  b"/Filter/JPXDecode>>", b"\x00\x00\x00\x0cjP  \r\n\x87\n")}),
    "LZW image": _pdf(b"/Resources<</XObject<</Im0 10 0 R>>>>", IDENT + b"/Im0 Do Q",
                      {10: stream(b"<</Type/XObject/Subtype/Image/Width 2/Height 2/ColorSpace/DeviceGray/BitsPerComponent 8"
                                  b"/Filter/LZWDecode>>", b"\x80\x0b\x60\x50\x22\x0c\x0c\x85\x01")}),
    "CMYK JPEG": _jpeg_variant(cs=b"/DeviceCMYK"),
    "Lab image": _pdf(b"/Resources<</XObject<</Im0 10 0 R>>>>", IDENT + b"/Im0 Do Q",
                      {10: IM_GRAY.replace(b"/DeviceGray", b"[/Lab<</WhitePoint[0.95 1 1.09]>>]")}),
}

# reason codes per case (empty: the site gives a fact)
REASONS = {
    "drawn twice": [], "drawn once": [], "nested forms": [], "listed, never drawn": [],
    "inline gray": ["INLINE_IMAGE"], "inline CCITT": ["INLINE_IMAGE"], "inline beside a listed image": ["INLINE_IMAGE"],
    "image on an annotation appearance": ["IMAGE_ON_ANNOTATION"], "image in a tiling pattern": ["IMAGE_IN_PATTERN"],
    "image in a Type 3 glyph": ["IMAGE_IN_TYPE3_GLYPH"], "image in a soft-mask group": ["IMAGE_IN_SOFTMASK_GROUP"],
    "unreadable content (LZW content stream)": ["CONTENT_UNREADABLE"], "form that draws itself": ["FORM_RECURSION"],
    "JPEG": [], "JPEG + SMask without Matte": ["SMASK_NOT_BOUND"], "JPEG + SMask with Matte": ["SMASK_MATTE"],
    "Flate + SMask without Matte": ["SMASK_NOT_BOUND"], "SMask reference to a missing object": ["SMASK_INVALID"],
    "image under a graphics-state soft mask": ["GSTATE_SMASK_NOT_BOUND"],
    "graphics-state soft mask in force on a form's image": ["GSTATE_SMASK_NOT_BOUND"],
    "graphics-state soft mask ended by Q": [], "graphics-state soft mask reset by /SMask /None": [],
    "ExtGState without a soft mask": [],
    "JPEG + colour-key Mask": ["MASK_COLOR_KEY"], "JPEG + stencil Mask": ["MASK_STENCIL"],
    "Flate + colour-key Mask": ["MASK_COLOR_KEY"], "stencil image mask": ["IMAGE_MASK_STENCIL"],
    "JPX image": ["FILTER_UNSUPPORTED"], "LZW image": ["FILTER_UNSUPPORTED"], "CMYK JPEG": ["JPEG_CMYK"],
    "Lab image": ["COLORSPACE_UNSUPPORTED"],
}
# (rendered XObject draws, rendered inline images) from the site's census
CENSUS = {
    "drawn twice": (2, 0), "drawn once": (1, 0), "nested forms": (3, 0), "listed, never drawn": (0, 0),
    "inline gray": (0, 1), "inline CCITT": (0, 1), "inline beside a listed image": (1, 1),
    "image on an annotation appearance": (1, 0), "image in a tiling pattern": (1, 0), "image in a Type 3 glyph": (1, 0),
    "image in a soft-mask group": (1, 0), "form that draws itself": (0, 0),
}
# the producer's membership (image object numbers in order) - PyMuPDF oracle
MEMBERSHIP_ORACLE = {
    'CMYK JPEG': [10],
    'Flate + colour-key Mask': [10],
    'JPEG': [10],
    'JPEG + SMask with Matte': [10],
    'JPEG + SMask without Matte': [10],
    'JPEG + colour-key Mask': [10],
    'JPEG + stencil Mask': [10],
    'JPX image': [10],
    'LZW image': [10],
    'Lab image': [10],
    'drawn once': [10],
    'drawn twice': [10],
    'form that draws itself': [],
    'image in a Type 3 glyph': [],
    'image in a soft-mask group': [],
    'image in a tiling pattern': [],
    'image on an annotation appearance': [],
    'inline CCITT': [],
    'inline beside a listed image': [10],
    'inline gray': [],
    'listed, never drawn': [10],
    'nested forms': [10, 11],
    'stencil image mask': [10],
    'unreadable content (LZW content stream)': [10],
    # B2 fixtures (2026-12-10), same PyMuPDF oracle
    'Flate + SMask without Matte': [10],
    'SMask reference to a missing object': [10],
    'image under a graphics-state soft mask': [10],
    "graphics-state soft mask in force on a form's image": [10, 10],
    'graphics-state soft mask ended by Q': [10],
    'graphics-state soft mask reset by /SMask /None': [10],
    'ExtGState without a soft mask': [10],
}
# Poppler `pdfimages -list` rendered rows (image + stencil), for the cases where Poppler lists anything
POPPLER_RENDERED = {
    'drawn twice': 2,
    'drawn once': 1,
    'nested forms': 3,
    'listed, never drawn': 0,
    'inline gray': 1,
    'inline CCITT': 1,
    'inline beside a listed image': 2,
    'image on an annotation appearance': 1,
    'image in a soft-mask group': 1,
}
# Poppler lists nothing for the tiling-pattern and Type 3 cases, which the census counts (it reads every pattern and
# glyph a page's resources define, used or not: conservative, so the disagreement can only refuse, never admit).
# the producer's hashes (PyMuPDF extract_image) for the cases where the site gives a fact
PRODUCER_HASHES = {
    'drawn twice': ['6337092b0957f5de186f0dcf25eebfe22cfbc9795f5258482a52d820f2d05c47'],
    'drawn once': ['6337092b0957f5de186f0dcf25eebfe22cfbc9795f5258482a52d820f2d05c47'],
    'nested forms': ['6337092b0957f5de186f0dcf25eebfe22cfbc9795f5258482a52d820f2d05c47', '83e5200127de799a97d8129d738a895170a1cff5d73210d8947b291c5713d015'],
    'listed, never drawn': ['6337092b0957f5de186f0dcf25eebfe22cfbc9795f5258482a52d820f2d05c47'],
    'JPEG': ['3d82396f5f7d1bb59f479711629416cde68f2fe9779218e11147bb6673d3659e'],
    'graphics-state soft mask ended by Q': ['6337092b0957f5de186f0dcf25eebfe22cfbc9795f5258482a52d820f2d05c47'],
    'graphics-state soft mask reset by /SMask /None': ['6337092b0957f5de186f0dcf25eebfe22cfbc9795f5258482a52d820f2d05c47'],
    'ExtGState without a soft mask': ['6337092b0957f5de186f0dcf25eebfe22cfbc9795f5258482a52d820f2d05c47'],
}
# B2 (2026-12-10): the producer hashes these (its hash ignores the soft mask), the site refuses them: the receipt would
# bind the colour samples only. Pinned to show the refusal is a binding decision, not a reproduction failure.
PRODUCER_HASHES_REFUSED_B2 = {
    'JPEG + SMask without Matte': ['3d82396f5f7d1bb59f479711629416cde68f2fe9779218e11147bb6673d3659e'],
    'Flate + SMask without Matte': ['6337092b0957f5de186f0dcf25eebfe22cfbc9795f5258482a52d820f2d05c47'],
    'image under a graphics-state soft mask': ['6337092b0957f5de186f0dcf25eebfe22cfbc9795f5258482a52d820f2d05c47'],
    "graphics-state soft mask in force on a form's image": ['6337092b0957f5de186f0dcf25eebfe22cfbc9795f5258482a52d820f2d05c47', '6337092b0957f5de186f0dcf25eebfe22cfbc9795f5258482a52d820f2d05c47'],
}


@pytest.mark.parametrize("name", sorted(OCC))
def test_reason_codes_per_class(name):
    a = pdf_images.analyse(OCC[name])
    assert a["reasons"] == REASONS[name], (name, a["reasons"])
    assert set(a["reasons"]) <= pdf_images.REASON_CODES
    assert (a["hashes"] is None) == bool(REASONS[name])
    assert pdf_images.image_hashes(OCC[name]) == a["hashes"]
    if name in PRODUCER_HASHES:
        assert a["hashes"] == PRODUCER_HASHES[name], name


@pytest.mark.parametrize("name", sorted(MEMBERSHIP_ORACLE))
def test_membership_follows_the_producer_oracle(name):
    """The site's membership walk equals the producer's list for every fixture (independent PyMuPDF oracle)."""
    assert pdf_images.analyse(OCC[name], hashes=False)["membership"] == MEMBERSHIP_ORACLE[name]


@pytest.mark.parametrize("name", sorted(CENSUS))
def test_render_census_counts(name):
    a = pdf_images.analyse(OCC[name], hashes=False)
    got = (sum(o["kind"] == "XOBJECT" for o in a["census"]), sum(o["kind"] == "INLINE" for o in a["census"]))
    assert got == CENSUS[name], name
    if name in POPPLER_RENDERED:          # page-content paints agree with Poppler's count where Poppler lists them
        assert sum(got) == POPPLER_RENDERED[name], name


def test_repeated_draw_is_one_resource_and_two_occurrences_in_order():
    """Codex's synthetic: the producer lists one resource; the census records both paints, in order, with their
    transforms; the fact is the single listed resource (G07 binds membership; the repeat is the same bytes)."""
    a = pdf_images.analyse(OCC["drawn twice"])
    assert a["membership"] == [10] and len(a["hashes"]) == 1
    assert [(o["order"], o["page"], o["surface"], o["num"], o["ctm"]) for o in a["census"]] == [
        (1, 1, "PAGE", 10, [16.0, 0.0, 0.0, 16.0, 0.0, 0.0]), (2, 1, "PAGE", 10, [8.0, 0.0, 0.0, 8.0, 24.0, 0.0])]
    s = pdf_images.census_summary(a)
    assert (s["membership"], s["rendered"], s["repeated_draws"]) == (1, 2, 1)
    assert a["hashes"] == pdf_images.analyse(OCC["drawn once"])["hashes"]


def test_nested_form_transforms_compose():
    a = pdf_images.analyse(OCC["nested forms"], hashes=False)
    assert [(o["surface"], o["num"], o["ctm"]) for o in a["census"]] == [
        ("FORM", 11, [10.0, 0.0, 0.0, 10.0, 10.0, 10.0]), ("FORM", 10, [10.0, 0.0, 0.0, 10.0, 0.0, 0.0]),
        ("FORM", 11, [10.0, 0.0, 0.0, 10.0, 10.0, 10.0])]


def test_jpeg_masks_are_checked_before_the_jpeg_return():
    """V3A-14 and owner decision B2 (2026-12-10): a plain JPEG gives the raw JPEG hash; a JPEG with any mask - a soft
    mask without /Matte included (its samples are not bound by the hash) - gives no fact."""
    plain = pdf_images.analyse(OCC["JPEG"])
    soft = pdf_images.analyse(OCC["JPEG + SMask without Matte"])
    assert plain["hashes"] == [H[10]] and soft["hashes"] is None and soft["reasons"] == ["SMASK_NOT_BOUND"]
    assert [o["smask"] for o in soft["census"]] == [True] and [o["smask"] for o in plain["census"]] == [False]
    for name in ("JPEG + SMask without Matte", "JPEG + SMask with Matte", "JPEG + colour-key Mask", "JPEG + stencil Mask"):
        assert pdf_images.image_hashes(OCC[name]) is None, name


# ----------------------------------------------------------------------------------------------- B2: soft masks not bound

@pytest.mark.parametrize("name", sorted(PRODUCER_HASHES_REFUSED_B2))
def test_soft_mask_refusal_is_not_a_reproduction_failure(name):
    """The producer hashes the colour samples only - the same bytes the site gives for the unmasked image - but the site
    refuses to bind them, because the soft mask's contribution would be unbound (B2). No other reason is reported."""
    unmasked = {'JPEG + SMask without Matte': "JPEG", 'Flate + SMask without Matte': "drawn once",
                'image under a graphics-state soft mask': "drawn once",
                "graphics-state soft mask in force on a form's image": "drawn once"}[name]
    a = pdf_images.analyse(OCC[name])
    assert a["hashes"] is None and len(a["reasons"]) == 1 and a["reasons"][0] in {"SMASK_NOT_BOUND", "GSTATE_SMASK_NOT_BOUND"}
    assert a["membership"] == MEMBERSHIP_ORACLE[name]
    assert set(PRODUCER_HASHES_REFUSED_B2[name]) == set(pdf_images.analyse(OCC[unmasked])["hashes"])


def test_mixed_fixture_with_its_soft_mask_is_refused_and_without_it_verifies():
    """The pinned WP-1 fixture with object 16's SMask (MIXED_SMASK) now gives no fact; the same PDF without the SMask
    (MIXED) gives the unchanged oracle hashes (the producer's hash of object 16 is the same either way)."""
    a = pdf_images.analyse(MIXED_SMASK)
    assert a["hashes"] is None and a["reasons"] == ["SMASK_NOT_BOUND"]
    assert a["membership"] == pdf_images.analyse(MIXED)["membership"] == ORDER_MIXED
    assert pdf_images.image_hashes(MIXED) == oracle(ORDER_MIXED)
    assert pdf_images.census_summary(a)["smask_draws"] == 1


def test_graphics_state_soft_mask_is_tracked_through_q_and_forms():
    on = pdf_images.analyse(OCC["image under a graphics-state soft mask"])
    form = pdf_images.analyse(OCC["graphics-state soft mask in force on a form's image"])
    assert [o["gs_smask"] for o in on["census"]] == [True] and [o["surface"] for o in form["census"]] == ["FORM"]
    assert [o["gs_smask"] for o in form["census"]] == [True]
    for name in ("graphics-state soft mask ended by Q", "graphics-state soft mask reset by /SMask /None",
                 "ExtGState without a soft mask"):
        a = pdf_images.analyse(OCC[name])
        assert [o["gs_smask"] for o in a["census"]] == [False] and a["hashes"] == PRODUCER_HASHES[name], name
    s = pdf_images.census_summary(on)
    assert (s["gstate_smask_draws"], s["smask_draws"]) == (1, 0)


def test_unresolvable_graphics_state_soft_mask_counts_as_in_force():
    """Fail closed: an ExtGState /SMask that is neither /None nor a usable mask dictionary is treated as in force."""
    data = _pdf(b"/Resources<</XObject<</Im0 10 0 R>>/ExtGState<</G9<</Type/ExtGState/SMask 99 0 R>>>>>>",
                b"/G9 gs " + IDENT + b"/Im0 Do Q", {10: IM_GRAY})
    assert pdf_images.analyse(data)["reasons"] == ["GSTATE_SMASK_NOT_BOUND"]


def test_soft_mask_codes_are_declared():
    assert {"SMASK_NOT_BOUND", "GSTATE_SMASK_NOT_BOUND"} <= pdf_images.REASON_CODES


def test_every_reason_is_a_declared_code():
    for data in list(OCC.values()) + list(FAIL_CLOSED.values()):
        assert set(pdf_images.analyse(data)["reasons"]) <= pdf_images.REASON_CODES


@pytest.mark.parametrize("name", sorted(FAIL_CLOSED))
def test_fail_closed_cases_carry_a_reason(name):
    a = pdf_images.analyse(FAIL_CLOSED[name])
    assert a["hashes"] is None and a["reasons"], name


# ------------------------------------------------------------------------------------------- empty declared lists (V3A-01)

def _empty_claim(data: bytes):
    ident, _text = _claim(data, [])
    return ident


EMPTY_LIST_CASES = {
    "no images at all": (cc.pdf(1, "wp1-empty-ok"), []),
    "one image drawn twice": (OCC["drawn twice"], ["C16_IMAGE_EMPTY_LIST_CONTRADICTED"]),
    "an image listed but never drawn": (OCC["listed, never drawn"], ["C16_IMAGE_EMPTY_LIST_CONTRADICTED"]),
    "only an inline image": (OCC["inline CCITT"], ["C16_IMAGE_CLASS_INLINE_IMAGE", "C16_IMAGE_EMPTY_LIST_CONTRADICTED"]),
    "only an annotation image": (OCC["image on an annotation appearance"],
                                 ["C16_IMAGE_CLASS_IMAGE_ON_ANNOTATION", "C16_IMAGE_EMPTY_LIST_CONTRADICTED"]),
    "an image in a nested form": (OCC["nested forms"], ["C16_IMAGE_EMPTY_LIST_CONTRADICTED"]),
    "a masked JPEG": (OCC["JPEG + SMask with Matte"], ["C16_IMAGE_CLASS_SMASK_MATTE", "C16_IMAGE_EMPTY_LIST_CONTRADICTED"]),
    "a soft-masked JPEG without Matte (B2)": (OCC["JPEG + SMask without Matte"],
                                              ["C16_IMAGE_CLASS_SMASK_NOT_BOUND", "C16_IMAGE_EMPTY_LIST_CONTRADICTED"]),
    "an unreadable PDF": (MIXED[: len(MIXED) // 2], ["C16_IMAGE_CLASS_PDF_UNREADABLE", "C16_IMAGE_EMPTY_LIST_UNVERIFIED"]),
    "unreadable content, no listed image": (_pdf(b"", None, {3: b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 100 100]/Contents 4 0 R>>",
                                                            4: stream(b"<</Filter/LZWDecode>>", b"\x80\x0b\x60\x50\x22\x0c\x0c\x85\x01")}),
                                            ["C16_IMAGE_CLASS_CONTENT_UNREADABLE", "C16_IMAGE_EMPTY_LIST_UNVERIFIED"]),
}


@pytest.mark.parametrize("name", sorted(EMPTY_LIST_CASES))
def test_empty_declared_list_is_verified_from_the_bytes(name):
    data, want = EMPTY_LIST_CASES[name]
    assert c16.image_issues(_empty_claim(data), data) == want, name


def test_non_empty_list_reports_class_reasons_too():
    ident, _ = _claim(MIXED_INLINE, oracle(ORDER_MIXED))
    assert c16.image_issues(ident, MIXED_INLINE) == ["C16_IMAGE_CLASS_INLINE_IMAGE"]
    ident, _ = _claim(MIXED, oracle(ORDER_MIXED))
    assert c16.image_issues(ident, MIXED) == []


def test_empty_list_fact_comes_from_the_bytes():
    """site_facts no longer turns an empty declared PDF list into an empty fact: the fact is the PDF's own list."""
    for data, want in ((cc.pdf(1, "wp1-empty-fact"), 0), (OCC["drawn twice"], 1)):
        ident = _empty_claim(data)
        facts = c16.site_facts(ident, original=data, derivative=None, derivatives={}, register=cc.REGISTER,
                               exclusion_register=None, ledger=0, anchors=[], relationships=[], admissions=[],
                               exchange_issue_count=0)
        assert len(facts[(cc.h(data), "IMAGE_ACCOUNTING")]["occurrences"]) == want
    ident = _empty_claim(OCC["inline gray"])
    facts = c16.site_facts(ident, original=OCC["inline gray"], derivative=None, derivatives={}, register=cc.REGISTER,
                           exclusion_register=None, ledger=0, anchors=[], relationships=[], admissions=[], exchange_issue_count=0,
                           image_runtime="UNVERIFIED")
    assert (cc.h(OCC["inline gray"]), "IMAGE_ACCOUNTING") not in facts


def test_declared_list_matching_membership_but_with_an_inline_image_is_unverifiable():
    """The producer's list is right by its own semantics, but the page also paints an inline image it never
    accounted for: no fact, fail closed (C16_RECEIPT_UNVERIFIABLE)."""
    ident, text = _claim(MIXED_INLINE, oracle(ORDER_MIXED))
    g07, state, facts = _resolve(ident, MIXED_INLINE, text)
    assert (cc.h(MIXED_INLINE), "IMAGE_ACCOUNTING") not in facts
    assert g07 == ["C16_RECEIPT_UNVERIFIABLE"] and state is None
