import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import warnings
from demo import write, members
from hwpx_verify import compare, Unsupported

KEY = "Contents/section0.xml"


class Change(unittest.TestCase):
    def setUp(self):
        self.d = TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.a = Path(self.d.name) / "a.hwpx"
        self.b = self.a.with_name("b.hwpx")
        write(self.a, members())
        self.new = members("1400")

    def result(self, **args):
        write(self.b, self.new)
        return compare(self.a, self.b, **dict(dict(section=0, table=1, row=1, column=2,
                                                     before="1200", after="1400"), **args))

    def test_allowed(self):
        self.assertEqual(self.result()["status"], "MATCH")

    def test_wrong_cell_same_amount(self):
        self.assertEqual(self.result(column=1)["status"], "DIFFERENT")

    def test_missing_cell(self):
        with self.assertRaises(Unsupported):
            self.result(row=10)

    def test_wrong_original(self):
        with self.assertRaises(Unsupported):
            self.result(before="1300")

    def test_unchanged(self):
        self.new = members()
        self.assertEqual(self.result()["status"], "DIFFERENT")

    def test_two_values(self):
        self.new[KEY] = self.new[KEY].replace(b"1200", b"1400")
        self.assertEqual(self.result()["status"], "DIFFERENT")

    def test_merged_span(self):
        self.new[KEY] = self.new[KEY].replace(b'rowSpan="2"', b'rowSpan="1"')
        self.assertEqual(self.result()["issues"], ["section_diff"])

    def test_other_file(self):
        self.new["BinData/example.bin"] = b"new"
        self.assertEqual(self.result()["issues"], ["other_member_diff"])

    def test_missing_file(self):
        del self.new["BinData/example.bin"]
        self.assertEqual(self.result()["issues"], ["member_set"])

    def test_added_file(self):
        self.new["image.png"] = b"new"
        self.assertEqual(self.result()["issues"], ["member_set"])

    def test_non_numeric(self):
        with self.assertRaises(Unsupported):
            self.result(after="14,00")

    def test_extra_signed_file(self):
        self.new["META-INF/signatures.xml"] = b"<signatures/>"
        with self.assertRaises(Unsupported):
            self.result()

    def test_bad_path(self):
        self.new["../invalid"] = b"bad"
        with self.assertRaises(Unsupported):
            self.result()

    def test_dtd(self):
        self.new[KEY] = b"<!DOCTYPE sec>" + self.new[KEY]
        with self.assertRaises(Unsupported):
            self.result()

    def test_duplicate(self):
        with warnings.catch_warnings(), ZipFile(self.a, "a") as z:
            warnings.simplefilter("ignore", UserWarning)
            z.writestr(KEY, b"ignored")
        with self.assertRaises(Unsupported):
            self.result()

    def test_unicode_currency(self):
        self.new = members("1,400원")
        self.assertEqual(self.result(after="1,400원")["status"], "MATCH")

    def test_changed_style(self):
        self.new["Contents/header.xml"] = b'<header size="12"/>'
        self.assertEqual(self.result()["status"], "DIFFERENT")


if __name__ == "__main__":
    unittest.main()
