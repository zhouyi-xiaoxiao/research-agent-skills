"""A strict, standard-library reader for the parts of PDF this package needs.

It follows the cross-reference chain (classic tables, cross-reference streams,
hybrid files and incremental updates) and opens object streams. It never scans
a damaged file and guesses: anything it cannot follow raises ``PdfError``.
"""

from __future__ import annotations

import base64
import binascii
import re
from typing import Any, Dict, Iterator, List, NamedTuple, Optional, Tuple
import zlib


class PdfError(ValueError):
    """Raised when a PDF cannot be read or converted faithfully."""


class Name(bytes):
    """A PDF name without its slash, with ``#xx`` escapes decoded."""


class String(bytes):
    """A literal or hexadecimal string, kept exactly as written."""


class Number(float):
    """A number that remembers how it was written."""

    raw: bytes

    def __new__(cls, raw: bytes) -> "Number":
        value = super().__new__(cls, raw)
        value.raw = raw
        return value


class Ref(NamedTuple):
    number: int
    generation: int


class Stream(NamedTuple):
    info: Dict[bytes, Any]
    raw: bytes


class Repeated:
    """Stands for a dictionary key given twice with different values.

    Viewers disagree about which one counts, so using the key is an error, but
    a repeat in a place that does not matter (``/Info``, say) is harmless.
    """


MAX_DECODED = 512 * 1024 * 1024
MAX_TREE_NODES = 500_000

_SPACE = re.compile(rb"(?:[\x00\t\n\f\r ]+|%[^\r\n]*)*")
_REGULAR = re.compile(rb"[^\x00\t\n\f\r ()<>\[\]{}/%]+")
_NAME_BODY = re.compile(rb"[^\x00\t\n\f\r ()<>\[\]{}/%]*")
_NUMBER = re.compile(rb"[+-]?(?:\d+\.?\d*|\.\d+)\Z")
_REF_TAIL = re.compile(rb"[\x00\t\n\f\r ]+(\d+)[\x00\t\n\f\r ]+R(?![^\x00\t\n\f\r ()<>\[\]{}/%])")
_HEX_STRING = re.compile(rb"<[0-9A-Fa-f\x00\t\n\f\r ]*>")
_STRING_STEP = re.compile(rb"[^()\\]*(?:\\.[^()\\]*)*", re.S)
_OBJ_HEADER = re.compile(rb"[\x00\t\n\f\r ]*(\d+)[\x00\t\n\f\r ]+(\d+)[\x00\t\n\f\r ]+obj")
_XREF_ENTRY = re.compile(rb"[\x00\t\n\f\r ]*(\d{10}) (\d{5}) ([nf])")
_XREF_SECTION = re.compile(rb"[\x00\t\n\f\r ]*(\d+)[\x00\t\n\f\r ]+(\d+)(?=[\x00\t\n\f\r ])")
# Some producers put a space before the line break; it is never part of the data.
_STREAM_START = re.compile(rb"stream[ \t]*(?:\r\n|\n|\r)")
_ENDSTREAM = re.compile(rb"[\x00\t\n\f\r ]*endstream")
_ESCAPE = re.compile(rb"#([0-9A-Fa-f]{2})")


