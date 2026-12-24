"""Synthetic PDFs for the tests, written byte by byte so the layout is under control."""

import zlib

FONT = "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"


def stream(data, extra=""):
    data = data if isinstance(data, bytes) else data.encode("latin-1")
    return f"<< /Length {len(data)} {extra}>>\nstream\n".encode() + data + b"\nendstream"


def text(label, x=72, y=700):
    """A line of text, plus a filled square that makes the upright direction visible."""

    return f"BT /F1 24 Tf {x} {y} Td ({label}) Tj ET {x} {y + 40} 30 30 re f"


def _bytes(body):
    return body if isinstance(body, bytes) else body.encode("latin-1")


def write_objects(objects, root=1, extra_trailer="", header=b"%PDF-1.5\n"):
    """Classic file: ``objects`` maps numbers to bodies and is written in the given order."""

    out, offsets = bytearray(header), {}
    for number, body in objects.items():
        offsets[number] = len(out)
        out += b"%d 0 obj\n" % number + _bytes(body) + b"\nendobj\n"
    start, size = len(out), max(objects) + 1
    out += b"xref\n0 %d\n0000000000 65535 f \n" % size
    for number in range(1, size):
        out += b"%010d 00000 n \n" % offsets[number] if number in offsets else b"0000000000 00000 f \n"
    out += f"trailer\n<< /Size {size} /Root {root} 0 R {extra_trailer}>>\nstartxref\n{start}\n%%EOF\n".encode()
    return bytes(out)


def write_compressed(objects, root=1, predictor=True):
    """PDF 1.5 file: plain objects in an object stream, offsets in a cross-reference stream."""

    out, places = bytearray(b"%PDF-1.5\n"), {}
    packed = [n for n, body in objects.items() if b"stream\n" not in _bytes(body)]
    container, xref = max(objects) + 1, max(objects) + 2
    head, body = [], bytearray()
    for index, number in enumerate(packed):
        head.append(f"{number} {len(body)}")
        body += _bytes(objects[number]) + b"\n"
        places[number] = (2, container, index)
    lead = (" ".join(head) + "\n").encode()
    loose = {n: b for n, b in objects.items() if n not in places}
    loose[container] = stream(zlib.compress(lead + bytes(body)), f"/Type /ObjStm /N {len(packed)} /First {len(lead)} /Filter /FlateDecode ")
    for number, value in loose.items():
        places[number] = (1, len(out), 0)
        out += b"%d 0 obj\n" % number + _bytes(value) + b"\nendobj\n"
    places[0], places[xref] = (0, 0, 255), (1, len(out), 0)
    rows = [bytes([k]) + a.to_bytes(4, "big") + b.to_bytes(2, "big") for k, a, b in (places.get(n, (0, 0, 0)) for n in range(xref + 1))]
    parms = ""
    if predictor:
        above, coded = bytes(7), []
        for row in rows:
            coded.append(b"\x02" + bytes((x - y) & 255 for x, y in zip(row, above)))
            above = row
        rows, parms = coded, "/DecodeParms << /Predictor 12 /Columns 7 >> "
    start = len(out)
    extra = f"/Type /XRef /Size {xref + 1} /W [1 4 2] /Root {root} 0 R /Filter /FlateDecode {parms}"
    out += b"%d 0 obj\n" % xref + stream(zlib.compress(b"".join(rows)), extra) + b"\nendobj\nstartxref\n%d\n%%%%EOF\n" % start
    return bytes(out)


def append_update(data, changes, root=1):
    """Append an incremental update that replaces or adds the given objects."""

    previous = int(data[data.rfind(b"startxref"):].split()[1])
    out, rows = bytearray(data), []
    for number, body in sorted(changes.items()):
        rows.append((number, len(out)))
        out += b"%d 0 obj\n" % number + _bytes(body) + b"\nendobj\n"
    start = len(out)
    out += b"xref\n" + b"".join(b"%d 1\n%010d 00000 n \n" % row for row in rows)
    out += f"trailer\n<< /Size 1000 /Root {root} 0 R /Prev {previous} >>\nstartxref\n{start}\n%%EOF\n".encode()
    return bytes(out)


