import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from research_agent_skills.duplex_pdf import PdfError, build_plan, inspect_pdf, interleave_blank_pages, page_count


def make_pdf(path: Path, pages: int = 3) -> None:
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        (b"<< /Type /Pages /Kids [" + b" ".join(f"{3 + i} 0 R".encode() for i in range(pages)) + f"] /Count {pages} >>".encode()),
    ]
    for index in range(pages):
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {3 + pages + index} 0 R >>".encode())
    for index in range(pages):
        objects.append(b"<< /Length 1 >>\nstream\nX\nendstream")
    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, body in enumerate(objects, 1):
        offsets.append(len(output))
        output.extend(f"{number} 0 obj\n".encode() + body + b"\nendobj\n")
    xref = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode())
    output.extend(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    path.write_bytes(output)


class DuplexPdfTests(unittest.TestCase):
    def test_page_count(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.pdf"
            make_pdf(path, 3)
            self.assertEqual(page_count(path), 3)

    def test_inspector_reports_boxes_and_nonblank_pages(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.pdf"
            make_pdf(path, 2)
            info = inspect_pdf(path)
            self.assertEqual(info.pages, 2)
            self.assertEqual(info.media_boxes[0], (0.0, 0.0, 612.0, 792.0))
            self.assertEqual(info.blank_pages, (False, False))

    def test_interleave_doubles_pages_and_normalizes_a4(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, target = root / "input.pdf", root / "output.pdf"
            make_pdf(source, 3)
            result = interleave_blank_pages(source, target)
            self.assertEqual((result.pages, result.output_pages), (3, 6))
            info = inspect_pdf(target)
            self.assertEqual(info.pages, 6)
            self.assertEqual(info.blank_pages, (False, True, False, True, False, True))
            self.assertEqual(info.media_boxes[1], (0.0, 0.0, 595.28, 841.89))
            self.assertEqual(info.media_boxes[0], (0.0, 0.0, 595.28, 841.89))

    def test_one_page_and_empty_page_cases(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for count in (1, 2, 5):
                source, target = root / f"input{count}.pdf", root / f"output{count}.pdf"
                make_pdf(source, count)
                interleave_blank_pages(source, target)
                self.assertEqual(page_count(target), count * 2)

    def test_source_is_unchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, target = root / "input.pdf", root / "output.pdf"
            make_pdf(source, 2)
            before = source.read_bytes()
            interleave_blank_pages(source, target)
            self.assertEqual(before, source.read_bytes())

    def test_plan(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "input.pdf"
            make_pdf(source, 4)
            plan = build_plan(source)
            self.assertEqual(plan.backend, "stdlib")
            self.assertEqual(plan.output_pages, 8)

    def test_invalid_pdf(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.pdf"
            path.write_text("plain text", encoding="utf-8")
            with self.assertRaises(PdfError):
                page_count(path)

    def test_cli_help(self):
        environment = dict(__import__("os").environ, PYTHONPATH=str(Path(__file__).parents[1] / "src"))
        result = subprocess.run([sys.executable, "-c", "from research_agent_skills.cli import duplex_pad_pdf_main; raise SystemExit(duplex_pad_pdf_main())", "--help"], capture_output=True, text=True, env=environment)
        self.assertEqual(result.returncode, 0)
        self.assertIn("Insert blank pages", result.stdout)

    def test_cli_dry_run_and_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, target = root / "input.pdf", root / "output.pdf"
            make_pdf(source, 2)
            environment = dict(__import__("os").environ, PYTHONPATH=str(Path(__file__).parents[1] / "src"))
            dry = subprocess.run([sys.executable, "-c", "from research_agent_skills.cli import duplex_pad_pdf_main; raise SystemExit(duplex_pad_pdf_main())", str(source), str(target), "--dry-run"], capture_output=True, text=True, env=environment)
            self.assertEqual(dry.returncode, 0)
            self.assertIn("output_pages=4", dry.stdout)
            run = subprocess.run([sys.executable, "-c", "from research_agent_skills.cli import duplex_pad_pdf_main; raise SystemExit(duplex_pad_pdf_main())", str(source), str(target)], capture_output=True, text=True, env=environment)
            self.assertEqual(run.returncode, 0)
            self.assertEqual(page_count(target), 4)


if __name__ == "__main__":
    unittest.main()
