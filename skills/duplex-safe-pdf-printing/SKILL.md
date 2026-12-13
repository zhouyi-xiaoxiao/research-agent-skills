---
name: duplex-safe-pdf-printing
description: Prepare a PDF for effectively single-sided output on an automatic-duplex queue by adding blank reverse pages.
---

# Duplex-safe PDF printing

Use this skill when a print queue may force duplex output but every content page should have a blank reverse side. The PDF carries the instruction through its page sequence, so queue settings and message wording are not the only safeguard.

## Preparation

1. Start from the final content PDF.
2. Confirm the content pages use A4 media boxes, approximately 595.28 by 841.89 points.
3. Add one empty A4 page immediately after every content page.
4. Keep the source file unchanged and give the output a name containing `A4_blank_back_duplex_safe`.

The `duplex-pad-pdf` command performs the supported transformation without external runtime packages. It can inspect an ordinary uncompressed PDF and reports when a compressed, encrypted, or otherwise complex file needs an optional PDF backend.

## Verification

- The output page count is exactly twice the content-page count.
- The first content page and its blank reverse page have A4 media boxes.
- Blank pages contain no drawing commands or text.
- Open the output with an independent PDF viewer before releasing the print job.
- If an earlier unsafe job was submitted, release only the newly named safe output.
