"""Put a blank page after every PDF page, on A4, without external packages.

Each source page becomes a Form XObject drawn on a fresh A4 page. That keeps
vectors and fonts as they are, scales patterns together with the content, and
clips to the visible (crop) box. The result is parsed again and compared with
the source before anything is written. A PDF that cannot be converted
faithfully raises ``PdfError`` and produces no file.
"""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import tempfile
from typing import Any, Dict, List, Optional, Tuple
import zlib

from ._pdf_reader import Document, Name, Number, PdfError, Ref, Stream, String

__all__ = ["PdfError", "PdfInfo", "PdfPlan", "build_plan", "default_target", "inspect_pdf", "interleave_blank_pages", "page_count"]

A4_WIDTH, A4_HEIGHT = 595.28, 841.89
_A4_BOX = b"[0 0 595.28 841.89]"

Matrix = Tuple[float, float, float, float, float, float]
Box = Tuple[float, float, float, float]


@dataclass(frozen=True)
class PdfPlan:
    input_path: Path
    output_path: Path
    pages: int
    output_pages: int
    backend: str
    reason: str
    notes: Tuple[str, ...] = ()


@dataclass(frozen=True)
class PdfInfo:
    """Basic facts extracted without rendering a PDF."""

    pages: int
    media_boxes: Tuple[Box, ...]
    blank_pages: Tuple[bool, ...]


# Reading


def _open(data: bytes) -> Tuple[Document, List[Dict[bytes, Any]]]:
    document = Document(data)
    return document, list(document.pages())


def _box(document: Document, value: Any, label: str) -> Box:
    items = document.resolve(value)
    numbers = [document.resolve(item) for item in items] if isinstance(items, list) else []
    if len(numbers) != 4 or not all(isinstance(n, Number) for n in numbers):
        raise PdfError(f"page has no usable {label}")
    a, b, c, d = (float(n) for n in numbers)
    return min(a, c), min(b, d), max(a, c), max(b, d)


def _content_streams(document: Document, page: Dict[bytes, Any]) -> List[Stream]:
    contents = document.resolve(page.get(b"Contents"))
    if contents is None:
        return []
    parts = contents if isinstance(contents, list) else [contents]
    streams = [document.resolve(part) for part in parts]
    if not all(isinstance(stream, Stream) for stream in streams):
        raise PdfError("page content is missing or damaged")
    return streams


def _guarded(function: Any, *args: Any) -> Any:
    """Turn the errors a hostile or damaged file can provoke into PdfError."""

    try:
        return function(*args)
    except PdfError:
        raise
    except RecursionError as exc:
        raise PdfError("PDF objects are nested too deeply") from exc
    except (ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError) as exc:
        raise PdfError(f"PDF structure is damaged ({type(exc).__name__})") from exc


def page_count(path: Path) -> int:
    """Return the number of pages in the PDF's page tree."""

    return len(_guarded(_open, Path(path).read_bytes())[1])


def _inspect(data: bytes) -> PdfInfo:
    document, pages = _open(data)
    blanks = []
    for page in pages:
        try:
            ink = b"".join(document.decode(stream) for stream in _content_streams(document, page)).strip(b"\0\t\n\f\r ")
            blanks.append(not ink and not document.resolve(page.get(b"Annots")))
        except PdfError:
            blanks.append(False)
    boxes = tuple(_box(document, page.get(b"MediaBox"), "MediaBox") for page in pages)
    return PdfInfo(len(pages), boxes, tuple(blanks))


def inspect_pdf(path: Path) -> PdfInfo:
    """Return media boxes in page order and whether each page has no content at all."""

    return _guarded(_inspect, Path(path).read_bytes())


# Geometry


def _multiply(first: Matrix, second: Matrix) -> Matrix:
    """Apply ``first``, then ``second``."""

    a, b, c, d, e, f = first
    p, q, r, s, t, u = second
    return a * p + b * r, a * q + b * s, c * p + d * r, c * q + d * s, e * p + f * r + t, e * q + f * s + u


