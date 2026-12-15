"""Explanations help with triage. They never authorize a relaxed match."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from demo import write, members
from hwpx_verify import compare

SEC = "Contents/section0.xml"


class Explain(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.a = Path(folder.name) / 'a.hwpx'
        self.b = self.a.with_name('b.hwpx')
        write(self.a, members())
        self.d = members("1400")

    def review(self, status):
        write(self.b, self.d)
        options = dict(table=1, row=1, column=2, section=0, before="1200", after="1400")
        baseline = compare(self.a, self.b, **options)
        result = compare(self.a, self.b, explain=True, **options)
        detail = result.pop("review")
        self.assertEqual(result, baseline)
        self.assertEqual(result["status"], status)
        return detail

    def test_exact(self):
        info = self.review("MATCH")
        self.assertEqual(info["targetLiteral"], "EXPECTED")
        self.assertFalse(info["targetSectionTextSequenceChanged"])
        self.assertEqual(info["additionalChangedParts"], {})

    def test_rewrite(self):
        self.d[SEC] = self.d[SEC].replace(b'rowSpan="2"', b'rowSpan="1"')
        info = self.review('DIFFERENT')
        self.assertEqual(info["targetLiteral"], "EXPECTED")
        self.assertFalse(info["targetSectionTextSequenceChanged"])
        self.assertEqual(info["additionalChangedParts"], {"section": 1})

    def test_wrong_target(self):
        self.d = members("1555")
        info = self.review('DIFFERENT')
        self.assertEqual(info["targetLiteral"], "OTHER")
        self.assertTrue(info["targetSectionTextSequenceChanged"])

    def test_other_text(self):
        self.d[SEC] = self.d[SEC].replace(b'1200', b'9000')
        info = self.review('DIFFERENT')
        self.assertEqual(info["targetLiteral"], "EXPECTED")
        self.assertTrue(info["targetSectionTextSequenceChanged"])

    def test_ambiguous_cell(self):
        self.d[SEC] = self.d[SEC].replace(b'colAddr="0"', b'colAddr="1"')
        info = self.review('DIFFERENT')
        self.assertEqual(info["targetLiteral"], "UNAVAILABLE")
        self.assertIsNone(info["targetSectionTextSequenceChanged"])

    def test_split(self):
        self.d[SEC] = self.d[SEC].replace(b'1400', b'14</hp:t><hp:t>00')
        self.assertEqual(self.review('DIFFERENT')["targetLiteral"], "UNAVAILABLE")

    def test_assets_are_not_ignored(self):
        del self.d['BinData/example.bin']
        self.d['BinData/private-name.png'] = b'private-text'
        self.d['Preview/PrvImage.png'] = b'new'
        self.d['Contents/content.hpf'] = b'<package>updated</package>'
        self.d['Contents/header.xml'] = b'<header>updated</header>'
        info = self.review('DIFFERENT')
        self.assertNotIn('private', json.dumps(info))
        self.assertEqual(info['additionalChangedParts'], dict(embeddedAssets=2, preview=1,
                         packageManifest=1, documentHeader=1))

    def test_command(self):
        self.d['version.xml'] = b'<version/>'
        write(self.b, self.d)
        result = subprocess.run([sys.executable, "-B", str(Path(__file__).with_name("hwpx_verify.py")),
            str(self.a), str(self.b), "--table", "1", "--row", "1", "--column", "2",
            "--before", "1200", "--after", "1400", "--explain"], capture_output=True)
        self.assertEqual(result.returncode, 1)
        data = json.loads(result.stdout)
        self.assertFalse(data["submissionAuthorized"])
        self.assertTrue(data['visualReviewRequired'])
        self.assertEqual(data["review"]["additionalChangedParts"], {"writerVersion": 1})
