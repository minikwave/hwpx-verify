"""Read-only batch inventory. A shape or grid match is never permission to submit."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import zipfile
import zlib
from xml.etree.ElementTree import ParseError
from xml.parsers.expat import ExpatError

from hwpx_verify import P, SEC, Unsupported, parse, require, unpack

SHAPES = ("rect", "ellipse", "line", "polygon", "curve", "arc", "container", "textart")
SCHEMA = "hwpx.inventory/v1"


def fingerprint(rows):
    return sha256(json.dumps(rows, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def number(item, key):
    value = item.get(key, "") if item is not None else ""
    require(re.fullmatch(r"[0-9]{1,5}", value), "grid")
    return int(value)


# Only structural coordinates leave the checker. Child attributes stay inside the digest.
LAYOUT = {
    "offset": ("x", "y"), "curSz": ("width", "height"),
    "sz": ("width", "height", "widthRelTo", "heightRelTo"),
    "pos": ("treatAsChar", "vertRelTo", "horzRelTo", "vertAlign", "horzAlign",
            "vertOffset", "horzOffset", "flowWithText", "allowOverlap"),
    "rotationInfo": ("angle", "centerX", "centerY"), "flip": ("horizontal", "vertical"),
}


def placements(root, section, addresses):
    # Addresses are known only after validating every grid. Keep the entire nested path.
    stack = [(root, [])]
    while stack:
        node, path = stack.pop()
        if node in addresses:
            path = [*path, addresses[node]]
        if node.tag.startswith(P) and node.tag[len(P):] in (*SHAPES, "pic"):
            geom = [[child.tag[len(P):], *(child.get(k) for k in LAYOUT[child.tag[len(P):]])]
                    for child in node if child.tag.startswith(P) and child.tag[len(P):] in LAYOUT]
            yield [section, path, node.tag[len(P):], geom]
        stack.extend((child, path) for child in reversed(node))


def first_difference(before, after):
    for i in range(max(len(before), len(after))):
        left = before[i] if i < len(before) else None
        right = after[i] if i < len(after) else None
        if left == right:
            continue
        if left is None or right is None or left[2] != right[2]:
            kind = "sequence"
        elif left[:2] != right[:2]:
            kind = "anchor"
        else:
            kind = "geometry"
        return dict(ordinal=i+1, kind=kind, before=left[:3] if left else None,
                    after=right[:3] if right else None)


def inspect_parts(parts, archive_hash, *, locations=None):
    found = []
    manifest, _ = parse(parts["Contents/content.hpf"])
    images = {}
    media = []
    for item in manifest.iter():
        href = item.get("href", "")
        if item.tag.rsplit("}", 1)[-1] != "item" or not href.startswith("BinData/"):
            continue
        key = item.get("id")
        require(key and key not in images and parts.get(href), "image_entry")
        images[key] = href
        media.append([key, href, sha256(parts[href]).hexdigest()])
    require({p for p in parts if p.startswith("BinData/")} == set(images.values()), "image_entry")
    sections = sorted(n for n in parts if re.fullmatch(r"Contents/section[0-9]+\.xml", n))
    require(sections and set(sections) == {f"Contents/section{i}.xml" for i in range(len(sections))}, "section")
    grid, refs, drawings = [], [], []
    tables = cells = merges = pictures = shapes = budget = 0
    for name in sections:
        root, _ = parse(parts[name])
        require(root.tag == SEC, "section")
        addresses = {}
        for node in root.iter():
            ref = node.get("binaryItemIDRef")
            if ref is not None:
                require(ref in images, "image_reference")
                refs.append([name, ref])
            if node.tag == P + "pic":
                pictures += 1
            if node.tag.startswith(P) and node.tag[len(P):] in SHAPES:
                shapes += 1
            if node.tag == P + "pic" or (node.tag.startswith(P) and node.tag[len(P):] in SHAPES):
                drawings.append([name, node.tag[len(P):], node.get("id", "")])
        for index, table in enumerate(root.iter(P + "tbl"), 1):
            height, width = number(table, "rowCnt"), number(table, "colCnt")
            budget += height * width
            require(0 < height * width <= 100000 and budget <= 500000 and index <= 500, "grid")
            tables += 1
            grid.append([name, index, height, width])
            occupied = set()
            for row in table.findall(P + "tr"):
                for cell in row.findall(P + "tc"):
                    addr = cell.findall(P + "cellAddr")
                    span = cell.findall(P + "cellSpan")
                    require(len(addr) == len(span) == 1, "grid")
                    y, x = number(addr[0], "rowAddr"), number(addr[0], "colAddr")
                    h, w = number(span[0], "rowSpan"), number(span[0], "colSpan")
                    require(h and w and y + h <= height and x + w <= width, "grid")
                    for j in range(y, y + h):
                        for i in range(x, x + w):
                            slot = j * width + i
                            require(slot not in occupied, "grid")
                            occupied.add(slot)
                    addresses[cell] = [index, y+1, x+1]
                    cells += 1
                    merges += int(h * w > 1)
                    grid.append([y, x, h, w])
            require(len(occupied) == height * width, "grid")
        section = int(name[len("Contents/section"):-4])
        found.extend(placements(root, section, addresses))
    if locations is not None:
        locations.extend(found)
    return dict(status="inspected", sha256=archive_hash, sections=len(sections), tables=tables,
                cells=cells, merges=merges, pictures=pictures, shapes=shapes, assets=len(images),
                references=len(refs), gridSha256=fingerprint(grid),
                mediaSha256=fingerprint([media, refs, drawings]), placementSha256=fingerprint(found))


def inventory(paths):
    rows, baseline = [], None
    for index, path in enumerate(paths, 1):
        try:
            locations = []
            item = inspect_parts(*unpack(path), locations=locations)
            if index == 1:
                baseline = locations
            elif baseline is not None:
                difference = first_difference(baseline, locations)
                if difference:
                    item["firstPlacementDifference"] = difference
        except (OSError, Unsupported, ValueError, KeyError, zipfile.BadZipFile, ExpatError,
                ParseError, zlib.error, RuntimeError, EOFError, OverflowError, NotImplementedError) as exc:
            code = str(exc)
            item = dict(status="review", reason=code if code in (
                "grid", "image_entry", "image_reference", "section") else "unsupported")
        rows.append(dict(index=index, **item))
    return dict(schema=SCHEMA, files=rows, submissionAuthorized=False)


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("files", nargs="+", type=Path)
    cli.add_argument("--out", type=Path)
    args = cli.parse_args(argv)
    if len(args.files) > 30:
        cli.error("Use up to 30 files per batch")
    result = inventory(args.files)
    data = json.dumps(result, indent=2) + "\n"
    if args.out:
        with args.out.open("x", encoding="utf8", newline="\n") as report:
            report.write(data)
    else:
        print(data, end="")
    return int(any(row["status"] != "inspected" for row in result["files"]))


if __name__ == "__main__":
    raise SystemExit(main())
