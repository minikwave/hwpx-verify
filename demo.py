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


def placement(column):
    """Same picture and grid, different anchoring cell. All bytes are synthetic."""
    picture = '<p:pic><p:img binaryItemIDRef="image"/></p:pic>'
    cells = "".join(f'<p:tc><p:cellAddr rowAddr="0" colAddr="{i}"/>'
                    f'<p:cellSpan rowSpan="1" colSpan="{span}"/>'
                    f'{picture if column == i else ""}</p:tc>'
                    for i, span in [(0, 1), (1, 2)])
    section = ('<s:sec xmlns:s="http://www.hancom.co.kr/hwpml/2011/section" '
               'xmlns:p="http://www.hancom.co.kr/hwpml/2011/paragraph">'
               f'<p:tbl rowCnt="1" colCnt="3"><p:tr>{cells}</p:tr></p:tbl></s:sec>')
    return {"mimetype": b"application/hwp+zip",
            "Contents/content.hpf": b'<package><item id="image" href="BinData/p.bmp"/></package>',
            "Contents/header.xml": b"<header/>", "Contents/section0.xml": section.encode(),
            "BinData/p.bmp": b"synthetic-asset"}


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
    write(folder / "left.hwpx", placement(0))
    write(folder / "right.hwpx", placement(1))