def _page_geometry(document: Document, page: Dict[bytes, Any]) -> Tuple[Box, int]:
    media = _box(document, page.get(b"MediaBox"), "MediaBox")
    visible = media
    if document.resolve(page.get(b"CropBox")) is not None:
        crop = _box(document, page[b"CropBox"], "CropBox")
        visible = max(media[0], crop[0]), max(media[1], crop[1]), min(media[2], crop[2]), min(media[3], crop[3])
    if visible[2] - visible[0] < 1 or visible[3] - visible[1] < 1:
        raise PdfError("page has an empty visible area")
    rotate = document.resolve(page.get(b"Rotate"))
    if rotate is None:
        return visible, 0
    if not isinstance(rotate, Number) or rotate % 90:
        raise PdfError("page rotation is not a multiple of 90 degrees")
    return visible, int(rotate) % 360


def _placement(box: Box, rotate: int, unit: float) -> Tuple[Matrix, bool]:
    """Map a page onto A4. The flag says the sheet is to be viewed as landscape."""

    width, height = box[2] - box[0], box[3] - box[1]
    upright: Dict[int, Matrix] = {
        0: (1, 0, 0, 1, 0, 0),
        90: (0, -1, 1, 0, 0, width),
        180: (-1, 0, 0, -1, width, height),
        270: (0, 1, -1, 0, height, 0),
    }
    matrix = _multiply((1, 0, 0, 1, -box[0], -box[1]), upright[rotate])
    if rotate in (90, 270):
        width, height = height, width
    landscape = width > height
    sheet_width, sheet_height = (A4_HEIGHT, A4_WIDTH) if landscape else (A4_WIDTH, A4_HEIGHT)
    scale = min(unit, sheet_width / width, sheet_height / height)
    matrix = _multiply(matrix, (scale, 0, 0, scale, (sheet_width - scale * width) / 2, (sheet_height - scale * height) / 2))
    if landscape:
        # The sheet itself stays portrait and carries /Rotate 90.
        matrix = _multiply(matrix, (0, 1, -1, 0, A4_WIDTH, 0))
    return matrix, landscape


def _numbers(*values: float) -> bytes:
    # Adding 0.0 turns a rounded negative zero into plain zero.
    return b" ".join(b"%d" % v if v == int(v) else (b"%.8f" % v).rstrip(b"0") for v in (round(x, 8) + 0.0 for x in values))


# Annotations


def _field_value(document: Document, annotation: Dict[bytes, Any], key: bytes) -> Any:
    node: Any = annotation
    for _ in range(64):
        if not isinstance(node, dict):
            return None
        value = document.resolve(node.get(key))
        if value is not None:
            return value
        node = document.resolve(node.get(b"Parent"))
    raise PdfError("form field hierarchy is too deep")


