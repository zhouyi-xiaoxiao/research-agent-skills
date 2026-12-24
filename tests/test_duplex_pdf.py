import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).parent))

import pdf_samples as samples
from research_agent_skills._pdf_reader import Document, Stream, _lzw, _run_length
from research_agent_skills.duplex_pdf import (
    PdfError, _convert, _guarded, _inspect, _placement, _printed_annotations, build_plan, inspect_pdf, interleave_blank_pages, page_count,
)

A4_BOX = (0.0, 0.0, 595.28, 841.89)


def source_page_streams(data):
    """Decoded page content of an output file, in page order, read from the drawn forms."""

    document = Document(data)
    result = []
    for page in list(document.pages())[::2]:
        forms = document.resolve(page[b"Resources"][b"XObject"])
        result.append(document.decode(document.resolve(forms[b"SourcePage"])))
    return result


class FolderTestCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.source, self.target = self.root / "input.pdf", self.root / "output.pdf"

    def convert(self, data):
        self.source.write_bytes(data)
        return interleave_blank_pages(self.source, self.target)


class ConversionTests(FolderTestCase):
    def test_every_convertible_sample(self):
        for name, make in samples.CONVERTIBLE.items():
            with self.subTest(name):
                data = make()
                result, pages, _ = _convert(data)
                info = _inspect(result)
                self.assertEqual(pages, _inspect(data).pages)
                self.assertEqual(info.pages, 2 * pages)
                self.assertEqual(set(info.media_boxes), {A4_BOX})
                self.assertEqual(info.blank_pages, (False, True) * pages)

    def test_written_file_and_summary(self):
        result = self.convert(samples.write_objects(samples.simple_objects(3)))
        self.assertEqual((page_count(self.source), result.pages, result.output_pages), (3, 3, 6))
        info = inspect_pdf(self.target)
        self.assertEqual((info.pages, set(info.media_boxes), info.blank_pages), (6, {A4_BOX}, (False, True) * 3))
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), ["input.pdf", "output.pdf"])

    def test_reading_order_follows_the_page_tree(self):
        output, _, _ = _convert(samples.shuffled())
        words = [content.split(b"(")[1].split(b")")[0] for content in source_page_streams(output)]
        self.assertEqual(words, [b"First", b"Second", b"Third"])

    def test_update_uses_the_newest_objects(self):
        output, _, _ = _convert(samples.updated())
        words = [content.split(b"(")[1].split(b")")[0] for content in source_page_streams(output)]
        self.assertEqual(words, [b"Page 3", b"Revised 1", b"Page 2"])

    def test_inherited_resources_reach_the_output(self):
        document = Document(_convert(samples.inherited())[0])
        for page in list(document.pages())[::2]:
            fonts = document.resolve(page[b"Resources"][b"Font"])
            self.assertEqual(document.resolve(fonts[b"F1"])[b"BaseFont"], b"Helvetica")

    def test_stream_data_starts_after_the_line_break(self):
        for tail in (b"", b"\n\n", b"\r\n", b"\r\n\r\n", b"\0\0\0\0"):
            for gap in (b"\n", b"\r\n", b"\r", b" \n", b" \r\n", b"\t\n", b"  \n", b" \r"):
                with self.subTest(gap=gap, tail=tail):
                    output, _, _ = _convert(samples.gapped(gap, tail))
                    self.assertIn(b"stream\n" + zlib.compress(samples.text("Gap").encode()) + tail + b"\nendstream", output)

    def test_length_that_counts_the_gap_is_never_misread(self):
        for tail in (b"", b"\r\n", b"\0\0\0\0"):
            for gap in (b" \n", b" \r\n", b"\t\n", b" \r"):
                with self.subTest(gap=gap, tail=tail), self.assertRaises(PdfError):
                    _convert(samples.gapped(gap, tail, counted=len(gap)))

    def test_stream_keyword_without_a_line_break_is_refused(self):
        for tail in (b"", b"\r\n", b"\0\0\0\0"):
            for gap in (b"", b" ", b"\0\n", b"\f\n", b"%c\n"):
                with self.subTest(gap=gap, tail=tail), self.assertRaises(PdfError):
                    _convert(samples.gapped(gap, tail))

    def test_layer_visibility_is_kept(self):
        document = Document(_convert(samples.layered())[0])
        layers = document.resolve(document.catalog[b"OCProperties"])
        self.assertEqual(len(layers[b"D"][b"OFF"]), 1)

    def test_source_is_unchanged(self):
        data = samples.write_objects(samples.simple_objects(2))
        self.convert(data)
        self.assertEqual(self.source.read_bytes(), data)

    def test_screen_only_annotation_is_reported(self):
        self.assertIn("1 screen-only", self.convert(samples.annotated(flags=0)).notes[0])
        self.assertEqual(_convert(samples.annotated(flags=4))[2], ())
        self.assertEqual(_convert(samples.annotated(flags=2))[2], ())

    def test_hidden_annotation_is_not_drawn(self):
        for flags, drawn in ((4, 1), (6, 0), (0, 0), (36, 1)):
            document = Document(samples.annotated(flags=flags))
            page = next(document.pages())
            self.assertEqual(len(_printed_annotations(document, page, 0)[0]), drawn, flags)


