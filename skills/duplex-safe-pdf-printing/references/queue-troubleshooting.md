# Queue troubleshooting

## Output is still double-sided

Inspect the generated PDF page sequence first. A content page must be followed by an empty page, including the final content page.

## Media size is wrong

Check the MediaBox of both content and blank pages. Convert the source to A4 before padding when its page size is different.

## The tool reports an unsupported PDF

Keep the source unchanged and use a trusted PDF library or command-line backend to create the padded output. Re-run the page-count, media-box, and blank-page checks afterward.