def _printed_annotations(document: Document, page: Dict[bytes, Any], rotate: int) -> Tuple[List[Tuple[Any, Matrix, Any]], int]:
    """Return (appearance, matrix, optional-content) triples and the count left out as screen-only."""

    annotations = document.resolve(page.get(b"Annots"))
    if annotations is None:
        return [], 0
    if not isinstance(annotations, list):
        raise PdfError("page annotations are damaged")
    form = document.resolve(document.catalog.get(b"AcroForm"))
    regenerate = isinstance(form, dict) and document.resolve(form.get(b"NeedAppearances")) is True
    printed: List[Tuple[Any, Matrix, Any]] = []
    screen_only = 0
    for item in annotations:
        annotation = document.resolve(item)
        if annotation is None:
            continue
        if not isinstance(annotation, dict):
            raise PdfError("page annotations are damaged")
        kind = document.resolve(annotation.get(b"Subtype"))
        flags = int(document.resolve(annotation.get(b"F")) or 0)
        if kind == b"Popup" or flags & 2:
            continue
        looks = document.resolve(annotation.get(b"AP"))
        normal = looks.get(b"N") if isinstance(looks, dict) else None
        appearance = document.resolve(normal)
        if not flags & 4:
            if kind != b"Link":
                screen_only += 1
            continue
        if kind == b"Widget" and regenerate:
            raise PdfError("form asks the viewer to redraw its fields; print it to PDF from a viewer first")
        if isinstance(appearance, dict):
            state = document.resolve(annotation.get(b"AS"))
            if state is None and appearance:
                raise PdfError("a printable annotation does not say which appearance to use; flatten it in a viewer first")
            normal = appearance.get(state) if state is not None else None
            appearance = document.resolve(normal)
            if appearance is None:
                continue  # the selected state (usually Off) draws nothing
        rect = _box(document, annotation.get(b"Rect"), "annotation rectangle")
        if rect[0] == rect[2] or rect[1] == rect[3]:
            continue
        if appearance is None:
            if kind == b"Link":
                continue
            if kind == b"Widget":
                value = _field_value(document, annotation, b"V")
                style = document.resolve(annotation.get(b"MK"))
                if value in (None, b"()", b"<>", b"Off") and not style:
                    continue
            raise PdfError("a printable annotation has no stored appearance; flatten it in a viewer first")
        if not isinstance(appearance, Stream):
            raise PdfError("an annotation appearance is damaged")
        if document.resolve(annotation.get(b"FixedPrint")) is not None:
            raise PdfError("fixed-print watermark annotations are not supported")
        if flags & 16 and rotate:
            raise PdfError("a no-rotate annotation on a rotated page is not supported")
        bounds = _box(document, appearance.info.get(b"BBox"), "annotation BBox")
        listed = document.resolve(appearance.info.get(b"Matrix"))
        inner = tuple(float(document.resolve(n)) for n in listed) if listed is not None else (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
        if len(inner) != 6:
            raise PdfError("an annotation appearance is damaged")
        corners = [_multiply((1, 0, 0, 1, x, y), inner)[4:] for x in bounds[::2] for y in bounds[1::2]]
        left, right = min(c[0] for c in corners), max(c[0] for c in corners)
        low, high = min(c[1] for c in corners), max(c[1] for c in corners)
        if left == right or low == high:
            continue
        sx, sy = (rect[2] - rect[0]) / (right - left), (rect[3] - rect[1]) / (high - low)
        matrix = (sx, 0.0, 0.0, sy, rect[0] - left * sx, rect[1] - low * sy)
        printed.append((normal, matrix, annotation.get(b"OC")))
    return printed, screen_only


# Writing


class _New(int):
    """The number of an object that already belongs to the output file."""


def _is_page_node(value: Any) -> bool:
    return isinstance(value, dict) and value.get(b"Type") in (b"Page", b"Pages", b"Catalog")


class _Writer:
    """Collect output objects, copying whatever they reference from the source."""

    def __init__(self, document: Document) -> None:
        self.document = document
        self.bodies: List[bytes] = []
        self.copied: Dict[int, int] = {}
        self.pending: List[Tuple[int, int]] = []

    def reserve(self) -> _New:
        self.bodies.append(b"null")
        return _New(len(self.bodies))

    def add(self, value: Any) -> _New:
        number = self.reserve()
        self.put(number, value)
        return number

    def put(self, number: int, value: Any) -> None:
        self.bodies[number - 1] = self.serialize(value)

    def serialize(self, value: Any) -> bytes:
        if isinstance(value, _New):
            return b"%d 0 R" % value
        if isinstance(value, Ref):
            return b"%d 0 R" % self._copy(value)
        if value is None:
            return b"null"
        if isinstance(value, bool):
            return b"true" if value else b"false"
        if isinstance(value, Name):
            return b"/" + b"".join(bytes([c]) if 33 <= c <= 126 and c not in b"()<>[]{}/%#" else b"#%02X" % c for c in value)
        if isinstance(value, String):
            return bytes(value)
        if isinstance(value, Number):
            return value.raw
        if isinstance(value, int):
            return b"%d" % value
        if isinstance(value, bytes):  # already in PDF syntax
            return value
        if isinstance(value, list):
            return b"[" + b" ".join(self.serialize(item) for item in value) + b"]"
        if isinstance(value, Stream):
            info = dict(value.info)
            info[Name(b"Length")] = len(value.raw)
            return self.serialize(info) + b"\nstream\n" + value.raw + b"\nendstream"
        if isinstance(value, dict):
            return b"<<" + b" ".join(self.serialize(Name(k)) + b" " + self.serialize(v) for k, v in value.items()) + b">>"
        raise PdfError("unexpected value while writing")

    def _copy(self, ref: Ref) -> int:
        if ref.number not in self.copied:
            self.copied[ref.number] = self.reserve()
            self.pending.append((ref.number, ref.generation))
        return self.copied[ref.number]

    def finish(self, catalog: int, version: bytes) -> bytes:
        while self.pending:
            source = self.pending.pop()
            value = self.document.resolve(Ref(*source))
            self.put(self.copied[source[0]], None if _is_page_node(value) else value)
        out = bytearray(b"%PDF-" + version + b"\n%\xe2\xe3\xcf\xd3\n")
        offsets = []
        for number, body in enumerate(self.bodies, 1):
            offsets.append(len(out))
            out += b"%d 0 obj\n" % number + body + b"\nendobj\n"
        start = len(out)
        out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(offsets) + 1)
        out += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
        out += b"trailer\n<< /Size %d /Root %d 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(offsets) + 1, catalog, start)
        return bytes(out)


