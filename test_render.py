import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import hwpx_render as render

try:
    from PIL import Image
except ImportError:
    Image = None


@unittest.skipUnless(Image, "requires render extra")
class PrintReview(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source, self.copy, self.a, self.b = [
            self.root / name for name in ("base.hwpx", "copy.hwpx", "a.pdf", "b.pdf")]
        self.source.write_bytes(b"source")
        self.copy.write_bytes(b"copy")
        self.white = Image.new("RGB", (260, 320), "white")
        self.marked = self.white.copy()
        self.marked.putpixel((0, 0), (255, 255, 254))
        self.marked.putpixel((259, 319), (254, 255, 255))

    def test_edges_and_one_channel_changes(self):
        self.assertEqual(render.regions(self.white, self.marked),
                         (2, [[0, 0, 1, 1], [259, 319, 260, 320]]))
        self.assertEqual(render.regions(self.white, self.white), (0, []))

    def test_failed_render_leaves_no_green_report(self):
        self.a.write_bytes(b"x")
        self.b.write_bytes(b"y")
        with patch.object(render, "geometry", side_effect=ValueError):
            with self.assertRaises(ValueError):
                render.compare(self.source, self.copy, self.a, self.b)

    @unittest.skipUnless(shutil.which("pdfinfo") and shutil.which("pdftoppm"), "requires Poppler")
    def test_real_pdf_pair_and_page_count(self):
        self.white.save(self.a, "PDF")
        self.white.save(self.b, "PDF", save_all=True, append_images=[self.marked])
        report = render.compare(self.source, self.copy, self.a, self.b)
        self.assertEqual(report["pages"], [1, 2])
        self.assertEqual([x["kind"] for x in report["changes"]], ["inserted"])
        self.assertIsNone(report["changes"][0]["before"])
        self.assertEqual(render.compare(self.source, self.copy, self.b, self.a)["changes"][0]["kind"], "removed")
        Image.new("RGB", (200, 200), "white").save(self.b, "PDF")
        self.assertEqual(render.compare(self.source, self.copy, self.a, self.b)["changes"][0]["kind"], "geometry")

    @unittest.skipUnless(shutil.which("pdfinfo") and shutil.which("pdftoppm"), "requires Poppler")
    def test_cli_with_real_pixels(self):
        self.white.save(self.a, "PDF")
        self.marked.paste("black", (90, 200, 120, 230))
        self.marked.save(self.b, "PDF")
        out = self.root / "report"
        render.main(list(map(str, [self.source, self.copy, self.a, self.b, out])))
        data = json.loads((out / "changes.json").read_text())
        self.assertFalse(data["submissionAuthorized"])
        self.assertEqual(data["beforePdfSha256"], render.sha(self.a))
        self.assertGreater(data["changes"][0]["pixels"], 0)
        self.assertIn("data:image/png", (out / "review.html").read_text(encoding="utf8"))