class RefusalTests(FolderTestCase):
    def test_nothing_is_written_when_refusing(self):
        for name, make in samples.REFUSED.items():
            with self.subTest(name):
                self.source.write_bytes(make())
                with self.assertRaises(PdfError):
                    interleave_blank_pages(self.source, self.target)
                self.assertEqual([p.name for p in self.root.iterdir()], ["input.pdf"])
                self.assertEqual(build_plan(self.source).backend, "unsupported")

    def test_every_truncation_is_refused(self):
        data = samples.write_compressed(samples.simple_objects(2))
        for length in range(len(data) - 7):  # the last seven bytes are only the end marker
            with self.assertRaises(PdfError):
                _guarded(_convert, data[:length])

    def test_changed_bytes_never_raise_anything_else(self):
        for data in (samples.write_objects(samples.simple_objects(1)), samples.annotated()):
            for position in range(len(data)):
                broken = bytearray(data)
                broken[position] ^= 0x15
                try:
                    result, _, _ = _guarded(_convert, bytes(broken))
                except PdfError:
                    continue
                self.assertEqual(len(list(Document(result).pages())), 2)

    def test_output_may_not_replace_the_input(self):
        data = samples.write_objects(samples.simple_objects(1))
        self.source.write_bytes(data)
        link = self.root / "link.pdf"
        os.symlink(self.source, link)
        for target in (self.source, link):
            with self.assertRaises(PdfError):
                interleave_blank_pages(self.source, target)
        self.assertEqual(self.source.read_bytes(), data)


class GeometryTests(unittest.TestCase):
    def corner(self, matrix, x, y):
        a, b, c, d, e, f = matrix
        return round(a * x + c * y + e, 2), round(b * x + d * y + f, 2)

    def test_letter_is_scaled_and_centred(self):
        matrix, landscape = _placement((0, 0, 612, 792), 0, 1)
        self.assertFalse(landscape)
        self.assertEqual(self.corner(matrix, 0, 0), (0, 35.76))
        self.assertEqual(self.corner(matrix, 612, 792), (595.28, 806.13))

    def test_small_page_keeps_its_size(self):
        matrix, _ = _placement((10, 10, 110, 210), 0, 1)
        self.assertEqual(self.corner(matrix, 10, 10), (247.64, 320.94))
        self.assertEqual(self.corner(matrix, 110, 210), (347.64, 520.94))

    def test_landscape_fills_a_turned_sheet(self):
        matrix, landscape = _placement((0, 0, 841.89, 595.28), 0, 1)
        self.assertTrue(landscape)
        self.assertEqual(self.corner(matrix, 0, 0), (595.28, 0))
        self.assertEqual(self.corner(matrix, 841.89, 595.28), (0, 841.89))


class FilterTests(unittest.TestCase):
    def test_run_length(self):
        self.assertEqual(_run_length(b"\x02abc\xfed\x80"), b"abcddd")
        with self.assertRaises(PdfError):
            _run_length(b"\x05ab")

    def test_lzw_example_from_the_standard(self):
        self.assertEqual(_lzw(bytes.fromhex("800B6050220C0C8501"), 1), bytes([45, 45, 45, 45, 45, 65, 45, 45, 45, 66]))

    def test_all_predictors(self):
        import zlib

        row = b"\x0a\x14\x1e"
        coded = {0: row, 1: b"\x0a\x0a\x0a", 2: b"\x0a\x14\x1e", 3: b"\x0a\x0f\x14", 4: b"\x0a\x0a\x0a"}
        document = Document(samples.write_objects(samples.simple_objects(1)))
        for kind, data in coded.items():
            info = {b"Filter": b"FlateDecode", b"DecodeParms": {b"Predictor": 15, b"Columns": 3}}
            self.assertEqual(document.decode(Stream(info, zlib.compress(bytes([kind]) + data))), row, kind)


class CommandLineTests(FolderTestCase):
    def run_cli(self, *arguments):
        environment = dict(os.environ, PYTHONPATH=str(Path(__file__).parents[1] / "src"))
        code = "from research_agent_skills.cli import duplex_pad_pdf_main; raise SystemExit(duplex_pad_pdf_main())"
        return subprocess.run([sys.executable, "-c", code, *map(str, arguments)], capture_output=True, text=True, env=environment)

    def test_help(self):
        result = self.run_cli("--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("Insert blank pages", result.stdout)

    def test_dry_run_then_default_name(self):
        self.source.write_bytes(samples.write_compressed(samples.simple_objects(2)))
        dry = self.run_cli(self.source, "--dry-run")
        self.assertEqual(dry.returncode, 0, dry.stderr)
        self.assertIn("pages=2 output_pages=4", dry.stdout)
        self.assertEqual(len(list(self.root.iterdir())), 1)
        run = self.run_cli(self.source)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(page_count(self.root / "input_A4_blank_back_duplex_safe.pdf"), 4)

    def test_refusal_explains_and_mentions_an_older_output(self):
        self.source.write_bytes(samples.REFUSED["encrypted (declared)"]())
        for arguments in ((self.source, self.target), (self.source, "--dry-run")):
            result = self.run_cli(*arguments)
            self.assertEqual(result.returncode, 2)
            self.assertIn("encrypted", result.stderr)
            self.assertIn("nothing was written", result.stderr)
        self.target.write_bytes(b"old")
        self.assertIn("was left as it is", self.run_cli(self.source, self.target).stderr)
        self.assertEqual(self.target.read_bytes(), b"old")

    def test_missing_input(self):
        self.assertEqual(self.run_cli(self.source).returncode, 2)


if __name__ == "__main__":
    unittest.main()
