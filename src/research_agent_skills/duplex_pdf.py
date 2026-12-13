"""Minimal PDF page inspection and blank-page interleaving.

The writer intentionally targets ordinary PDFs with indirect objects and an
uncompressed page tree. It leaves the source untouched and reports when a
third-party backend is needed for compressed or encrypted files.
"""

from __future__ import annotations

from dataclasses import dataclass
import re
from pathlib import Path
from typing import List, Optional, Tuple


class PdfError(ValueError):
    """Raised when a PDF is outside the small supported writer subset."""


@dataclass(frozen=True)
class PdfPlan:
    input_path: Path
    output_path: Path
    pages: int
    output_pages: int
    backend: str
    reason: str


@dataclass(frozen=True)
class PdfInfo:
    """Basic facts extracted without rendering a PDF."""

    pages: int
    media_boxes: Tuple[Tuple[float, float, float, float], ...]
    blank_pages: Tuple[bool, ...]


_OBJECT = re.compile(rb"(?ms)^(\d+)\s+(\d+)\s+obj\s*(.*?)\s*endobj")
_REF = re.compile(rb"(\d+)\s+0\s+R")


def _objects(data: bytes) -> dict[int, Tuple[int, bytes]]:
    found = {int(m.group(1)): (int(m.group(2)), m.group(3)) for m in _OBJECT.finditer(data)}
    if not found or b"xref" in data and not found:
        raise PdfError("PDF has no readable indirect objects")
    return found


def _pages_object(objects: dict[int, Tuple[int, bytes]]) -> tuple[int, bytes]:
    candidates = [(num, body) for num, (_, body) in objects.items() if re.search(rb"/Type\s*/Pages\b", body)]
    if not candidates:
        raise PdfError("PDF page tree is not readable")
    return candidates[0]


def page_count(path: Path) -> int:
    """Return the number of leaf page objects in a readable PDF."""

    data = Path(path).read_bytes()
    if not data.startswith(b"%PDF-"):
        raise PdfError("file does not start with a PDF header")
    objects = _objects(data)
    count = sum(1 for _, (_, body) in objects.items() if re.search(rb"/Type\s*/Page\b", body) and not re.search(rb"/Type\s*/Pages\b", body))
    if count == 0:
        raise PdfError("PDF contains no leaf pages")
    return count


def inspect_pdf(path: Path) -> PdfInfo:
    """Inspect page media boxes and whether each page has an empty stream."""

    data = Path(path).read_bytes()
    objects = _objects(data)
    catalog_id = max((n for n, (_, body) in objects.items() if re.search(rb"/Type\s*/Catalog\b", body)), default=None)
    if catalog_id is None:
        raise PdfError("PDF catalog not found")
    catalog = objects[catalog_id][1]
    root_match = re.search(rb"/Pages\s+(\d+)\s+0\s+R", catalog)
    if not root_match:
        raise PdfError("PDF catalog has no page tree")
    def leaves(number: int) -> List[bytes]:
        body = objects[number][1]
        if re.search(rb"/Type\s*/Page\b", body) and not re.search(rb"/Type\s*/Pages\b", body):
            return [body]
        match = re.search(rb"/Kids\s*\[(.*?)\]", body, re.S)
        if not match:
            return []
        child_ids = [int(value) for value in re.findall(rb"(\d+)\s+0\s+R", match.group(1))]
        result: List[bytes] = []
        for child in child_ids:
            result.extend(leaves(child))
        return result
    page_objects = leaves(int(root_match.group(1)))
    boxes: List[Tuple[float, float, float, float]] = []
    blanks: List[bool] = []
    for body in page_objects:
        match = re.search(rb"/MediaBox\s*\[\s*([-+0-9.]+)\s+([-+0-9.]+)\s+([-+0-9.]+)\s+([-+0-9.]+)\s*\]", body)
        if not match:
            raise PdfError("page has no explicit MediaBox")
        boxes.append(tuple(float(value) for value in match.groups()))  # type: ignore[arg-type]
        contents = re.search(rb"/Contents\s+(\d+)\s+0\s+R", body)
        stream_body = objects.get(int(contents.group(1)), (0, b""))[1] if contents else b""
        blanks.append(bool(re.search(rb"stream\s*\r?\n\s*\r?\nendstream", stream_body, re.S)))
    return PdfInfo(len(page_objects), tuple(boxes), tuple(blanks))


def _external_backend() -> Optional[str]:
    try:
        import importlib.util

        if importlib.util.find_spec("pypdf") is not None:
            return "pypdf"
    except (ImportError, ValueError):
        pass
    import shutil

    return "qpdf" if shutil.which("qpdf") else None


