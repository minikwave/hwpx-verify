"""Produce minimal synthetic ZIP fixtures, not submission documents."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED
import argparse


def members(value="1200"):
    xml = f"""<hs:sec xmlns:hs="http://www.hancom.co.kr/hwpml/2011/section"
        xmlns:hp="http://www.hancom.co.kr/hwpml/2011/paragraph">
      <hp:tbl><hp:tr>
        <hp:tc><hp:run><hp:t>1200</hp:t></hp:run><hp:cellAddr rowAddr="0" colAddr="0"/>
          <hp:cellSpan rowSpan="2" colSpan="1"/></hp:tc>
        <hp:tc><hp:run><hp:t>{value}</hp:t></hp:run><hp:cellAddr rowAddr="0" colAddr="1"/></hp:tc>
      </hp:tr></hp:tbl></hs:sec>"""
    return {"mimetype": b"application/hwp+zip", "Contents/content.hpf": b"<package/>",
            "Contents/header.xml": b"<header/>", "Contents/section0.xml": xml.encode(),
            "BinData/example.bin": b"synthetic-asset"}


def write(path, parts):
    with ZipFile(path, "x") as z:
        for key, data in parts.items():
            z.writestr(key, data, compress_type=ZIP_STORED if key == "mimetype" else ZIP_DEFLATED)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    folder = parser.parse_args().directory
    folder.mkdir()
    write(folder / "before.hwpx", members())
    write(folder / "after.hwpx", members("1400"))
    write(folder / "unapproved.hwpx", {**members("1400"), "BinData/example.bin": b"replaced"})
