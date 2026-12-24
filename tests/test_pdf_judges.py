"""Check conversions with pypdf and PDFium. Needs the ``test`` extra."""

import io
import os
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).parent))

import pdf_samples as samples
from research_agent_skills.duplex_pdf import PdfError, _convert

try:
    import pdf_judges
    import pypdf
except ImportError:
    if os.environ.get("REQUIRE_PDF_JUDGES"):
        raise
    pdf_judges = None


@unittest.skipIf(pdf_judges is None, "install the 'test' extra to compare with pypdf and PDFium")
class JudgedConversionTests(unittest.TestCase):
    def convert(self, data):
        return _convert(data)[0]

    def test_samples_match_their_source(self):
        for name, make in samples.CONVERTIBLE.items():
            with self.subTest(name):
                data = make()
                self.assertEqual(pdf_judges.problems(data, self.convert(data), **pdf_judges.OPTIONS.get(name, {})), [])

    def test_the_judges_notice_a_wrong_order_and_a_wrong_position(self):
        first = samples.write_objects(samples.simple_objects(2))
        swapped = samples.write_objects(samples.simple_objects(2, labels=["Page 2", "Page 1"]))
        self.assertTrue(pdf_judges.problems(first, self.convert(swapped)))
        letter = samples.write_objects(samples.simple_objects(1, box="0 0 612 792"))
        self.assertTrue(pdf_judges.problems(letter, self.convert(samples.write_objects(samples.simple_objects(1)))))

    def test_really_encrypted_file_is_refused(self):
        writer = pypdf.PdfWriter(clone_from=io.BytesIO(samples.write_objects(samples.simple_objects(1))))
        writer.encrypt("", "owner", algorithm="RC4-128")
        buffer = io.BytesIO()
        writer.write(buffer)
        with self.assertRaisesRegex(PdfError, "encrypted"):
            self.convert(buffer.getvalue())


if __name__ == "__main__":
    unittest.main()
