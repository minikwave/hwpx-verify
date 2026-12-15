"""Any permitted insertion has to account for every changed byte."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from demo import members, write
from hwpx_verify import compare, Unsupported

KEY = 'Contents/section0.xml'
RUN = '<hp:run charPrIDRef="16"/>'
FILLED = '<hp:run charPrIDRef="16"><hp:t>1,200원</hp:t></hp:run>'


class FirstEntry(unittest.TestCase):
    def check(self, original=RUN, updated=FILLED, **args):
        def fixture(content):
            files = members("MARK")
            body = f'<hp:subList><hp:p>{content}</hp:p></hp:subList>'
            files[KEY] = files[KEY].replace(b'<hp:run><hp:t>MARK</hp:t></hp:run>', body.encode())
            return files
        with TemporaryDirectory() as tmp:
            a, b = (Path(tmp) / n for n in ['a.hwpx', 'b.hwpx'])
            write(a, fixture(original))
            write(b, fixture(updated))
            options = dict(section=0, table=1, row=1, column=2, fill_empty=True, after="1,200원")
            return compare(a, b, **{**options, **args})["status"]

    def test_amount(self):
        self.assertEqual(self.check(), "MATCH")

    def test_style_change(self):
        self.assertEqual(self.check(updated=FILLED.replace('"16"', '"18"')), "DIFFERENT")

    def test_absent_edit(self):
        self.assertEqual(self.check(updated=RUN), "DIFFERENT")

    def test_wrong_amount(self):
        self.assertEqual(self.check(after='1201'), "DIFFERENT")

    def test_no_guessing(self):
        with self.assertRaises(Unsupported):
            self.check(fill_empty=False)

    def test_two_modes(self):
        with self.assertRaises(Unsupported):
            self.check(before="0")

    def test_multiple_runs(self):
        with self.assertRaises(Unsupported):
            self.check(original=RUN + RUN)

    def test_existing_text(self):
        with self.assertRaises(Unsupported):
            self.check(original=FILLED)

    def test_markup(self):
        with self.assertRaises(Unsupported):
            self.check(after="1</hp:t>")

    def test_no_blank_reinterpretation(self):
        with self.assertRaises(Unsupported):
            self.check(original='<hp:run charPrIDRef="16"><hp:t> </hp:t></hp:run>')

    def test_multiple_paragraphs(self):
        with self.assertRaises(Unsupported):
            self.check(original=RUN + '</hp:p><hp:p>')

    def test_no_style_reconstruction(self):
        with self.assertRaises(Unsupported):
            self.check(original='<hp:run/>')
