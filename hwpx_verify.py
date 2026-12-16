"""Compare one approved amount edit in two HWPX packages. No file extraction."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import zipfile
import zlib
from xml.parsers import expat
from xml.etree import ElementTree as ET

MAX = 32 * 1024 * 1024
P = "{http://www.hancom.co.kr/hwpml/2011/paragraph}"
SEC = "{http://www.hancom.co.kr/hwpml/2011/section}sec"
AMOUNT = re.compile(r"(?:0|[1-9][0-9]{0,17}|[1-9][0-9]{0,2}(?:,[0-9]{3}){1,5})원?")
__version__ = "0.6.0"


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


def blank_end(section, cell, spans):
    """Locate a simple first entry without constructing a copy of the section."""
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
    return end


def first_entry(section, cell, spans, after):
    end = blank_end(section, cell, spans)
    return (section[:end-2] + b"><hp:t>" + after.encode() +
            b"</hp:t></hp:run>" + section[end:])


def table_cells(target):
    """Index logical anchors, excluding descendants of nested tables."""
    cells = {}
    for tr in target.findall(P + "tr"):
        for cell in tr.findall(P + "tc"):
            addresses = cell.findall(P + "cellAddr")
            require(len(addresses) == 1, "cell_address")
            addr = addresses[0]
            coords = (addr.get("rowAddr", ""), addr.get("colAddr", ""))
            require(all(re.fullmatch(r"0|[1-9][0-9]{0,4}", n) for n in coords), "cell_address")
            anchor = (int(coords[0])+1, int(coords[1])+1)
            require(anchor not in cells, "cell_address")
            cells[anchor] = cell
    return cells


def find_cell(root, table, row, column):
    require(root.tag == SEC, "section")
    tables = list(root.iter(P + "tbl"))
    require(1 <= table <= len(tables), "table")
    cells = table_cells(tables[table - 1])
    require((row, column) in cells, "cell_address")
    return cells[row, column]


def amount_span(section, cell, spans):
    require(cell.get("protect", "0") == "0", "protected_cell")
    texts = list(cell.iter(P + "t"))
    require(len(texts) == 1 and not list(texts[0]) and not list(cell.iter(P + "tbl")), "complex_cell")
    node = texts[0]
    require(AMOUNT.fullmatch(node.text or ""), "before_mismatch")
    start, end = spans[node]
    literal = node.text.encode()
    pos = end - len(literal)
    require(pos > start and section[pos-1:end] == b">" + literal
            and b"<" not in section[start+1:pos], "complex_text")
    return pos, end, node.text


def approved_edit(section, table, row, column, before, after, fill_empty=False):
    root, spans = parse(section)
    cell = find_cell(root, table, row, column)
    if fill_empty:
        return first_entry(section, cell, spans, after)
    pos, end, amount = amount_span(section, cell, spans)
    require(amount == before, "before_mismatch")
    return section[:pos] + after.encode() + section[end:]


def locate(original, *, section=None, table=None, before=None, fill_empty=False):
    """Return coordinates and edit modes only. No document values or identifiers."""
    require(section is None or (type(section) is int and 0 <= section <= 9999), "address")
    require(table is None or (type(table) is int and 1 <= table <= 100000), "address")
    require(type(fill_empty) is bool and (before is None or
            (not fill_empty and isinstance(before, str) and AMOUNT.fullmatch(before))), "amount")
    parts, _ = unpack(original)
    sections = {int(m[1]): data for key, data in parts.items()
                if (m := re.fullmatch(r"Contents/section(0|[1-9][0-9]{0,3})\.xml", key))}
    require(section is None or section in sections, "section")
    found = []
    for index, data in sorted(sections.items()):
        if section is not None and index != section:
            continue
        root, spans = parse(data)
        require(root.tag == SEC, "section")
        for number, target in enumerate(root.iter(P + "tbl"), 1):
            if table is not None and number != table:
                continue
            for (row, column), cell in sorted(table_cells(target).items()):
                try:
                    if next(cell.iter(P + "t"), None) is None:
                        if before is not None:
                            continue
                        blank_end(data, cell, spans)
                        mode = "fill-empty"
                    else:
                        if fill_empty:
                            continue
                        _, _, value = amount_span(data, cell, spans)
                        if before is not None and before != value:
                            continue
                        mode = "replace"
                except Unsupported:
                    continue
                found.append(dict(section=index, table=number, row=row, column=column, mode=mode))
    return {"status": "LOCATED" if found else "NO_CANDIDATES", "candidates": found}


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


# Structural evidence is advisory. No value, part name or raw XML reaches the map.
def delta(a, b):
    kinds = set()
    left, right = list(a.iter()), list(b.iter())
    if len(left) != len(right):
        kinds.add("structure")
    if [e.text for e in left if e.tag == P + "t"] != [e.text for e in right if e.tag == P + "t"]:
        kinds.add("text")
    for x, y in zip(left, right):
        if x.tag != y.tag:
            kinds.add("structure")
            continue
        if x.text != y.text or x.tail != y.tail:
            kinds.add("text" if x.tag == P + "t" else "xmlContent")
        if x.attrib != y.attrib:
            tag = x.tag.rsplit("}", 1)[-1]
            if tag in ("cellAddr", "cellSpan", "cellSz", "cellMargin", "lineseg", "pos", "sz"):
                kinds.add("layout")
            elif tag in ("p", "run", "tc", "tbl"):
                kinds.add("paragraphOrStyle")
            else:
                kinds.add("attributes")
    return sorted(kinds)


def change_map(old, new, target, expected, table, row, column):
    origin = int(re.search(r"[0-9]+", target)[0])
    point = dict(section=origin, table=table, row=row, column=column)
    result = dict(schema="hwpx-verify/map-v1", target=point, areas=[], parts=[], incomplete=False)
    budget = 240000
    for key in sorted(old.keys() | new.keys()):
        a, b = (expected if key == target else old.get(key)), new.get(key)
        if a == b:
            continue
        group = part_group(key)
        part = dict(group=group, changes=[])
        result["parts"].append(part)
        if a is None or b is None:
            part["changes"] = ["added" if a is None else "removed"]
            if group == "section":
                result["incomplete"] = True
            continue
        if not key.lower().endswith((".xml", ".hpf", ".rdf")):
            part["changes"] = ["bytes"]
            continue
        left, right = parse(a)[0], parse(b)[0]
        part["changes"] = delta(left, right) or ["serialization"]
        if group != "section":
            continue
        n = re.search(r"[0-9]+", key)[0]
        if len(n) > 4 or str(int(n)) != n or left.tag != SEC or right.tag != SEC:
            result["incomplete"] = True
            continue
        section = part["section"] = int(n)
        tables = [list(root.iter(P + "tbl")) for root in (left, right)]
        if len(tables[0]) != len(tables[1]):
            result["incomplete"] = True
            continue  # positional pairing is ambiguous after insertions
        for number, (one, two) in enumerate(zip(*tables), 1):
            try:
                first, second = table_cells(one), table_cells(two)
            except Unsupported:
                result["incomplete"] = True
                continue
            for r, c in sorted(first.keys() | second.keys()):
                x, y = first.get((r, c)), second.get((r, c))
                if x is None or y is None:
                    kinds = ["added" if x is None else "removed"]
                else:
                    budget -= sum(1 for _ in x.iter()) + sum(1 for _ in y.iter())
                    if budget < 0:
                        result["incomplete"] = True
                        break
                    kinds = delta(x, y)
                if not kinds:
                    continue
                if len(result["areas"]) >= 120:
                    result["incomplete"] = True
                    break
                result["areas"].append(dict(section=section, table=number, row=r,
                                            column=c, changes=kinds))
            if budget < 0 or len(result["areas"]) >= 120:
                result["incomplete"] = True
                break
    return result


def review_html(report):
    """Static, offline, schematic table locations. Only fixed labels and integers."""
    from html import escape
    review = report["review"]
    info = review["map"]
    labels = {"text":"텍스트", "structure":"요소 구성", "layout":"크기·위치·병합",
              "paragraphOrStyle":"문단·글자·표 속성", "xmlContent":"기타 XML 내용·공백",
              "attributes":"기타 속성", "serialization":"XML 표현 차이", "bytes":"파일 내용",
              "added":"추가", "removed":"삭제", "documentHeader":"서식 정의", "section":"본문",
              "embeddedAssets":"이미지 등 내장 자료", "writerVersion":"작성 프로그램",
              "packageManifest":"문서 정보·목록", "preview":"미리보기", "other":"기타 항목"}
    def label(key):
        return escape(labels.get(key, "기타"))
    def causes(entry):
        return ", ".join(label(k) for k in entry["changes"])
    def addr(a):
        return f'구역 {a["section"]:d} · 표 {a["table"]:d} · {a["row"]:d}행 {a["column"]:d}열'
    title = "지정한 변경과 일치" if report["status"] == "MATCH" else "추가 확인 필요"
    literal = {"EXPECTED":"요청 금액 일치", "OTHER":"금액 다름", "UNAVAILABLE":"판독 불가"}
    out = ["""<!doctype html><html lang="ko"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>HWPX 변경 지도</title><style>
