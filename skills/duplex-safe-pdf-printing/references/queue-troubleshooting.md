# Queue troubleshooting

## Output is still double-sided

Inspect the page sequence of the submitted PDF first. An empty page must follow every content page, including the last one. Then check that the released job is the padded file and not an earlier upload.

## Media size is wrong

Check the MediaBox of both content and blank pages. `duplex-pad-pdf` writes A4 for all of them, so a different size usually means that another file was submitted or that a driver rescaled the job.

## The tool refuses the PDF

The message gives the reason, and no file is written.

- **Encrypted:** open the file with its password and save an unencrypted copy, if you are allowed to.
- **Damaged cross-reference data, wrong stream lengths, or inconsistent page counts:** open the file in a viewer and print or export it to a new PDF. If `qpdf` is installed, `qpdf damaged.pdf repaired.pdf` can rebuild the file.
- **Annotation without an appearance or without a selected one, or form fields that the viewer must redraw:** print the file to PDF from a viewer, which draws them into the page.

Compare the repaired copy with the original by eye, then convert it. Repeat the checks in the skill afterwards.
