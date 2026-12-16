"""Drawing placement comparisons use document order and one-based merged-cell paths."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import zipfile

from hwpx_inventory import inventory


class PlacementTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def make(self, name, *, column=1, nested=False, width="150", offset="10",
             text="private", tag="pic", missing=False):
        drawing = (f'<p:{tag}><p:sz width="{width}" height="40"/>'
                   f'<p:pos horzOffset="{offset}"/><p:img binaryItemIDRef="image"/>'
                   f'</p:{tag}>') if not missing else ""

        def table(content, at):
            cells = "".join(f'<p:tc><p:cellAddr rowAddr="0" colAddr="{i}"/>'
                            f'<p:cellSpan rowSpan="1" colSpan="{span}"/>'
                            f'<p:t>{text}</p:t>{content if i == at else ""}</p:tc>'
                            for i, span in [(0, 1), (1, 2)])
            return f'<p:tbl rowCnt="1" colCnt="3"><p:tr>{cells}</p:tr></p:tbl>'
        fragment = table(drawing, 1) if nested else drawing
        section = ('<s:sec xmlns:s="http://www.hancom.co.kr/hwpml/2011/section" '
                   'xmlns:p="http://www.hancom.co.kr/hwpml/2011/paragraph">'
                   + table(fragment, column) + '</s:sec>')
        dest = self.root / (name + ".hwpx")
        with zipfile.ZipFile(dest, "w") as z:
            z.writestr("mimetype", "application/hwp+zip")
            z.writestr("Contents/content.hpf", '<package><item id="image" href="BinData/p.bmp"/></package>')
            z.writestr("Contents/header.xml", "<header/>")
            z.writestr("Contents/section0.xml", section)
            z.writestr("BinData/p.bmp", b"unchanged")
        return dest

    def test_nested_merged_anchors(self):
        for nested in (False, True):
            a = self.make("left", column=0, nested=nested)
            b = self.make("right", nested=nested)
            first, second = inventory([a, b])["files"]
            for key in ("gridSha256", "mediaSha256"):
                self.assertEqual(first[key], second[key])
            self.assertNotEqual(first["placementSha256"], second["placementSha256"])
            diff = second["firstPlacementDifference"]
            self.assertEqual(diff["kind"], "anchor")
            inner = [[2, 1, 2]] if nested else []
            self.assertEqual(diff["before"], [0, [[1, 1, 1], *inner], "pic"])
            self.assertEqual(diff["after"], [0, [[1, 1, 2], *inner], "pic"])

    def test_geometry_and_text(self):
        paths = [self.make("original"), self.make("resized", width="195"),
                 self.make("moved", offset="5372"), self.make("text", text="changed")]
        record = inventory(paths)
        a, b, c, d = record["files"]
        for item in (b, c):
            self.assertEqual(item["firstPlacementDifference"]["kind"], "geometry")
        self.assertEqual(a["placementSha256"], d["placementSha256"])
        self.assertNotIn("firstPlacementDifference", d)
        self.assertNotIn("private", json.dumps(record))
        self.assertNotIn('"5372"', json.dumps(record))
        self.assertFalse(record["submissionAuthorized"])

    def test_sequence_and_empty(self):
        a, b = self.make("one"), self.make("empty", missing=True)
        self.assertIsNone(inventory([a,b])["files"][1]["firstPlacementDifference"]["after"])
        self.assertIsNone(inventory([b,a])["files"][1]["firstPlacementDifference"]["before"])
        d = inventory([a,self.make("shape", tag="rect")])["files"][1]["firstPlacementDifference"]
        self.assertEqual(d["kind"], "sequence")

    def test_no_replacement_baseline(self):
        a, b = self.make("one"), self.make("two", column=0)
        rows = inventory([self.root / "absent", a, b])["files"]
        self.assertEqual(rows[0]["status"], "review")
        self.assertTrue(all("firstPlacementDifference" not in r for r in rows))