def build_plan(input_path: Path, output_path: Optional[Path] = None) -> PdfPlan:
    """Build a dry-run plan without writing output."""

    source = Path(input_path)
    target = Path(output_path) if output_path else source.with_name(source.stem + "_A4_blank_back_duplex_safe.pdf")
    try:
        pages = page_count(source)
        backend, reason = "stdlib", "readable indirect-object page tree"
    except PdfError as exc:
        pages = 0
        backend = _external_backend() or "unsupported"
        reason = str(exc)
    return PdfPlan(source, target, pages, pages * 2, backend, reason)


def _rewrite_pdf(objects: dict[int, Tuple[int, bytes]], pages_id: int, page_ids: List[int], catalog_id: int) -> bytes:
    max_id = max(objects)
    objects = dict(objects)
    new_pages_id = max_id + 1
    blank_stream_id = max_id + 2
    blank_ids = list(range(max_id + 3, max_id + 3 + len(page_ids)))
    all_kids = b" ".join([f"{pid} 0 R".encode("ascii") for pair in zip(page_ids, blank_ids) for pid in pair])
    objects[new_pages_id] = (0, b"<< /Type /Pages /Kids [" + all_kids + f"] /Count {len(page_ids) * 2} /MediaBox [0 0 595.28 841.89] >>".encode("ascii"))
    objects[blank_stream_id] = (0, b"<< /Length 0 >>\nstream\n\nendstream")
    for blank_id, page_id in zip(blank_ids, page_ids):
        page_body = objects[page_id][1]
        page_body = re.sub(rb"/Parent\s+\d+\s+0\s+R", f"/Parent {new_pages_id} 0 R".encode("ascii"), page_body, count=1)
        page_body = re.sub(rb"/MediaBox\s*\[[^]]+\]", b"/MediaBox [0 0 595.28 841.89]", page_body, count=1, flags=re.S)
        if b"/MediaBox" not in page_body:
            page_body = page_body.rstrip()[:-2] + b" /MediaBox [0 0 595.28 841.89] >>"
        objects[page_id] = objects[page_id][0], page_body
        objects[blank_id] = (0, f"<< /Type /Page /Parent {new_pages_id} 0 R /MediaBox [0 0 595.28 841.89] /Contents {blank_stream_id} 0 R >>".encode("ascii"))
    catalog_body = objects[catalog_id][1]
    catalog_body = re.sub(rb"/Pages\s+\d+\s+0\s+R", f"/Pages {new_pages_id} 0 R".encode("ascii"), catalog_body, count=1)
    new_catalog_id = max(objects) + 1
    objects[new_catalog_id] = (0, catalog_body)
    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for number in sorted(objects):
        if number == 0:
            continue
        offsets.append(len(out))
        generation, body = objects[number]
        out.extend(f"{number} {generation} obj\n".encode("ascii"))
        out.extend(body.rstrip() + b"\nendobj\n")
    xref = len(out)
    size = max(objects) + 1
    out.extend(f"xref\n0 {size}\n0000000000 65535 f \n".encode("ascii"))
    offset_map = {num: off for num, off in zip(sorted(n for n in objects if n), offsets[1:])}
    for number in range(1, size):
        out.extend(f"{offset_map[number]:010d} {objects[number][0]:05d} n \n".encode("ascii"))
    out.extend(f"trailer\n<< /Size {size} /Root {new_catalog_id} 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("ascii"))
    return bytes(out)


def interleave_blank_pages(input_path: Path, output_path: Path) -> PdfPlan:
    """Write a PDF with one blank page after each source page."""

    source, target = Path(input_path), Path(output_path)
    data = source.read_bytes()
    objects = _objects(data)
    pages_id, _ = _pages_object(objects)
    catalog_id = max((n for n, (_, body) in objects.items() if re.search(rb"/Type\s*/Catalog\b", body)), default=None)
    if catalog_id is None:
        raise PdfError("PDF catalog not found")
    page_ids = [n for n, (_, body) in sorted(objects.items()) if re.search(rb"/Type\s*/Page\b", body) and not re.search(rb"/Type\s*/Pages\b", body)]
    if not page_ids:
        raise PdfError("PDF contains no leaf pages")
    target.write_bytes(_rewrite_pdf(objects, pages_id, page_ids, catalog_id))
    return PdfPlan(source, target, len(page_ids), len(page_ids) * 2, "stdlib", "interleaved blank pages")
