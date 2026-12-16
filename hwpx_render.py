"""Offline comparison of two already-rendered PDFs. No automation or network."""
import argparse
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

MAX_PAGES = 40
MAX_REPORT = 16 * 1024 * 1024
EDGE = 1600


def sha(path):
    if not 0 < path.stat().st_size <= 64 * 1024 * 1024:
        raise ValueError("input outside 1 byte to 64 MiB")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def command(*args):
    return subprocess.run(args, check=True, timeout=25, env={**os.environ, "LC_ALL": "C"},
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout


def geometry(path):
    info = command("pdfinfo", "-box", "-f", "1", "-l", str(MAX_PAGES), str(path.resolve())).decode("utf8", "replace")
    count = int(re.search(r"(?m)^Pages:\s+(\d+)", info)[1])
    if not 1 <= count <= MAX_PAGES:
        raise ValueError("expected 1 to 40 pages")
    sizes = re.findall(r"(?m)^Page\s+\d+ size:\s+([.\d]+) x ([.\d]+) pts", info)
    rotations = re.findall(r"(?m)^Page\s+\d+ rot:\s+(\d+)", info)
    if len(sizes) != count or len(rotations) != count:
        raise ValueError("incomplete PDF geometry")
    return [(float(w), float(h), int(r)) for (w, h), r in zip(sizes, rotations)]


def raster(path, page):
    from PIL import Image
    with tempfile.TemporaryDirectory() as folder:
        target = Path(folder) / "page"
        command("pdftoppm", "-singlefile", "-f", str(page), "-l", str(page),
                "-scale-to", str(EDGE), "-png", str(path.resolve()), str(target))
        with Image.open(target.with_suffix(".png")) as image:
            if max(image.size) > EDGE:
                raise ValueError("oversized page")
            return image.convert("RGB")


def regions(a, b):
    """Merge adjacent occupied tiles, then tighten against real changed pixels."""
    from PIL import ImageChops
    r, g, blue = ImageChops.difference(a, b).split()
    mask = ImageChops.lighter(ImageChops.lighter(r, g), blue)
    count = mask.width * mask.height - mask.histogram()[0]
    if not count:
        return 0, []
    tile = 32
    active = {(x, y) for x in range(0, mask.width, tile)
              for y in range(0, mask.height, tile)
              if mask.crop((x, y, x + tile, y + tile)).getbbox()}
    boxes = []
    while active:
        stack = [active.pop()]
        group = []
        while stack:
            x, y = stack.pop()
            group.append((x, y))
            for dx in (-tile, 0, tile):
                for dy in (-tile, 0, tile):
                    point = (x + dx, y + dy)
                    if point in active:
                        active.remove(point)
                        stack.append(point)
        xs, ys = zip(*group)
        left, top = min(xs), min(ys)
        box = mask.crop((left, top, max(xs) + tile, max(ys) + tile)).getbbox()
        boxes.append([left + box[0], top + box[1], left + box[2], top + box[3]])
    boxes.sort(key=lambda box: (box[1], box[0]))
    return count, boxes if len(boxes) <= 64 else [list(mask.getbbox())]


def png(image):
    stream = io.BytesIO()
    image.save(stream, "PNG")
    return base64.b64encode(stream.getvalue()).decode("ascii")


def compare(original, candidate, before, after):
    inputs = [Path(p) for p in (original, candidate, before, after)]
    keys = ["originalSha256", "candidateSha256", "beforePdfSha256", "afterPdfSha256"]
    hashes = list(map(sha, inputs))
    a, b = inputs[2:]
    left, right = geometry(a), geometry(b)
    result = dict(zip(keys, hashes))
    result.update(schema="hwpx.render/v1", submissionAuthorized=False, pages=[len(left), len(right)],
                  longEdge=EDGE, changes=[])
    budget = 0
    for index in range(max(len(left), len(right))):
        page = index + 1
        first = raster(a, page) if index < len(left) else None
        last = raster(b, page) if index < len(right) else None
        if first is None or last is None:
            kind = "inserted" if first is None else "removed"
        elif left[index] != right[index] or first.size != last.size:
            kind = "geometry"
        else:
            kind = "pixels"
        row = dict(page=page, kind=kind, pixels=None, boxes=[])
        if kind == "pixels":
            row["pixels"], row["boxes"] = regions(first, last)
            if not row["pixels"]:
                continue
        for key, image in (("before", first), ("after", last)):
            row[key] = None if image is None else dict(width=image.width, height=image.height, png=png(image))
            if image is not None:
                budget += len(row[key]["png"])
        if budget > MAX_REPORT or len(result["changes"]) >= 12:
            raise ValueError("report exceeds 12 changed pages or 16 MiB. Compare smaller batches.")
        result["changes"].append(row)
    if list(map(sha, inputs)) != hashes:
        raise ValueError("inputs changed during comparison")
    return result


def viewer(data):
    out = ['''<!doctype html><html lang="ko"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'">
<title>HWPX Verify · 인쇄 화면 비교</title>
<style>body{font:16px/1.55 system-ui,sans-serif;background:#eff3f5;color:#132c40;max-width:1200px;margin:auto;padding:3vw}
article,header{padding:22px;background:white;border:1px solid #ccd7df;margin-bottom:18px;border-radius:14px}
h1,h2,p{margin:0 0 .65em} small{color:#11675c;letter-spacing:.07em;font-weight:700}
section{display:grid;gap:18px;grid-template-columns:1fr 1fr}figure{margin:0;min-width:0}
div{position:relative;border:1px solid #d1d8df}img{width:100%;display:block}
i{position:absolute;outline:3px solid #eb4511;background:#ffca3438;outline-offset:2px}
figcaption{font-weight:700;margin:.6em 0}code{overflow-wrap:anywhere}svg{display:block;width:100%;max-height:210px}
@media(max-width:640px){section{grid-template-columns:1fr}article,header{padding:14px}}</style>
<header><small>HWPX VERIFY　/　PRINT REVIEW</small><h1>인쇄 화면 비교</h1>''',
           f'<p>원본 {data["pages"][0]}쪽 · 사본 {data["pages"][1]}쪽 · 차이가 있는 쪽 {len(data["changes"])}개</p>',
           '<p>주황색은 달라진 픽셀의 범위입니다. 쪽 번호를 기준으로 비교했습니다. HWPX와 PDF의 대응은 직접 확인하세요. 자동 승인되지 않습니다.</p></header>']
    for row in data["changes"]:
        note = {"geometry": "쪽 크기 또는 방향 변경", "inserted": "사본에만 있음", "removed": "원본에만 있음",
                "pixels": f'{row["pixels"]}픽셀 변경'}[row["kind"]]
        out.append(f'<article><h2>{row["page"]}쪽 · {note}</h2><section>')
        for key, label in (("before", "원본"), ("after", "사본")):
            side = row[key]
            out.append(f'<figure><figcaption>{label}</figcaption>')
            if side:
                w, h = side["width"], side["height"]
                out.append(f'<div><img alt="{label} 출력" src="data:image/png;base64,{side["png"]}">')
                for x, y, r, b in row["boxes"]:
                    out.append(f'<i style="left:{x/w:.5%};top:{y/h:.5%};width:{(r-x)/w:.5%};height:{(b-y)/h:.5%}"></i>')
                out.append('</div>')
            else:
                out.append("해당 쪽 없음")
            out.append('</figure>')
        out.append('</section>')
        for n, (x, y, r, b) in enumerate(row["boxes"][:12], 1):
            out.append(f'<h3>영역 {n}　({x}, {y}) – ({r}, {b})</h3><section>')
            for key, label in (("before", "원본"), ("after", "사본")):
                side = row[key]
                out.append(f'<figure><figcaption>{label} 확대</figcaption><svg viewBox="{x-54} {y-32} {r-x+108} {b-y+64}">'
                           f'<image width="{side["width"]}" height="{side["height"]}" href="data:image/png;base64,{side["png"]}"/></svg></figure>')
            out.append('</section>')
        if len(row["boxes"]) > 12:
            out.append('<p>확대는 처음 12개만 표시합니다. 전체 위치는 위의 쪽에서 확인하세요.</p>')
        out.append('</article>')
    out.append('<details><summary>비교 파일 SHA-256</summary>')
    for key in ("originalSha256", "candidateSha256", "beforePdfSha256", "afterPdfSha256"):
        out.append(f'<p>{key}<br><code>{data[key]}</code></p>')
    return "".join(out) + "</details></html>"


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    for arg in ("original", "candidate", "before", "after", "output"):
        cli.add_argument(arg, type=Path)
    args = cli.parse_args(argv)
    try:
        data = compare(args.original, args.candidate, args.before, args.after)
        encoded = json.dumps(data, separators=(",", ":"))
        if len(encoded) > MAX_REPORT:
            raise ValueError("report beyond 16 MiB")
        html = viewer(data)
        args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
        (args.output / "review.html").write_text(html, encoding="utf8")
        (args.output / "changes.json").write_text(encoded, encoding="ascii")
    except (ValueError, OSError, ImportError, subprocess.SubprocessError, TypeError) as exc:
        cli.error("Could not complete comparison. Check inputs, Poppler, Pillow, size and new output folder. " + type(exc).__name__)
    print("Changed pages", [row["page"] for row in data["changes"]])


if __name__ == "__main__":
    main()
