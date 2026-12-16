import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from demo import members, write
from hwpx_verify import compare, review_html


class Map(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.path = Path(t.name)
        self.orig, self.copy = self.path / 'before.hwpx', self.path / 'after.hwpx'
        self.part = 'Contents/section0.xml'
        write(self.orig, members())
        self.parts = members('1400')

    def run_map(self):
        write(self.copy, self.parts)
        options = dict(table=1, row=1, column=2, section=0, before="1200", after="1400")
        report = compare(self.orig, self.copy, **options, explain=True)
        self.assertEqual({k:v for k,v in report.items() if k!='review'},
                         compare(self.orig, self.copy, **options))
        self.page = review_html(report)
        return report['review']['map']

    def test_target(self):
        info = self.run_map()
        self.assertEqual(info["target"], dict(section=0,table=1,row=1,column=2))
        self.assertEqual(info["areas"], [])
        self.assertIn("지정한 변경과 일치", self.page)

    def test_hidden_text_and_span(self):
        self.parts[self.part] = self.parts[self.part].replace(b"1200",b"OTHER_PRIVATE").replace(
            b'rowSpan="2"', b'rowSpan="1"')
        self.parts["BinData/PRIVATE.png"] = b"PERSONAL"
        info = self.run_map()
        self.assertEqual(info["areas"], [dict(section=0,table=1,row=1,column=1,changes=["layout","text"])])
        self.assertIn('내장 자료',self.page)
        for raw in ["PRIVATE", "PERSONAL", "1200", "1400", "<script"]:
            self.assertNotIn(raw,self.page+json.dumps(info))

    def test_resave(self):
        self.parts[self.part] += b"\n"
        self.parts["Contents/content.hpf"] = b"<package>edited</package>"
        self.parts["Preview/p.png"] = b"changed"
        info = self.run_map()
        self.assertEqual(info["areas"],[])
        self.assertEqual({p["group"]:p["changes"] for p in info["parts"]},
                         {"section":["serialization"], "packageManifest":["xmlContent"], "preview":["added"]})
        self.assertIn("추가 확인 필요",self.page)

    def test_ambiguous(self):
        self.parts[self.part] = self.parts[self.part].replace(b'colAddr="0"',b'colAddr="1"')
        self.assertTrue(self.run_map()["incomplete"])
        self.assertIn("일부 위치",self.page)

    def test_new_path(self):
        self.parts["version.xml"]=b'<v/>'
        self.run_map()
        report=self.path/'map.html'
        def call(dest):
            return subprocess.run([sys.executable, str(Path(__file__).with_name("hwpx_verify.py")),
                str(self.orig),str(self.copy),"--table","1","--row","1","--column","2",
                "--before","1200","--after","1400","--html",str(dest)],capture_output=True)
        first=call(report)
        self.assertEqual(first.returncode,1)
        self.assertFalse(json.loads(first.stdout)["submissionAuthorized"])
        self.assertEqual(report.read_text(encoding="utf-8"),self.page)
        self.assertEqual(call(report).returncode,2)
        content=self.orig.read_bytes()
        self.assertEqual(call(self.orig).returncode,2)
        self.assertEqual(self.orig.read_bytes(),content)
