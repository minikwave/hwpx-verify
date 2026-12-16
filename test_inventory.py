from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import zipfile

from hwpx_inventory import inventory, main


class InventoryTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)

    def sample(self, name="private-title", *, width="2", ref="pic", data=b"x", extra="", count=2):
        path = self.base / (name + ".hwpx")
        section = f"""<s:sec xmlns:s="http://www.hancom.co.kr/hwpml/2011/section"
                    xmlns:p="http://www.hancom.co.kr/hwpml/2011/paragraph">
          <p:tbl rowCnt="1" colCnt="{count}"><p:tr>
          <p:tc><p:cellAddr colAddr="0" rowAddr="0"/><p:cellSpan rowSpan="1" colSpan="{width}"/>
          <p:t>confidential</p:t></p:tc>{extra}</p:tr></p:tbl>
          <p:rect/><p:pic><p:img binaryItemIDRef="{ref}"/></p:pic></s:sec>"""
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("mimetype", "application/hwp+zip")
            z.writestr("Contents/content.hpf", '<package><item id="pic" href="BinData/pic.bmp"/></package>')
            z.writestr("Contents/header.xml", "<header/>")
            z.writestr("Contents/section0.xml", section)
            if data:
                z.writestr("BinData/pic.bmp", data)
        return path

    def test_merged_and_media(self):
        report = inventory([self.sample(), self.sample("diff", data=b"y")])
        a, b = report["files"]
        self.assertEqual([a[k] for k in ("tables", "cells", "merges", "pictures", "shapes",
                                        "references", "assets")], [1] * 7)
        self.assertNotEqual(a["mediaSha256"], b["mediaSha256"])
        self.assertEqual(a["gridSha256"], b["gridSha256"])
        self.assertFalse(report["submissionAuthorized"])
        self.assertNotIn("private-title", json.dumps(report))
        self.assertNotIn("confidential", json.dumps(report))

    def test_missing_or_dangling_media(self):
        results = inventory([self.sample("empty", data=None), self.sample(ref="gone")])
        self.assertEqual([r["reason"] for r in results["files"]], ["image_entry", "image_reference"])

    def test_bad_span_or_overlap(self):
        duplicate = ('<p:tc><p:cellAddr colAddr="1" rowAddr="0"/>'
                     '<p:cellSpan rowSpan="1" colSpan="1"/></p:tc>')
        for kwargs in [dict(width=x) for x in ("0", "1", "3", "-1", "1e1")] + [
                dict(extra=duplicate), dict(count=999999)]:
            with self.subTest(kwargs=kwargs):
                self.assertEqual(inventory([self.sample(**kwargs)])["files"][0]["reason"], "grid")

    def test_batch_continues(self):
        buf = StringIO()
        with redirect_stdout(buf):
            self.assertEqual(main([str(self.base / "absent"), str(self.sample())]), 1)
        rows = json.loads(buf.getvalue())["files"]
        self.assertEqual([r["status"] for r in rows], ["review", "inspected"])
        self.assertEqual(rows[1]["index"], 2)

    def test_no_overwrite(self):
        out = self.base / "results.json"
        original = self.sample()
        self.assertEqual(main([str(original), "--out", str(out)]), 0)
        with self.assertRaises(FileExistsError):
            main([str(original), "--out", str(out)])
        self.assertEqual(json.loads(out.read_bytes()), inventory([original]))