def _free_name(taken: Dict[bytes, Any], stem: bytes) -> Name:
    name, counter = stem, 0
    while name in taken:
        counter += 1
        name = stem + b"%d" % counter
    return Name(name)


def _resource_group(document: Document, resources: Dict[bytes, Any], key: bytes) -> Dict[bytes, Any]:
    group = document.resolve(resources.get(key))
    if group is not None and not isinstance(group, dict):
        raise PdfError("page resources are damaged")
    return dict(group or {})


def _page_form(document: Document, page: Dict[bytes, Any], box: Box, resources: Dict[bytes, Any]) -> Stream:
    streams = _content_streams(document, page)
    info: Dict[bytes, Any] = {
        Name(b"Type"): Name(b"XObject"),
        Name(b"Subtype"): Name(b"Form"),
        Name(b"BBox"): b"[" + _numbers(*box) + b"]",
        Name(b"Resources"): resources,
    }
    if len(streams) == 1:
        document.filters(streams[0])  # rejects data kept in an external file
        for key in (b"Filter", b"DecodeParms"):
            if streams[0].info.get(key) is not None:
                info[Name(key)] = streams[0].info[key]
        return Stream(info, streams[0].raw)
    # The standard splits content only between tokens, so a newline joins the parts.
    joined = b"\n".join(document.decode(stream) for stream in streams)
    info[Name(b"Filter")] = Name(b"FlateDecode")
    return Stream(info, zlib.compress(joined))