def simple_objects(count, box="0 0 595.28 841.89", page_extra="", labels=None):
    """Catalog 1, tree 2, font 3, then page/content pairs."""

    labels = labels or [f"Page {i + 1}" for i in range(count)]
    objects = {1: "<< /Type /Catalog /Pages 2 0 R >>", 3: FONT}
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(count))
    objects[2] = f"<< /Type /Pages /Kids [{kids}] /Count {count} >>"
    for i, label in enumerate(labels):
        objects[4 + 2 * i] = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [{box}] {page_extra} "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {5 + 2 * i} 0 R >>"
        )
        objects[5 + 2 * i] = stream(text(label))
    return objects


def shuffled():
    """Reading order is page objects 9, 5, 7 through a nested tree."""

    objects = {
        1: "<< /Type /Catalog /Pages 2 0 R >>",
        2: "<< /Type /Pages /Kids [9 0 R 4 0 R] /Count 3 >>",
        3: FONT,
        4: "<< /Type /Pages /Parent 2 0 R /Kids [5 0 R 7 0 R] /Count 2 >>",
    }
    for number, parent, label in ((5, 4, "Second"), (7, 4, "Third"), (9, 2, "First")):
        objects[number] = (
            f"<< /Type /Page /Parent {parent} 0 R /MediaBox [0 0 595.28 841.89] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {number + 1} 0 R >>"
        )
        objects[number + 1] = stream(text(label))
    return write_objects(objects)


def inherited():
    """Resources, MediaBox, CropBox and Rotate live only on the tree nodes."""

    return write_objects({
        1: "<< /Type /Catalog /Pages 2 0 R >>",
        2: "<< /Type /Pages /Kids [4 0 R] /Count 2 /MediaBox [0 0 700 900] /Resources << /Font << /F1 3 0 R >> >> >>",
        3: FONT,
        4: "<< /Type /Pages /Parent 2 0 R /Kids [5 0 R 7 0 R] /Count 2 /Rotate 90 /CropBox [50 50 650 850] >>",
        5: "<< /Type /Page /Parent 4 0 R /Contents 6 0 R >>",
        6: stream(text("Inherited one")),
        7: "<< /Type /Page /Parent 4 0 R /Contents 8 0 R /Rotate 0 >>",
        8: stream(text("Inherited two")),
    })


def rotated():
    objects = simple_objects(4, labels=["Turn 0", "Turn 90", "Turn 180", "Turn 270"])
    for i in range(4):
        objects[4 + 2 * i] = objects[4 + 2 * i].replace("/Type /Page ", f"/Type /Page /Rotate {90 * i} ")
    return write_objects(objects)


def offset_crop():
    """Boxes that do not start at the origin; the text outside the crop box must stay hidden."""

    objects = simple_objects(1, box="-100 -50 600 900", page_extra="/CropBox [20 600 420 800]", labels=["Inside"])
    objects[5] = stream(text("Inside") + " " + "0 0 600 500 re f")
    return write_objects(objects)


def split_content():
    """Content in three parts with different filters and a graphics state left open."""

    objects = simple_objects(1)
    objects[4] = objects[4].replace("/Contents 5 0 R", "/Contents [5 0 R 6 0 R 7 0 R]")
    objects[7] = stream("Q Q 0.2 g 72 200 100 50 re f q")
    objects[5] = stream(zlib.compress(b"q 0.5 0 0 0.5 100 100 cm BT /F1 24 Tf 72 700 Td"), "/Filter /FlateDecode ")
    objects[6] = stream(b"(Split words) Tj ET Q".hex() + ">", "/Filter /ASCIIHexDecode ")
    return write_objects(objects)


