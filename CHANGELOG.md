# Changelog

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
