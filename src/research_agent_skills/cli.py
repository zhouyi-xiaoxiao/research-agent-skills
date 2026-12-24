"""Console entry points."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import List, Optional

from .duplex_pdf import PdfError, build_plan, default_target, interleave_blank_pages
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
    parser = argparse.ArgumentParser(
        prog="duplex-pad-pdf",
        description="Insert blank pages after PDF content pages and fit everything to A4",
        epilog="Exit status: 0 converted (or convertible with --dry-run), 2 refused or failed with no output written.",
    )
    parser.add_argument("input", nargs="?", type=Path)
    parser.add_argument("output", nargs="?", type=Path, help="default: INPUT_A4_blank_back_duplex_safe.pdf next to the input")
    parser.add_argument("--dry-run", action="store_true", help="run the conversion and its checks without writing")
    args = parser.parse_args(argv)
    if args.input is None:
        parser.print_help()
        return 0
    try:
        if args.dry_run:
            plan = build_plan(args.input, args.output)
            if plan.backend == "unsupported":
                raise PdfError(plan.reason)
            print(f"backend={plan.backend} pages={plan.pages} output_pages={plan.output_pages} output={plan.output_path}")
        else:
            plan = interleave_blank_pages(args.input, args.output or default_target(args.input))
            print(f"wrote {plan.output_pages} pages to {plan.output_path}")
        for note in plan.notes:
            print(f"duplex-pad-pdf: note: {note}", file=sys.stderr)
        return 0
    except (OSError, PdfError) as exc:
        print(f"duplex-pad-pdf: {exc}", file=sys.stderr)
        target = args.output or default_target(args.input)
        if not args.dry_run and target.exists():
            print(f"duplex-pad-pdf: nothing was written; the existing {target} is from an earlier run", file=sys.stderr)
        else:
            print("duplex-pad-pdf: nothing was written", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(skill_lint_main())
