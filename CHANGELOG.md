# Changelog

## 0.2.1

### Fixed

- When a PDF had a space between the `stream` keyword and the line break, and the stream data ended in white-space or zero bytes or the declared length counted the space, the space was read as data. A page could come out blank, or an image in the wrong colours, without an error. The data now always starts after the line break; a file without that line break, or whose length does not fit, is refused. Version 0.1.0 did not have this problem.
- A printable annotation with several appearances and none selected was left out without a message. The file is now refused.

## 0.2.0

### Fixed

- `duplex-pad-pdf` ordered pages by object number, so a PDF whose object numbers did not follow its reading order came out shuffled. It now follows the page tree.
- Fonts, crop boxes, and rotation inherited from the page tree were lost, which could leave pages without text or turned the wrong way.
- Pages of other sizes were relabelled as A4 without moving their content, so it was cut off or off-centre. Pages are now scaled down when needed and centred.
- PDFs with object streams or cross-reference streams were refused. They are now supported, as are hybrid files.
- In incrementally updated PDFs, outdated copies of pages could be used. The cross-reference chain now decides which objects are current.
- Some files that could not be handled still produced an output. A refused file now leaves no output.

### Changed

- The result is read back and compared with the source before it is written, and it replaces the output path in one step.
- Printable annotations are drawn into the page; screen-only annotations are counted and left out.
- `--dry-run` runs the full conversion in memory. The tool no longer reports `pypdf` or `qpdf` as a backend, because it never used them.
- An output path that is the input file is refused.
- The physics-writing and audit skills are more detailed.

### Added

- Tests that compare conversions with pypdf and PDFium, a check that runs the README commands on an installed copy, and Python 3.9 and 3.10 in the test matrix.

## 0.1.0

- First release.
