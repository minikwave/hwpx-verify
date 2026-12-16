"""Discovery must expose coordinates only and cannot authorize an edit."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from demo import members, write
from hwpx_verify import Unsupported, compare, locate, main


SECTION = "Contents/section0.xml"
NUMBER = b'<hp:run><hp:t>1200</hp:t></hp:run>'
BLANK = b'<hp:subList><hp:p><hp:run charPrIDRef="16"/></hp:p></hp:subList>'


class Locate(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "private-name.hwpx"
        self.data = members()

    def make(self, old=None, new=None, count=-1):
        if old:
            self.data[SECTION] = self.data[SECTION].replace(old, new, count)
        write(self.file, self.data)

    def cli(self, *args):
        stream = StringIO()
        with redirect_stdout(stream):
            code = main(["--locate", str(self.file), *args])
        return code, stream.getvalue()

    def test_duplicate_literal_is_not_a_choice(self):
        self.make()
        code, raw = self.cli("--before", "1200")
        result = json.loads(raw)
        self.assertEqual(code, 0)
        self.assertEqual(result["schema"], "hwpx-verify/locations-v1")
        self.assertEqual(result["status"], "LOCATED")
        self.assertFalse(result["submissionAuthorized"])
        self.assertEqual(result["candidates"], [
            dict(section=0, table=1, row=1, column=c, mode="replace") for c in (1, 2)])
        for value in ("private-name", "1200", "Sha256", "example.bin"):
            self.assertNotIn(value, raw)

    def test_filter_preserves_format(self):
        self.make(NUMBER, '<hp:run><hp:t>1,200원</hp:t></hp:run>'.encode(), 1)
        self.assertEqual(locate(self.file, before="1200")["candidates"][0]["column"], 2)
        self.assertEqual(locate(self.file, before="1,200원")["candidates"][0]["column"], 1)
        code, raw = self.cli("--before", "1200원")
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(raw)["status"], "NO_CANDIDATES")

    def test_sections_sorted_numerically(self):
        for i in (10, 2):
            self.data[f"Contents/section{i}.xml"] = self.data[SECTION]
        self.make()
        self.assertEqual([c["section"] for c in locate(self.file)["candidates"]], [0,0,2,2,10,10])
        self.assertEqual(len(locate(self.file, section=10, table=1)["candidates"]), 2)
        with self.assertRaises(Unsupported):
            locate(self.file, section=1)

    def test_nested_table_numbering(self):
        xml = self.data[SECTION]
        nested = xml[xml.index(b"<hp:tbl>"):xml.index(b"</hp:tbl>")+9]
        self.make(NUMBER, nested, 1)
        cells = locate(self.file)["candidates"]
        self.assertEqual([(c["table"], c["column"]) for c in cells], [(1, 2), (2, 1), (2, 2)])
        self.assertEqual(cells[1:], locate(self.file, table=2)["candidates"])

    def test_empty_anchor_can_be_used_in_compare(self):
        self.make(NUMBER, BLANK, 1)
        entry, = locate(self.file, fill_empty=True)["candidates"]
        self.assertEqual(entry.pop("mode"), "fill-empty")
        self.assertEqual(entry["column"], 1)
        changed = self.file.with_name("copy.hwpx")
        self.data[SECTION] = self.data[SECTION].replace(
            BLANK, BLANK.replace(b"/>", b"><hp:t>700</hp:t></hp:run>"))
        write(changed, self.data)
        self.assertEqual(compare(self.file, changed, **entry, fill_empty=True,
                                 after="700")["status"], "MATCH")

    def test_protected(self):
        self.make(b"<hp:tc>", b'<hp:tc protect="1">', 1)
        self.assertEqual([c["column"] for c in locate(self.file)["candidates"]], [2])
        with self.assertRaisesRegex(Unsupported, "protected_cell"):
            compare(self.file, self.file, section=0, table=1, row=1, column=1,
                    before="1200", after="1300")

    def test_duplicate_anchor(self):
        self.make(b'colAddr="1"', b'colAddr="0"')
        self.assertEqual(self.cli()[0], 2)

    def test_missing_anchor(self):
        self.make(b'colAddr="1"', b'other="1"')
        self.assertEqual(self.cli()[0], 2)

    def test_ambiguous_literal_is_not_listed(self):
        self.make(b"1200", b"12</hp:t><hp:t>00")
        self.assertEqual(self.cli()[0], 1)

    def test_no_text_or_path_in_korean(self):
        self.make(b"1200", b"SECRET", 1)
        code, text = self.cli("--ko")
        self.assertEqual(code, 0)
        self.assertIn("1행 2열", text)
        for value in ("SECRET", "private-name", "1200"):
            self.assertNotIn(value, text)

    def test_no_implicit_comparison(self):
        for extra in (["--after", "100"], ["--fill-empty", "--before", "10"],
                      ["candidate.hwpx"], ["--explain"], ["--row", "1"]):
            with self.subTest(extra=extra), redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                self.cli(*extra)

    def test_bad_input_no_path(self):
        code, raw = self.cli()
        self.assertEqual(code, 2)
        self.assertNotIn("private-name", raw)
        self.assertEqual(json.loads(raw)["status"], "UNSUPPORTED")

    def test_invalid_filter(self):
        self.make()
        for kw in (dict(section=-1), dict(table=0), dict(fill_empty=1),
                   dict(before="1,20"), dict(before="0", fill_empty=True)):
            with self.subTest(kw=kw), self.assertRaises(Unsupported):
                locate(self.file, **kw)