class Parser:
    """Parse PDF objects out of one byte string."""

    def __init__(self, data: bytes) -> None:
        self.data = data

    def skip(self, pos: int) -> int:
        match = _SPACE.match(self.data, pos)
        assert match is not None
        return match.end()

    def value(self, pos: int) -> Tuple[Any, int]:
        data = self.data
        pos = self.skip(pos)
        lead = data[pos:pos + 1]
        if lead == b"/":
            match = _NAME_BODY.match(data, pos + 1)
            assert match is not None
            name = _ESCAPE.sub(lambda m: bytes([int(m.group(1), 16)]), match.group())
            return Name(name), match.end()
        if data.startswith(b"<<", pos):
            return self._dictionary(pos + 2)
        if lead == b"<":
            match = _HEX_STRING.match(data, pos)
            if not match:
                raise PdfError(f"malformed hexadecimal string at byte {pos}")
            return String(match.group()), match.end()
        if lead == b"(":
            return self._string(pos)
        if lead == b"[":
            items: List[Any] = []
            pos = self.skip(pos + 1)
            while data[pos:pos + 1] != b"]":
                item, pos = self.value(pos)
                items.append(item)
                pos = self.skip(pos)
            return items, pos + 1
        match = _REGULAR.match(data, pos)
        if not match:
            raise PdfError(f"unexpected end or delimiter at byte {pos}")
        token, end = match.group(), match.end()
        if _NUMBER.match(token):
            if token.isdigit():
                tail = _REF_TAIL.match(data, end)
                if tail:
                    return Ref(int(token), int(tail.group(1))), tail.end()
            return Number(token), end
        if token in (b"true", b"false"):
            return token == b"true", end
        if token == b"null":
            return None, end
        raise PdfError(f"unexpected token at byte {pos}")

    def _dictionary(self, pos: int) -> Tuple[Dict[bytes, Any], int]:
        result: Dict[bytes, Any] = {}
        pos = self.skip(pos)
        while not self.data.startswith(b">>", pos):
            key, pos = self.value(pos)
            if not isinstance(key, Name):
                raise PdfError(f"dictionary key is not a name near byte {pos}")
            item, pos = self.value(pos)
            if key in result and result[key] != item:
                item = Repeated()
            result[key] = item
            pos = self.skip(pos)
        return result, pos + 2

    def _string(self, start: int) -> Tuple[String, int]:
        depth, pos = 0, start
        while True:
            lead = self.data[pos:pos + 1]
            if lead == b"(":
                depth += 1
            elif lead == b")":
                depth -= 1
                if depth == 0:
                    return String(self.data[start:pos + 1]), pos + 1
            else:
                raise PdfError(f"unterminated string at byte {start}")
            match = _STRING_STEP.match(self.data, pos + 1)
            assert match is not None
            pos = match.end()


def _limited_inflate(data: bytes) -> bytes:
    engine = zlib.decompressobj()
    try:
        result = engine.decompress(data, MAX_DECODED)
    except zlib.error as exc:
        raise PdfError(f"damaged Flate stream: {exc}") from exc
    if engine.unconsumed_tail:
        raise PdfError("a compressed stream expands beyond the supported size")
    if not engine.eof:
        raise PdfError("truncated Flate stream")
    return result


def _lzw(data: bytes, early: int) -> bytes:
    out = bytearray()
    table: List[bytes] = []
    width, bits, held, previous = 9, 0, 0, b""
    for byte in data:
        held = (held << 8) | byte
        bits += 8
        if bits < width:
            continue
        bits -= width
        code = held >> bits
        held &= (1 << bits) - 1
        if code == 256:
            table = [bytes([i]) for i in range(256)] + [b"", b""]
            width, previous = 9, b""
            continue
        if code == 257:
            return bytes(out)
        if not table:
            raise PdfError("damaged LZW stream")
        if code < len(table):
            entry = table[code]
        elif code == len(table) and previous:
            entry = previous + previous[:1]
        else:
            raise PdfError("damaged LZW stream")
        out += entry
        if len(out) > MAX_DECODED:
            raise PdfError("a compressed stream expands beyond the supported size")
        if previous and len(table) < 4096:
            table.append(previous + entry[:1])
        previous = entry
        size = len(table) + early
        width = 12 if size >= 2048 else 11 if size >= 1024 else 10 if size >= 512 else 9
    raise PdfError("truncated LZW stream")


def _run_length(data: bytes) -> bytes:
    out, pos = bytearray(), 0
    while pos < len(data):
        length = data[pos]
        if length == 128:
            return bytes(out)
        if length < 128:
            chunk = data[pos + 1:pos + 2 + length]
            if len(chunk) != length + 1:
                break
            out += chunk
            pos += length + 2
        else:
            if pos + 1 >= len(data):
                break
            out += data[pos + 1:pos + 2] * (257 - length)
            pos += 2
    raise PdfError("truncated RunLength stream")


def _ascii_filter(name: bytes, data: bytes) -> bytes:
    data = re.sub(rb"[\x00\t\n\f\r ]+", b"", data)
    end = data.find(b">" if name == b"ASCIIHexDecode" else b"~>")
    if end >= 0:
        data = data[:end]
    try:
        if name == b"ASCIIHexDecode":
            return binascii.unhexlify(data + b"0" * (len(data) % 2))
        return base64.a85decode(data)
    except ValueError as exc:
        raise PdfError(f"damaged {name.decode()} stream") from exc