def _convert(data: bytes) -> Tuple[bytes, int, Tuple[str, ...]]:
    document, pages = _open(data)
    form = document.resolve(document.catalog.get(b"AcroForm"))
    if document.resolve(document.catalog.get(b"NeedsRendering")) is True and isinstance(form, dict) and b"XFA" in form:
        raise PdfError("dynamic XFA forms are not supported; print the form to PDF from a viewer first")
    writer = _Writer(document)
    catalog, tree = writer.reserve(), writer.reserve()
    kids: List[Any] = []
    expected: List[Tuple[Dict[bytes, Any], Stream, bytes, bool]] = []
    screen_only = 0
    empty = writer.add(Stream({}, b""))
    for page in pages:
        box, rotate = _page_geometry(document, page)
        unit = document.resolve(page.get(b"UserUnit"))
        if unit is not None and (not isinstance(unit, Number) or unit <= 0):
            raise PdfError("page has an invalid UserUnit")
        matrix, landscape = _placement(box, rotate, float(unit) if unit is not None else 1.0)
        annotations, skipped = _printed_annotations(document, page, rotate)
        screen_only += skipped
        source_resources = document.resolve(page.get(b"Resources"))
        if source_resources is None:
            source_resources = {}
        if not isinstance(source_resources, dict):
            raise PdfError("page resources are damaged")
        page_form = _page_form(document, page, box, source_resources)
        # Fonts and forms without resources of their own look names up on the page,
        # so the new page keeps the source resources and gains only the new entries.
        resources = dict(source_resources)
        drawn = _resource_group(document, resources, b"XObject")
        properties = _resource_group(document, resources, b"Properties")
        name = _free_name(drawn, b"SourcePage")
        drawn[name] = writer.add(page_form)
        clip = _numbers(box[0], box[1], box[2] - box[0], box[3] - box[1])
        paint = [b"q", _numbers(*matrix) + b" cm", b"/" + name + b" Do"]
        if annotations:
            paint.append(clip + b" re W n")
        for look, place, layer in annotations:
            stream = document.resolve(look)
            label = _free_name(drawn, b"Annotation")
            if stream.info.get(b"Subtype") == b"Form" and isinstance(look, Ref):
                drawn[label] = look
            else:
                info = dict(stream.info)
                info[Name(b"Subtype")] = Name(b"Form")
                drawn[label] = writer.add(Stream(info, stream.raw))
            draw = b"q " + _numbers(*place) + b" cm /" + label + b" Do Q"
            if layer is not None:
                tag = _free_name(properties, b"AnnotationLayer")
                properties[tag] = layer
                draw = b"/OC /" + tag + b" BDC " + draw + b" EMC"
            paint.append(draw)
        paint.append(b"Q")
        resources[Name(b"XObject")] = drawn
        if properties:
            resources[Name(b"Properties")] = properties
        painted = b"\n".join(paint)
        front: Dict[bytes, Any] = {
            Name(b"Type"): Name(b"Page"),
            Name(b"Parent"): tree,
            Name(b"MediaBox"): _A4_BOX,
            Name(b"Resources"): resources,
            Name(b"Contents"): writer.add(Stream({}, painted)),
        }
        back: Dict[bytes, Any] = {
            Name(b"Type"): Name(b"Page"),
            Name(b"Parent"): tree,
            Name(b"MediaBox"): _A4_BOX,
            Name(b"Resources"): {},
            Name(b"Contents"): empty,
        }
        if document.resolve(page.get(b"Group")) is not None:
            front[Name(b"Group")] = page[b"Group"]
        if landscape:
            front[Name(b"Rotate")] = back[Name(b"Rotate")] = 90
        kids += [writer.add(front), writer.add(back)]
        expected.append((source_resources, page_form, painted, landscape))
    writer.put(tree, {Name(b"Type"): Name(b"Pages"), Name(b"Kids"): kids, Name(b"Count"): len(kids)})
    root: Dict[bytes, Any] = {Name(b"Type"): Name(b"Catalog"), Name(b"Pages"): tree}
    for key in (b"OCProperties", b"OutputIntents"):  # layer visibility and colour intent
        if document.resolve(document.catalog.get(key)) is not None:
            root[Name(key)] = document.catalog[key]
    writer.put(catalog, root)
    version = b"2.0" if data[data.find(b"%PDF-"):][5:8] == b"2.0" or document.catalog.get(b"Version") == b"2.0" else b"1.7"
    result = writer.finish(catalog, version)
    _verify(document, expected, result)
    notes = (f"{screen_only} screen-only annotation(s) are not marked for printing and were left out",) if screen_only else ()
    return result, len(pages), notes


# Checking the result