def annotated(flags=4, appearance=True, form_extra="", kind="Stamp", extra=""):
    """A stamp whose appearance needs scaling, turning and moving into its rectangle."""

    objects = simple_objects(1, box="0 0 612 792", page_extra="/Annots [6 0 R]")
    look = "/AP << /N 7 0 R >>" if appearance else ""
    objects[1] = f"<< /Type /Catalog /Pages 2 0 R /AcroForm << /Fields [] {form_extra} >> >>"
    objects[6] = f"<< /Type /Annot /Subtype /{kind} /Rect [300 300 500 400] /F {flags} {look} {extra} >>"
    objects[7] = stream("BT /F1 10 Tf 5 5 Td (Stamped) Tj ET 0 40 20 10 re f",
                        "/Type /XObject /Subtype /Form /BBox [0 0 50 50] /Matrix [0 1 -1 0 0 0] /Resources << /Font << /F1 3 0 R >> >> ")
    return write_objects(objects)


def gapped(gap=b" \n", tail=b"\r\n", counted=0):
    """Compressed content with ``gap`` after the stream keyword and white space at its end.

    ``counted`` is how many bytes too many /Length declares.
    """

    objects = simple_objects(1)
    body = zlib.compress(text("Gap").encode()) + tail
    content = stream(body, "/Filter /FlateDecode ").replace(b"stream\n", b"stream" + gap, 1)
    objects[5] = content.replace(b"/Length %d " % len(body), b"/Length %d " % (len(body) + counted))
    return write_objects(objects)


def layered():
    """A layer that is off by default; it must stay invisible in the output."""

    objects = simple_objects(1, labels=["Visible"])
    objects[1] = "<< /Type /Catalog /Pages 2 0 R /OCProperties << /OCGs [6 0 R] /D << /OFF [6 0 R] >> >> >>"
    objects[4] = objects[4].replace("/Resources <<", "/Resources << /Properties << /L 6 0 R >>")
    objects[5] = stream(text("Visible") + " /OC /L BDC 0 0 500 500 re f EMC")
    objects[6] = "<< /Type /OCG /Name (Hidden) >>"
    return write_objects(objects)


def patterned():
    """A tiling pattern, whose cell is anchored to the page rather than to the text."""

    objects = simple_objects(1, box="0 0 1190.56 1683.78")
    objects[4] = objects[4].replace("/Resources <<", "/Resources << /Pattern << /P 6 0 R >>")
    objects[5] = stream("/Pattern cs /P scn 200 200 800 1200 re f")
    objects[6] = stream("0 0 100 100 re f", "/Type /Pattern /PatternType 1 /PaintType 1 /TilingType 1 /BBox [0 0 200 200] /XStep 200 /YStep 200 /Resources << >> ")
    return write_objects(objects)


def updated():
    """The update swaps page order and replaces the text of one page; old copies remain in the file."""

    data = write_objects(simple_objects(3))
    return append_update(data, {2: "<< /Type /Pages /Kids [8 0 R 4 0 R 6 0 R] /Count 3 >>", 5: stream(text("Revised 1"))})


def hybrid():
    """A classic table that marks an object free while XRefStm supplies the real one."""

    data = write_objects({**simple_objects(1), 9: "null"})
    body = data[:data.rfind(b"xref\n0 ")]
    out = bytearray(body)
    page = len(out)
    out += b"4 0 obj\n" + _bytes(simple_objects(1)[4]).replace(b"5 0 R", b"10 0 R") + b"\nendobj\n"
    content = len(out)
    out += b"10 0 obj\n" + stream(text("Hybrid")) + b"\nendobj\n"
    side = len(out)
    rows = b"\x01" + page.to_bytes(4, "big") + b"\0" + b"\x01" + content.to_bytes(4, "big") + b"\0"
    out += b"11 0 obj\n" + stream(rows, "/Type /XRef /Size 12 /Root 1 0 R /W [1 4 1] /Index [4 1 10 1] ") + b"\nendobj\n"
    table = data[data.rfind(b"xref\n0 "):data.rfind(b"trailer")].splitlines(True)
    table[2 + 4] = b"0000000000 65535 f \n"
    start = len(out)
    out += b"".join(table) + f"trailer\n<< /Size 12 /Root 1 0 R /XRefStm {side} >>\nstartxref\n{start}\n%%EOF\n".encode()
    return bytes(out)


