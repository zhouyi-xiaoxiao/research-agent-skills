---
name: duplex-safe-pdf-printing
description: Prepare a PDF for effectively single-sided output on an automatic-duplex queue by adding blank reverse pages.
---

# Duplex-safe PDF printing

Use this skill when a print queue may force duplex output but every content page should have a blank reverse side. The page sequence in the PDF does the work, so the result does not depend on queue settings or on a note to the print room.

## Preparation

1. Start from the final content PDF and keep it unchanged.
2. Check that it can be converted: `duplex-pad-pdf input.pdf --dry-run`. This runs the conversion and its checks without writing a file.
3. Convert it: `duplex-pad-pdf input.pdf output_A4_blank_back_duplex_safe.pdf`. Keep `A4_blank_back_duplex_safe` in the name.

The command draws each page, centred, on an A4 sheet of 595.28 by 841.89 points and puts an empty sheet after it. Larger pages are scaled down in proportion; smaller pages keep their size. Landscape pages use a portrait sheet with a viewing rotation, so they print along the long edge.

If the command refuses the file, it exits with status 2 and writes nothing. See [queue troubleshooting](references/queue-troubleshooting.md). Do not print an older output in its place.

## Verification

- The output has exactly twice as many pages as the source.
- Every page, including the blank ones, has an A4 media box.
- Blank pages contain no drawing commands, text, or annotations.
- Open the output in a PDF viewer and look at the first, last, and any landscape pages before releasing the job.
- If an earlier unsafe job was submitted, release only the newly named output.