def _same(source: Document, first: Any, output: Document, second: Any, seen: set) -> bool:
    """Compare two object graphs by value, following references on both sides."""

    stack = [(first, second)]
    while stack:
        a, b = stack.pop()
        if isinstance(a, Ref) and isinstance(b, Ref):
            if (a, b) in seen:
                continue
            seen.add((a, b))
        a, b = source.resolve(a), output.resolve(b)
        if _is_page_node(a) and b is None:
            continue
        if isinstance(a, Stream):
            if not isinstance(b, Stream) or a.raw != b.raw:
                return False
            a, b = ({k: v for k, v in s.info.items() if k != b"Length"} for s in (a, b))
        if type(a) is not type(b):
            return False
        if isinstance(a, dict):
            if a.keys() != b.keys():
                return False
            stack.extend((a[key], b[key]) for key in a)
        elif isinstance(a, list):
            if len(a) != len(b):
                return False
            stack.extend(zip(a, b))
        elif a != b:
            return False
    return True


def _verify(source: Document, expected: List[Tuple[Dict[bytes, Any], Stream, bytes, bool]], result: bytes) -> None:
    """Re-read the finished bytes: order, sheet size, blank backs, and unchanged content."""

    output, pages = _open(result)
    if len(pages) != 2 * len(expected):
        raise PdfError("internal check failed: page count did not double")
    seen: set = set()
    for index, page in enumerate(pages):
        resources, form, painted, landscape = expected[index // 2]
        if _box(output, page.get(b"MediaBox"), "MediaBox") != (0.0, 0.0, A4_WIDTH, A4_HEIGHT) or b"CropBox" in page:
            raise PdfError("internal check failed: a page is not A4")
        if int(page.get(b"Rotate", 0)) != (90 if landscape else 0):
            raise PdfError("internal check failed: a page has the wrong orientation")
        contents = _content_streams(output, page)
        if index % 2:
            if page.get(b"Resources") != {} or b"Annots" in page or any(stream.raw for stream in contents):
                raise PdfError("internal check failed: a reverse page is not blank")
            continue
        if [stream.raw for stream in contents] != [painted]:
            raise PdfError("internal check failed: page order changed")
        name = painted.split(b"/", 1)[1].split(b" ", 1)[0]
        copy = output.resolve(output.resolve(page[b"Resources"][b"XObject"])[name])
        if not isinstance(copy, Stream) or copy.raw != form.raw:
            raise PdfError("internal check failed: page content changed")
        if not _same(source, resources, output, copy.info[b"Resources"], seen):
            raise PdfError("internal check failed: page resources changed")


def default_target(source: Path) -> Path:
    """Return the output path used when the caller gives none."""

    return source.with_name(source.stem + "_A4_blank_back_duplex_safe.pdf")


def build_plan(input_path: Path, output_path: Optional[Path] = None) -> PdfPlan:
    """Run the whole conversion in memory and report the outcome without writing."""

    source = Path(input_path)
    target = Path(output_path) if output_path else default_target(source)
    try:
        _, pages, notes = _guarded(_convert, source.read_bytes())
    except PdfError as exc:
        return PdfPlan(source, target, 0, 0, "unsupported", str(exc))
    return PdfPlan(source, target, pages, pages * 2, "stdlib", "converted and checked in memory", notes)


def interleave_blank_pages(input_path: Path, output_path: Path) -> PdfPlan:
    """Write an A4 PDF with one blank page after each source page."""

    source, target = Path(input_path), Path(output_path)
    if target.exists() and os.path.samefile(source, target):
        raise PdfError("output would overwrite the input")
    result, pages, notes = _guarded(_convert, source.read_bytes())
    handle, temporary = tempfile.mkstemp(prefix=".duplex-", suffix=".tmp", dir=str(target.parent))
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(result)
        umask = os.umask(0)
        os.umask(umask)
        os.chmod(temporary, 0o666 & ~umask)
        os.replace(temporary, target)
    except BaseException:
        os.unlink(temporary)
        raise
    return PdfPlan(source, target, pages, pages * 2, "stdlib", "interleaved blank pages", notes)