body{font:16px/1.6 system-ui,sans-serif;color:#1e3137;background:#f6f7f6;margin:4vw auto;max-width:850px;padding:16px}
section{background:white;border:1px solid #d5dedb;border-radius:12px;padding:14px;margin:18px 0;overflow:auto}
table{border-collapse:collapse}th,td{border:1px solid #c6cdcd;padding:7px;text-align:center}
td{background:#f2f4f3;min-width:3em}.target{background:#ccebf1}.diff{background:#ffe1bc}
h1,h2{line-height:1.3}small{color:#426066}</style>
<main><small>HWPX VERIFY · 변경 지도</small>""",
           f'<h1>{title}</h1><p>{addr(info["target"])} · {literal[review["targetLiteral"]]}</p>',
           '<p>요청대로 수정한 예상본과 비교했습니다. 파란색은 대상, 주황색은 예상과 다른 곳입니다. '
           '행과 열은 관련 좌표만 표시하며 실제 인쇄 위치와 다릅니다.</p>']
    if info["incomplete"]:
        out.append("<strong>일부 위치를 확정하지 못했습니다. 원본과 사본 전체를 확인하세요.</strong>")
    groups = {}
    for a in [info["target"], *info["areas"]]:
        groups.setdefault((a["section"], a["table"]), {})[a["row"], a["column"]] = a
    for (sec, num), cells in groups.items():
        out.append(f"<section><h2>구역 {sec:d} · 표 {num:d}</h2>")
        for start in range(0, len(cells), 10):
            chunk = list(cells)[start:start+10]
            cols = sorted({c for _, c in chunk})
            out.append("<table><tr><th>행 / 열</th>"+"".join(f"<th>{c:d}열</th>" for c in cols)+"</tr>")
            for r in sorted({r for r, _ in chunk}):
                out.append(f"<tr><th>{r:d}행</th>")
                for c in cols:
                    if (r,c) not in chunk:
                        out.append("<td>·</td>")
                        continue
                    a = cells[r,c]
                    target = all(a[k] == v for k,v in info["target"].items())
                    text = "대상 " if target else ""
                    out.append('<td class="diff">'+text+causes(a)+'</td>' if "changes" in a
                               else '<td class="target">대상</td>')
                out.append("</tr>")
            out.append("</table>")
        out.append("</section>")
    out.append("<h2>추가로 달라진 구성 요소</h2>")
    for a in info["parts"]:
        suffix = f' {a["section"]:d}' if "section" in a else ""
        out.append('<p>'+label(a["group"])+suffix+' · '+causes(a)+'</p>')
    if not info["parts"]:
        out.append("<p>추가 변경 없음</p>")
    out.append("<p>재저장 시점과 실제 편집자를 판정할 수 없습니다. 원문과 이미지, 인쇄 결과를 따로 검토하세요. "
               "제출은 승인되지 않았습니다.</p></main></html>")
    return "\n".join(out)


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
    detail["map"] = change_map(old, new, name, expected, table, row, column)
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


def print_korean(report, locating):
    status = report["status"]
    if status == "UNSUPPORTED":
        print("검사를 마칠 수 없습니다. 파일과 위치, 원본 금액을 확인하세요.", *report["issues"])
    elif locating:
        print(f"검사 가능한 후보 {len(report['candidates'])}개")
        for c in report["candidates"]:
            mode = "빈칸에 입력" if c["mode"] == "fill-empty" else "기존 숫자 변경"
            print(f"구역 {c['section']} · 표 {c['table']} · {c['row']}행 {c['column']}열 · {mode}")
        print("원본과 대조해 금액 칸을 선택하세요. 아직 두 문서를 비교하지 않았습니다.")
    else:
        print("요청한 금액만 변경됐습니다." if status == "MATCH" else
              "요청한 변경과 다릅니다. 누락된 수정이나 추가 변경을 확인하세요.")
        if "review" in report:
            details = report["review"]
            print({"EXPECTED": "대상 숫자는 일치합니다.", "OTHER": "대상 숫자가 다릅니다.",
                   "UNAVAILABLE": "대상 숫자를 확인할 수 없습니다."}[details["targetLiteral"]])
            labels = {"section": "본문 구역", "documentHeader": "서식 정의", "preview": "미리보기",
                      "embeddedAssets": "내장 자료", "packageManifest": "문서 정보와 리소스 목록",
                      "writerVersion": "작성 프로그램 버전", "other": "기타"}
            for group, count in details["additionalChangedParts"].items():
                print(f"추가 차이 · {labels[group]} {count}개")
        print("제출 전 화면 배치와 합계를 따로 확인하세요.")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    ap.add_argument("--version", action="version", version="hwpx-verify " + __version__)
    ap.add_argument("--locate", action="store_true", help="list cell candidates in one original")
    ap.add_argument("--ko", action="store_true", help="print a Korean summary instead of JSON")
    ap.add_argument("original")
    ap.add_argument("candidate", nargs="?")
    ap.add_argument("--section", type=int, help="section number, default 0 or all with --locate")
    for field in ("table", "row", "column"):
        ap.add_argument("--" + field, type=int, help="1-based")
    source = ap.add_mutually_exclusive_group()
    source.add_argument("--before")
    source.add_argument("--fill-empty", action="store_true",
                        help="require a simple empty cell, never replace a value")
    ap.add_argument("--after")
    ap.add_argument("--explain", action="store_true",
                    help="show the target literal check and counts of additional changed parts")
    ap.add_argument("--html", metavar="NEW_FILE", help="write a local Korean change map without document text")
    args = ap.parse_args(argv)
    if args.html is not None:
        args.explain = True
    if args.locate:
        if any(x is not None for x in (args.candidate, args.after, args.row, args.column)) or args.explain:
            ap.error("--locate takes one original, optionally --section, --table, --before or --fill-empty")
    elif (any(x is None for x in (args.candidate, args.after, args.table, args.row, args.column))
          or (args.before is None and not args.fill_empty)):
        ap.error("comparison requires two files, --table, --row, --column, --before or --fill-empty, and --after")
    try:
        if args.locate:
            report = locate(args.original, section=args.section, table=args.table,
                            before=args.before, fill_empty=args.fill_empty)
        else:
            report = compare(args.original, args.candidate, section=args.section or 0,
                             table=args.table, row=args.row, column=args.column, before=args.before,
                             after=args.after, fill_empty=args.fill_empty, explain=args.explain)
    except Unsupported as error:
        report = {"status": "UNSUPPORTED", "issues": [str(error)]}
    except (OSError, ValueError, LookupError, RuntimeError, zipfile.BadZipFile,
            zlib.error, EOFError, ET.ParseError, expat.ExpatError):
        report = {"status": "UNSUPPORTED", "issues": ["invalid_input"]}
    if args.html is not None and "review" in report:
        try:
            page = review_html(report)
            with Path(args.html).open("x", encoding="utf-8") as stream:
                stream.write(page)
        except (OSError, ValueError):
            report = {"status": "UNSUPPORTED", "issues": ["new_report_path_required"]}
    if args.ko:
        # A Windows pipe can otherwise use the local ANSI code page.
        if argv is None and not sys.stdout.isatty() and hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        print_korean(report, args.locate)
    else:
        schema = "hwpx-verify/locations-v1" if args.locate else "hwpx-verify/v1"
        print(json.dumps({"schema": schema, **report, "visualReviewRequired": True,
                          "submissionAuthorized": False}, separators=(",", ":")))
    return {"MATCH": 0, "LOCATED": 0, "DIFFERENT": 1, "NO_CANDIDATES": 1,
            "UNSUPPORTED": 2}[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