CONVERTIBLE = {
    "single page": lambda: write_objects(simple_objects(1)),
    "100 pages": lambda: write_objects(simple_objects(100)),
    "shuffled objects": shuffled,
    "inherited attributes": inherited,
    "rotated pages": rotated,
    "US Letter": lambda: write_objects(simple_objects(2, box="0 0 612 792")),
    "A3 landscape": lambda: write_objects(simple_objects(2, box="0 0 1190.55 841.89")),
    "A5": lambda: write_objects(simple_objects(2, box="0 0 419.53 595.28")),
    "offset crop box": offset_crop,
    "user unit": lambda: write_objects(simple_objects(1, box="0 0 297.64 420.94", page_extra="/UserUnit 2", labels=["Doubled"])),
    "object streams": lambda: write_compressed(simple_objects(5)),
    "object streams, no predictor": lambda: write_compressed(simple_objects(2), predictor=False),
    "incremental update": updated,
    "update over object streams": lambda: append_update(write_compressed(simple_objects(2)), {5: stream(text("Revised 1"))}),
    "hybrid cross-reference": hybrid,
    "split content": split_content,
    "printable stamp": annotated,
    "hidden layer": layered,
    "tiling pattern": patterned,
    "space after stream keyword": lambda: _changed(5, b"\nstream\n", b"\nstream \r\n"),
    "space after stream keyword, data ending in white space": gapped,
    "repeated key outside the pages": lambda: write_objects(simple_objects(1), extra_trailer="/Info 3 0 R /Info 4 0 R "),
    "leading junk": lambda: b"junk line\n" + write_objects(simple_objects(1)),
}


def _damaged_offsets():
    return write_objects(simple_objects(2)).replace(b"%PDF-1.5\n", b"%PDF-1.5\n%shifted\n", 1)


def _loop():
    objects = simple_objects(1)
    objects[2] = "<< /Type /Pages /Kids [2 0 R] /Count 1 >>"
    return write_objects(objects)


def _changed(number, old, new, count=1):
    objects = simple_objects(count)
    objects[number] = _bytes(objects[number]).replace(old, new)
    return write_objects(objects)


REFUSED = {
    "encrypted (declared)": lambda: write_objects(simple_objects(1), extra_trailer="/Encrypt << /Filter /Standard /V 1 >> "),
    "not a PDF": lambda: b"plain text",
    "truncated": lambda: write_objects(simple_objects(3))[:-200],
    "shifted offsets": _damaged_offsets,
    "page tree loop": _loop,
    "wrong page count": lambda: _changed(2, b"/Count 2", b"/Count 3", 2),
    "missing page": lambda: _changed(2, b"4 0 R", b"99 0 R"),
    "missing content": lambda: _changed(4, b"5 0 R", b"[99 0 R]"),
    "wrong stream length": lambda: _changed(5, b"/Length ", b"/Length 1"),
    "repeated media box": lambda: _changed(4, b"/MediaBox", b"/MediaBox [0 0 100 100] /MediaBox"),
    "no media box": lambda: _changed(4, b"/MediaBox", b"/OtherBox"),
    "odd rotation": lambda: _changed(4, b"/Type /Page ", b"/Type /Page /Rotate 45 "),
    "external content": lambda: _changed(5, b"/Length", b"/F (other.bin) /Length"),
    "deep nesting": lambda: _changed(3, b"/Type /Font", b"/X " + b"[" * 100000 + b"]" * 100000 + b" /Type /Font"),
    "annotation without appearance": lambda: annotated(appearance=False),
    "annotation without a selected state": lambda: annotated(appearance=False, extra="/AP << /N << /On 7 0 R >> >>"),
    "stream length that counts the gap": lambda: gapped(counted=2),
    "form to be redrawn": lambda: annotated(kind="Widget", form_extra="/NeedAppearances true"),
    "filled field without appearance": lambda: annotated(kind="Widget", appearance=False, extra="/FT /Tx /V (typed)"),
}
