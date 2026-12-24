"""Compare a converted PDF with its source using two independent libraries.

pypdf checks text, sheet size and order; PDFium renders both files so that
position, direction, clipping and blank backs are judged by what is drawn.
"""

import io

import pypdf
import pypdfium2

A4 = (595.28, 841.89)
FINE, BLOCK = 2.0, 8


def _words(page):
    return "".join(page.extract_text().split())


def _render(page, scale):
    """Return width, height, and tightly packed grey pixels, as they would be printed."""

    bitmap = page.render(scale=scale, optimize_mode="print", grayscale=True)
    data, width, stride = bytes(bitmap.buffer), bitmap.width, bitmap.stride
    assert bitmap.n_channels == 1
    if stride != width:
        data = b"".join(data[row * stride:row * stride + width] for row in range(bitmap.height))
    return width, bitmap.height, data


def _reduced(image, size):
    """Centre on a white sheet, then average blocks so antialiasing does not matter."""

    width, height, data = image
    left, top = round((size[0] - width) / 2), round((size[1] - height) / 2)
    white = b"\xff" * size[0]
    rows = []
    for y in range(size[1]):
        source = y - top
        if 0 <= source < height:
            line = data[source * width:(source + 1) * width]
            rows.append((white[:max(left, 0)] + line[max(-left, 0):] + white)[:size[0]])
        else:
            rows.append(white)
    blocks = []
    for y in range(0, size[1], BLOCK):
        group = rows[y:y + BLOCK]
        if all(row == white for row in group):
            blocks += [255.0] * len(range(0, size[0], BLOCK))
            continue
        for x in range(0, size[0], BLOCK):
            cells = [row[x:x + BLOCK] for row in group]
            blocks.append(sum(map(sum, cells)) / sum(map(len, cells)))
    return blocks


# What the judges need to know about particular samples.
OPTIONS = {
    "user unit": {"unit": 2.0},
    "printable stamp": {"added": "Stamped"},  # the stamp becomes part of the page
    "hybrid cross-reference": {"render": False},  # PDFium cannot load this minimal file
}


def problems(source, output, added="", unit=1.0, render=True, tolerance=70):
    """Return a list of differences; an empty list means both judges agree.

    ``added`` is text that the output should have on top of the source page's own,
    ``unit`` is the source's UserUnit, and ``render=False`` skips the image comparison.
    """

    found = []
    before, after = pypdf.PdfReader(io.BytesIO(source)), pypdf.PdfReader(io.BytesIO(output))
    drawn_before, drawn_after = pypdfium2.PdfDocument(source), pypdfium2.PdfDocument(output)
    try:
        if not len(after.pages) == len(drawn_after) == 2 * len(before.pages):
            return [f"{len(before.pages)} pages became {len(after.pages)}"]
        for number in range(len(after.pages)):
            page = after.pages[number]
            box = tuple(float(v) for v in page.mediabox)
            if box != (0.0, 0.0) + A4 or tuple(float(v) for v in page.cropbox) != box:
                found.append(f"output page {number + 1} is {box}")
            image = _render(drawn_after[number], FINE)
            if number % 2:
                if image[2].count(b"\xff") != len(image[2]) or _words(page):
                    found.append(f"output page {number + 1} is not blank")
                continue
            origin = number // 2
            if _words(page) != _words(before.pages[origin]) + added:
                found.append(f"text of source page {origin + 1} changed")
            if not render:
                continue
            original = drawn_before[origin]
            width, height = original.get_size()
            sheet = A4[::-1] if width > height else A4
            scale = min(unit, sheet[0] / width, sheet[1] / height)
            wanted = _reduced(_render(original, FINE * scale), image[:2])
            if (image[0] > image[1]) != (width > height):
                found.append(f"source page {origin + 1} changed orientation")
                continue
            worst = round(max(abs(x - y) for x, y in zip(wanted, _reduced(image, image[:2]))))
            if worst > tolerance:
                found.append(f"source page {origin + 1} is drawn differently (block difference {worst}/255)")
    finally:
        drawn_before.close()
        drawn_after.close()
    return found