def _unpredict(data: bytes, params: Dict[bytes, Any]) -> bytes:
    def setting(key: bytes, default: int) -> int:
        value = params.get(key)
        return default if value is None else int(value)

    predictor = setting(b"Predictor", 1)
    if predictor == 1:
        return data
    colors, depth, columns = setting(b"Colors", 1), setting(b"BitsPerComponent", 8), setting(b"Columns", 1)
    if min(colors, depth, columns) < 1:
        raise PdfError("invalid predictor parameters")
    if predictor < 10:
        raise PdfError("TIFF predictor is not supported here")
    size = max(1, colors * depth // 8)
    row_length = (colors * depth * columns + 7) // 8
    if len(data) % (row_length + 1):
        raise PdfError("predictor data has an incomplete row")
    out, above = bytearray(), bytearray(row_length)
    for start in range(0, len(data), row_length + 1):
        kind = data[start]
        row = bytearray(data[start + 1:start + 1 + row_length])
        if kind == 2:
            row = bytearray((a + b) & 255 for a, b in zip(row, above))
        elif kind in (1, 3, 4):
            for i in range(row_length):
                left = row[i - size] if i >= size else 0
                if kind == 1:
                    guess = left
                elif kind == 3:
                    guess = (left + above[i]) // 2
                else:
                    corner = above[i - size] if i >= size else 0
                    p = left + above[i] - corner
                    a, b, c = abs(p - left), abs(p - above[i]), abs(p - corner)
                    guess = left if a <= b and a <= c else above[i] if b <= c else corner
                row[i] = (row[i] + guess) & 255
        elif kind != 0:
            raise PdfError("unknown predictor row type")
        out += row
        above = row
    return bytes(out)


class Document:
    """Random access to the objects a PDF's cross-reference chain declares."""

    def __init__(self, data: bytes) -> None:
        start = data.find(b"%PDF-", 0, 1024)
        if start < 0:
            raise PdfError("file does not start with a PDF header")
        self.data = data[start:]
        self.parser = Parser(self.data)
        # number -> (kind, a, b): kind 0 free, 1 (offset, generation), 2 (container, index)
        self.entries: Dict[int, Tuple[int, int, int]] = {}
        self._cache: Dict[int, Any] = {}
        self._containers: Dict[int, List[Tuple[int, Any]]] = {}
        self._loading: set = set()
        self.trailer: Dict[bytes, Any] = {}
        self._read_xref_chain()
        if self.trailer.get(b"Encrypt") is not None:
            raise PdfError("PDF is encrypted; save an unencrypted copy with its password first")
        catalog = self.resolve(self.trailer.get(b"Root"))
        if not isinstance(catalog, dict) or not isinstance(self.resolve(catalog.get(b"Pages")), dict):
            raise PdfError("PDF catalog has no page tree")
        self.catalog: Dict[bytes, Any] = catalog

    # Cross-reference data

    def _read_xref_chain(self) -> None:
        marker = self.data.rfind(b"startxref")
        match = re.match(rb"startxref[\x00\t\n\f\r ]+(\d+)", self.data[marker:marker + 64]) if marker >= 0 else None
        if not match:
            raise PdfError("PDF has no startxref; the file is damaged or truncated")
        offset: Optional[int] = int(match.group(1))
        seen = set()
        while offset is not None:
            if offset in seen or offset >= len(self.data):
                raise PdfError("cross-reference chain is damaged")
            seen.add(offset)
            section, trailer = self._xref_section(offset)
            for number, entry in section.items():
                self.entries.setdefault(number, entry)
            if not self.trailer:
                self.trailer = trailer
            if b"Encrypt" in trailer:
                self.trailer.setdefault(b"Encrypt", trailer[b"Encrypt"])
            previous = trailer.get(b"Prev")
            if previous is not None and not isinstance(previous, Number):
                raise PdfError("cross-reference chain is damaged")
            offset = None if previous is None else int(previous)

    def _xref_section(self, offset: int) -> Tuple[Dict[int, Tuple[int, int, int]], Dict[bytes, Any]]:
        pos = self.parser.skip(offset)
        if not self.data.startswith(b"xref", pos):
            return self._xref_stream(offset)
        pos += 4
        section: Dict[int, Tuple[int, int, int]] = {}
        while True:
            head = _XREF_SECTION.match(self.data, pos)
            if not head:
                break
            first, count, pos = int(head.group(1)), int(head.group(2)), head.end()
            for number in range(first, first + count):
                row = _XREF_ENTRY.match(self.data, pos)
                if not row:
                    raise PdfError("cross-reference table is damaged")
                pos = row.end()
                kind = 1 if row.group(3) == b"n" else 0
                section[number] = (kind, int(row.group(1)), int(row.group(2)))
        pos = self.parser.skip(pos)
        if not self.data.startswith(b"trailer", pos):
            raise PdfError("cross-reference table has no trailer")
        trailer, _ = self.parser.value(pos + 7)
        if not isinstance(trailer, dict):
            raise PdfError("PDF trailer is damaged")
        hybrid = trailer.get(b"XRefStm")
        if isinstance(hybrid, Number):
            extra, _ = self._xref_stream(int(hybrid))
            for number, entry in extra.items():
                if section.get(number, (0, 0, 0))[0] == 0:
                    section[number] = entry
        return section, trailer

    def _xref_stream(self, offset: int) -> Tuple[Dict[int, Tuple[int, int, int]], Dict[bytes, Any]]:
        header = _OBJ_HEADER.match(self.data, offset)
        if not header:
            raise PdfError("startxref does not point at cross-reference data")
        stream = self._object_body(header.end())
        if not isinstance(stream, Stream) or stream.info.get(b"Type") != b"XRef":
            raise PdfError("startxref does not point at cross-reference data")
        info = stream.info
        try:
            widths = [int(w) for w in info[b"W"]]
            size = int(info[b"Size"])
            index = [int(n) for n in info.get(b"Index") or [0, size]]
        except (KeyError, TypeError, ValueError) as exc:
            raise PdfError("cross-reference stream is damaged") from exc
        rows = self.decode(stream)
        step = sum(widths)
        if len(widths) != 3 or min(widths) < 0 or step == 0 or len(index) % 2 or min(index) < 0:
            raise PdfError("cross-reference stream is damaged")
        if len(rows) < step * sum(index[1::2]):
            raise PdfError("cross-reference stream is too short")
        section: Dict[int, Tuple[int, int, int]] = {}
        pos = 0
        for first, count in zip(index[::2], index[1::2]):
            for number in range(first, first + count):
                fields = []
                for width in widths:
                    fields.append(int.from_bytes(rows[pos:pos + width], "big"))
                    pos += width
                kind = fields[0] if widths[0] else 1
                if kind <= 2:
                    section.setdefault(number, (kind, fields[1], fields[2]))
        return section, info

    # Objects

    def _object_body(self, pos: int) -> Any:
        value, pos = self.parser.value(pos)
        pos = self.parser.skip(pos)
        if not self.data.startswith(b"stream", pos):
            if not self.data.startswith(b"endobj", pos):
                raise PdfError(f"object is not closed near byte {pos}")
            return value
        if not isinstance(value, dict):
            raise PdfError(f"stream without a dictionary near byte {pos}")
        length = self.resolve(value.get(b"Length"))
        if not isinstance(length, Number) or length < 0:
            raise PdfError(f"stream has no usable length near byte {pos}")
        lead = _STREAM_START.match(self.data, pos)
        if lead is None:
            raise PdfError(f"stream keyword is not followed by a line break near byte {pos}")
        start = lead.end()
        if not _ENDSTREAM.match(self.data, start + int(length)):
            raise PdfError(f"stream length is wrong near byte {pos}")
        return Stream(value, self.data[start:start + int(length)])

    def _container(self, number: int) -> List[Tuple[int, Any]]:
        if number not in self._containers:
            if self.entries.get(number, (0, 0, 0))[0] != 1:
                raise PdfError("object stream is missing")
            stream = self.get(number)
            if not isinstance(stream, Stream) or stream.info.get(b"Type") != b"ObjStm":
                raise PdfError("object stream is damaged")
            count, first = self.resolve(stream.info.get(b"N")), self.resolve(stream.info.get(b"First"))
            if not isinstance(count, Number) or not isinstance(first, Number):
                raise PdfError("object stream is damaged")
            body = self.decode(stream)
            header = body[:int(first)].split()[:2 * int(count)]
            if len(header) != 2 * int(count) or not all(item.isdigit() for item in header):
                raise PdfError("object stream is damaged")
            parser = Parser(body)
            self._containers[number] = [
                (int(member), parser.value(int(first) + int(where))[0])
                for member, where in zip(header[::2], header[1::2])
            ]
        return self._containers[number]

    def get(self, number: int, generation: Optional[int] = None) -> Any:
        """Return an object by number; an undeclared object is null, as in the standard."""

        kind, a, b = self.entries.get(number, (0, 0, 0))
        if kind == 0:
            return None
        if generation is not None and generation != (b if kind == 1 else 0):
            raise PdfError(f"reference to object {number} uses the wrong generation")
        if number in self._cache:
            return self._cache[number]
        if number in self._loading:
            raise PdfError(f"object {number} depends on itself")
        self._loading.add(number)
        try:
            if kind == 1:
                header = _OBJ_HEADER.match(self.data, a)
                if not header or int(header.group(1)) != number or int(header.group(2)) != b:
                    raise PdfError(f"cross-reference entry for object {number} is wrong")
                value = self._object_body(header.end())
            else:
                members = self._container(a)
                if b >= len(members) or members[b][0] != number:
                    raise PdfError(f"object stream entry for object {number} is wrong")
                value = members[b][1]
        finally:
            self._loading.discard(number)
        self._cache[number] = value
        return value

    def resolve(self, value: Any) -> Any:
        for _ in range(32):
            if isinstance(value, Repeated):
                raise PdfError("dictionary repeats a key with different values")
            if not isinstance(value, Ref):
                return value
            value = self.get(value.number, value.generation)
        raise PdfError("reference chain is too long")

    def filters(self, stream: Stream) -> List[Tuple[bytes, Dict[bytes, Any]]]:
        if stream.info.get(b"F") is not None:
            raise PdfError("stream data is stored in an external file")
        names, params = self.resolve(stream.info.get(b"Filter")), self.resolve(stream.info.get(b"DecodeParms"))
        names = [] if names is None else names if isinstance(names, list) else [names]
        params = params if isinstance(params, list) else [params]
        result = []
        for i, name in enumerate(names):
            options = self.resolve(params[i]) if i < len(params) else None
            options = {k: self.resolve(v) for k, v in options.items()} if isinstance(options, dict) else {}
            result.append((self.resolve(name), options))
        return result

    def decode(self, stream: Stream) -> bytes:
        data = stream.raw
        for name, params in self.filters(stream):
            if name in (b"FlateDecode", b"Fl"):
                data = _unpredict(_limited_inflate(data), params)
            elif name in (b"LZWDecode", b"LZW"):
                early = params.get(b"EarlyChange")
                data = _unpredict(_lzw(data, 1 if early is None else int(early)), params)
            elif name in (b"ASCIIHexDecode", b"AHx"):
                data = _ascii_filter(b"ASCIIHexDecode", data)
            elif name in (b"ASCII85Decode", b"A85"):
                data = _ascii_filter(b"ASCII85Decode", data)
            elif name in (b"RunLengthDecode", b"RL"):
                data = _run_length(data)
            else:
                raise PdfError("a content or structure stream uses an unsupported filter")
        return data

    # Page tree

    def pages(self) -> Iterator[Dict[bytes, Any]]:
        """Yield page dictionaries in reading order with inherited attributes filled in."""

        root = self.catalog.get(b"Pages")
        declared = self.resolve(self.resolve(root).get(b"Count"))
        inheritable = (b"Resources", b"MediaBox", b"CropBox", b"Rotate")
        stack: List[Tuple[Any, Dict[bytes, Any], frozenset]] = [(root, {}, frozenset())]
        found = visited = 0
        while stack:
            link, inherited, ancestors = stack.pop()
            visited += 1
            if visited > MAX_TREE_NODES:
                raise PdfError("page tree is too large")
            node = self.resolve(link)
            if not isinstance(node, dict):
                raise PdfError("page tree has a missing or damaged page")
            merged = dict(inherited)
            merged.update({k: node[k] for k in inheritable if self.resolve(node.get(k)) is not None})
            kind = self.resolve(node.get(b"Type"))
            if b"Kids" in node or kind == b"Pages":
                if kind == b"Page":
                    raise PdfError("page tree node is both a page and a group")
                kids = self.resolve(node.get(b"Kids"))
                if not isinstance(kids, list):
                    raise PdfError("page tree group has no list of pages")
                if isinstance(link, Ref):
                    if link.number in ancestors or len(ancestors) > 1000:
                        raise PdfError("page tree contains a loop or is too deep")
                    ancestors = ancestors | {link.number}
                stack.extend((kid, merged, ancestors) for kid in reversed(kids))
                continue
            if kind not in (None, b"Page"):
                raise PdfError("page tree contains something that is not a page")
            found += 1
            page = dict(node)
            page.update(merged)
            yield page
        if not isinstance(declared, Number) or int(declared) != found:
            raise PdfError(f"page tree is inconsistent: it declares a different count from the {found} pages found")
        if found == 0:
            raise PdfError("PDF contains no leaf pages")
