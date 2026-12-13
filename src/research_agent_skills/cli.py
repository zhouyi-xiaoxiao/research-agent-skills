"""Console entry points."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import List, Optional

from .duplex_pdf import PdfError, build_plan, interleave_blank_pages
from .skill_lint import lint_path


def skill_lint_main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="skill-lint", description="Validate Agent Skills directories")
    parser.add_argument("paths", nargs="+", type=Path)
    args = parser.parse_args(argv)
    issues = [issue for path in args.paths for issue in lint_path(path)]
    for issue in issues:
        print(issue, file=sys.stderr)
    if not issues:
        print(f"skill-lint: {len(args.paths)} path(s) passed")
    return 1 if issues else 0


def duplex_pad_pdf_main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="duplex-pad-pdf", description="Insert blank pages after PDF content pages")
    parser.add_argument("input", nargs="?", type=Path)
    parser.add_argument("output", nargs="?", type=Path)
    parser.add_argument("--dry-run", action="store_true", help="show the planned operation without writing")
    args = parser.parse_args(argv)
    if args.input is None:
        parser.print_help()
        return 0
    try:
        plan = build_plan(args.input, args.output)
        if args.dry_run:
            print(f"backend={plan.backend} pages={plan.pages} output_pages={plan.output_pages} output={plan.output_path}")
            return 0 if plan.backend == "stdlib" else 2
        if args.output is None:
            args.output = plan.output_path
        result = interleave_blank_pages(args.input, args.output)
        print(f"wrote {result.output_pages} pages to {result.output_path}")
        return 0
    except (OSError, PdfError) as exc:
        print(f"duplex-pad-pdf: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(skill_lint_main())
