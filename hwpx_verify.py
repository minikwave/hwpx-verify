"""Compare one approved amount edit in two HWPX packages. No file extraction."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import zipfile
import zlib
from xml.parsers import expat
from xml.etree import ElementTree as ET

MAX = 32 * 1024 * 1024
P = "{http://www.hancom.co.kr/hwpml/2011/paragraph}"
SEC = "{http://www.hancom.co.kr/hwpml/2011/section}sec"
AMOUNT = re.compile(r"(?:0|[1-9][0-9]{0,17}|[1-9][0-9]{0,2}(?:,[0-9]{3}){1,5})원?")


class Unsupported(Exception):
    pass


def require(test, code):
    if not test:
        raise Unsupported(code)


def parse(data):
    require(len(data) <= MAX // 4, "xml_limit")
    data.decode("utf-8")
    require(b"\0" not in data and not re.search(br"<!\s*(?:DOCTYPE|ENTITY)", data, re.I), "unsafe_xml")
    decl = re.match(br"(?:\xef\xbb\xbf)?<\?xml\s+[^?]*encoding\s*=\s*['\"]([^'\"]+)", data)
    require(not decl or decl[1].lower() == b"utf-8", "encoding")
    parser = expat.ParserCreate(namespace_separator=" ")
    stack, spans = [], []

    def start(name, attrs):
        require(len(stack) < 120 and len(spans) < 120000, "xml_limit")
        stack.append(len(spans))
        spans.append([parser.CurrentByteIndex, None])

    def end(name):
        spans[stack.pop()][1] = parser.CurrentByteIndex

    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.Parse(data, True)
    root = ET.fromstring(data)
    return root, dict(zip(root.iter(), spans, strict=True))


def unpack(path):
    with Path(path).open("rb") as f:
        raw = f.read(MAX + 1)
    require(len(raw) <= MAX, "archive_limit")
    with zipfile.ZipFile(io.BytesIO(raw)) as package:
        infos = package.infolist()
        require(0 < len(infos) <= 512, "entry_count")
        require(infos[0].filename == "mimetype" and infos[0].compress_type == 0, "mimetype")
        seen, entries, total = set(), {}, 0
        for info in infos:
            name = info.filename
            require(name == info.orig_filename and "\\" not in name and ":" not in name
                    and all(part not in ("", ".", "..") for part in name.split("/")), "member_path")
            key = name.casefold()
            require(key not in seen, "duplicate")
            seen.add(key)
            require(not info.flag_bits & 1 and info.compress_type in (0, 8)
                    and (info.external_attr >> 28) in (0, 8), "member_format")
            require("signature" not in key and not key.startswith(("scripts/", "macros/"))
                    and not key.endswith((".js", ".vbs", ".exe", ".dll", ".bat")), "unsupported_content")
            total += info.file_size
            require(total <= 2 * MAX and info.file_size <= MAX // 2, "expanded_limit")
            data = package.read(info)
            require(len(data) == info.file_size, "member_length")
            if key.endswith((".xml", ".hpf", ".rdf")):
                root, _ = parse(data)
                require(not any(e.tag.rsplit("}", 1)[-1].lower() in
                                ("signature", "encryption-data", "encrypteddata", "script")
                                for e in root.iter()), "unsupported_content")
            entries[name] = data
    require(entries.get("mimetype") == b"application/hwp+zip" and
            {"Contents/content.hpf", "Contents/header.xml", "Contents/section0.xml"} <= entries.keys(),
            "hwpx_structure")
    return entries, hashlib.sha256(raw).hexdigest()


def first_entry(section, cell, spans, after):
    """Permit only a literal amount in a single self-closing paragraph run."""
    paragraphs = cell.findall(P + "subList/" + P + "p")
    runs = list(cell.iter(P + "run"))
    require(len(paragraphs) == 1 and len(runs) == 1 and runs[0] in paragraphs[0]
            and len(cell.findall(P + "subList")) == 1
            and not list(cell.iter(P + "t")) and not list(cell.iter(P + "tbl"))
            and not "".join(cell.itertext()).strip()
            and cell.get("protect", "0") == "0", "not_simple_blank")
    run = runs[0]
    start, end = spans[run]
    raw = section[start:end]
    require(not len(run) and re.fullmatch(rb'<hp:run charPrIDRef="[0-9]+"/>', raw),
            "not_simple_blank")
    return (section[:end-2] + b"><hp:t>" + after.encode() +
            b"</hp:t></hp:run>" + section[end:])


def find_cell(root, table, row, column):
    require(root.tag == SEC, "section")
    tables = list(root.iter(P + "tbl"))
    require(table <= len(tables), "table")
    target = tables[table - 1]
    matches = []
    for tr in target.findall(P + "tr"):
        for cell in tr.findall(P + "tc"):
            addresses = cell.findall(P + "cellAddr")
            require(len(addresses) == 1, "cell_address")
            addr = addresses[0]
            if (addr.get("rowAddr"), addr.get("colAddr")) == (str(row - 1), str(column - 1)):
                matches.append(cell)
    require(len(matches) == 1, "cell_address")
    return matches[0]


def approved_edit(section, table, row, column, before, after, fill_empty=False):
    root, spans = parse(section)
    cell = find_cell(root, table, row, column)
    if fill_empty:
        return first_entry(section, cell, spans, after)
    texts = list(cell.iter(P + "t"))
    require(len(texts) == 1 and not list(texts[0]) and not list(cell.iter(P + "tbl")), "complex_cell")
    node = texts[0]
    require(node.text == before, "before_mismatch")
    start, end = spans[node]
    literal = before.encode()
    pos = end - len(literal)
    require(pos > start and section[pos-1:end] == b">" + literal
            and b"<" not in section[start+1:pos], "complex_text")
    return section[:pos] + after.encode() + section[end:]


def part_group(name):
    if name.startswith("Preview/"):
        return "preview"
    if name.startswith("BinData/"):
        return "embeddedAssets"
    if name == "Contents/header.xml":
        return "documentHeader"
    if name == "Contents/content.hpf":
        return "packageManifest"
    if name == "version.xml":
        return "writerVersion"
    if re.fullmatch(r"Contents/section[0-9]+\.xml", name):
        return "section"
    return "other"


def diagnostics(old, new, name, expected, table, row, column, after):
    """Compare against the intended package without weakening the exact check."""
    changed = {}
    for key in sorted(old.keys() | new.keys()):
        intended = expected if key == name else old.get(key)
        if new.get(key) != intended:
            group = part_group(key)
            changed[group] = changed.get(group, 0) + 1
    detail = {"targetLiteral": "UNAVAILABLE", "additionalChangedParts": changed,
              "targetSectionTextSequenceChanged": None}
    if name not in new:
        return detail
    try:
        root, _ = parse(new[name])
        cell = find_cell(root, table, row, column)
    except Unsupported:
        return detail
    texts = list(cell.iter(P + "t"))
    if len(texts) == 1 and not list(texts[0]) and not list(cell.iter(P + "tbl")):
        detail["targetLiteral"] = "EXPECTED" if texts[0].text == after else "OTHER"
    # Compare ordered text nodes only. Matching text cannot establish layout or style.
    intended, _ = parse(expected)
    detail["targetSectionTextSequenceChanged"] = (
        [n.text for n in intended.iter(P + "t")] != [n.text for n in root.iter(P + "t")])
    return detail


def compare(original, candidate, *, section, table, row, column, before=None, after,
            fill_empty=False, explain=False):
    require(all(type(v) is int and 0 < v <= 100000 for v in (table, row, column))
            and type(section) is int and 0 <= section <= 9999, "address")
    require(type(fill_empty) is bool and isinstance(after, str) and AMOUNT.fullmatch(after),
            "amount")
    if fill_empty:
        require(before is None, "amount")
    else:
        require(isinstance(before, str) and AMOUNT.fullmatch(before) and before != after, "amount")
    old, original_sha = unpack(original)
    new, candidate_sha = unpack(candidate)
    name = f"Contents/section{section}.xml"
    require(name in old, "section")
    expected = approved_edit(old[name], table, row, column, before, after, fill_empty)
    issues = []
    if old.keys() != new.keys():
        issues.append("member_set")
    if new.get(name) != expected:
        issues.append("section_diff")
    if any(old[k] != new[k] for k in old.keys() & new.keys() if k != name):
        issues.append("other_member_diff")
    result = {"status": "DIFFERENT" if issues else "MATCH", "issues": issues,
              "members": len(old), "originalSha256": original_sha, "candidateSha256": candidate_sha}
    if explain:
        result["review"] = diagnostics(old, new, name, expected, table, row, column, after)
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("original")
    ap.add_argument("candidate")
    ap.add_argument("--section", type=int, default=0, help="section file number, starts at 0")
    for field in ("table", "row", "column"):
        ap.add_argument("--" + field, type=int, required=True, help="1-based")
    source = ap.add_mutually_exclusive_group(required=True)
    source.add_argument("--before")
    source.add_argument("--fill-empty", action="store_true",
                        help="require a simple empty cell, never replace a value")
    ap.add_argument("--after", required=True)
    ap.add_argument("--explain", action="store_true",
                    help="show the target literal check and counts of additional changed parts")
    try:
        report = compare(**vars(ap.parse_args()))
    except Unsupported as error:
        report = {"status": "UNSUPPORTED", "issues": [str(error)]}
    except (OSError, ValueError, LookupError, RuntimeError, zipfile.BadZipFile,
            zlib.error, EOFError, ET.ParseError, expat.ExpatError):
        report = {"status": "UNSUPPORTED", "issues": ["invalid_input"]}
    print(json.dumps({"schema": "hwpx-verify/v1", **report, "visualReviewRequired": True,
                      "submissionAuthorized": False}, separators=(",", ":")))
    return {"MATCH": 0, "DIFFERENT": 1, "UNSUPPORTED": 2}[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
