# hwpx-verify

[한국어 안내](README.ko.md) · [Contributing](CONTRIBUTING.md) · MIT · Python 3.10+

Check a narrow approval such as “replace 1200 with 1400 in one table cell.” The verifier reads two local HWPX files and an expected change from a trusted caller. A match requires an exact replacement at that cell. All other bytes of every decompressed package member must be identical. ZIP timestamps, compression and member ordering (after mimetype) may differ.

[Download the v0.6.0 wheel and SHA256SUMS.txt](https://github.com/minikwave/hwpx-verify/releases/tag/v0.6.0). Check the SHA-256 digest alongside the matching filename before installing. The wheel includes `hwpx-verify`, `hwpx-inventory` and `hwpx-render`. The source archive includes the demo generator and tests. Keep real forms and reports on your device.

## Try it offline

No dependencies or installation. Run inside the checkout in a directory where demo-files does not exist.

```sh
python demo.py demo-files
python hwpx_verify.py --locate demo-files/before.hwpx --before 1200
python hwpx_verify.py demo-files/before.hwpx demo-files/after.hwpx --table 1 --row 1 --column 2 --before 1200 --after 1400
python hwpx_verify.py demo-files/before.hwpx demo-files/unapproved.hwpx --table 1 --row 1 --column 2 --before 1200 --after 1400
python -m unittest discover -v
```

The second comparison intentionally exits 1 because an extra asset changed. The generated ZIP fixtures only exercise the comparison contract. They are not complete office documents. On Windows, use `py -3` in place of `python`.

| Exit | Status | What it means |
|---|---|---|
| 0 | MATCH | The requested text replacement exactly accounts for the package content change. |
| 1 | DIFFERENT | A different or additional change was found, or the requested edit was absent. |
| 2 | UNSUPPORTED | The tool could not establish the comparison. Inspect manually. Invalid CLI arguments also exit 2. |

For automation require **exit 0, schema `hwpx-verify/v1` and status `MATCH`** on the two-file comparison. Discovery also has a successful exit and a different schema. A result never approves a submission or a payment. The comparison JSON includes SHA-256 digests of the two files. Keep these identifiers private.

## Find the cell first

The demo has two cells containing 1200. Discovery lists both. The trusted instruction in this example identifies column 2. Check the column label in the source before comparing. Account numbers, years and counters may also look numeric.

```sh
python hwpx_verify.py --locate demo-files/before.hwpx --section 0 --table 1
python hwpx_verify.py --locate original.hwpx --fill-empty --table 6
```

Discovery scans all numbered sections by default. Filter by section, table, exact spelling with `--before`, or blank entries with `--fill-empty`. Result JSON uses `hwpx-verify/locations-v1`. Candidates contain section, table, row, column and mode (`replace` or `fill-empty`). The output excludes amount values, filenames, text and document hashes. Coordinates and counts still reveal structure. CLI arguments can remain in shell history. To avoid placing a value on the command line, omit the filter or use the Python API.

| Discovery exit | Status | Next step |
|---|---|---|
| 0 | LOCATED | Select an independently approved coordinate. No comparison has run. |
| 1 | NO_CANDIDATES | Check filters, formatting or unsupported cells. |
| 2 | UNSUPPORTED | Inspect the original manually. Invalid CLI arguments also exit 2. |

Protected targets, split text, complex blanks and cells containing tables are excluded. Nested tables have their own index. Duplicate or malformed anchors in a scanned table stop discovery. Add `--ko` for a Korean plain-text summary of either command.

## Optional installation

In an activated Python 3.10+ environment, install a trusted local wheel or build from the checkout. No package registry publication is required. A source build needs setuptools and wheel, which pip may fetch if missing.

```sh
python -m pip install --no-index --no-deps ./hwpx_verify-0.6.0-py3-none-any.whl
hwpx-inventory --help
hwpx-render --help
hwpx-verify --version
hwpx-verify --locate original.hwpx
```

For a local checkout with build requirements already available, run `python -m pip install --no-index --no-build-isolation --no-deps .`. Both `hwpx-verify` and `python -m hwpx_verify` accept the same arguments as the source file.

```python
from hwpx_verify import locate

for cell in locate("original.hwpx", before="1,200")["candidates"]:
    print(cell["section"], cell["table"], cell["row"], cell["column"])
```

The Python API raises `Unsupported` on unsupported structures and can propagate file or parsing exceptions. The CLI converts these to exit 2. Never default to the first candidate.

## Supported profile

- `--section` is the file suffix in Contents/section0.xml (default 0). Table number starts at 1 in section document order, including nested tables. Row and column are 1-based logical cell addresses. For a merged cell use the anchor.
- One unformatted text node in the target cell, literal UTF-8 integer text, optional thousands separators and optional Korean 원 suffix. The old and new values must be distinct. Split runs, nested target tables, alternate XML encodings and general office reserialization can require manual review.
- Compressed input up to 32 MiB, 512 entries, 64 MiB total declared uncompressed size, 16 MiB per entry, 8 MiB per XML. No archive extraction. Detected encrypted files, known script paths, signature markers, DTDs and ambiguous names are refused.
- This narrow comparison assumes a trusted baseline and approval. It does not validate the full HWPX schema or inspect the visual rendering, business logic, signature authenticity or file safety. Check any changed totals, pagination and stamp appearance separately. Never open untrusted content just because it matches.

The reference implementation and small synthetic fixtures are maintained here. Real source documents, form templates, user records and private services are unnecessary.

## First entry in a blank amount cell

Use `--fill-empty` in place of `--before` only when the trusted instruction explicitly permits filling an empty amount cell. Existing values, multiple runs and ambiguous blanks require review. See the [municipal form checks](FORMS.md).

## Triage a file saved by an editor

Append `--explain` to either comparison command to include a `review` object. Default output, exact comparison and exit codes stay the same. Each observation is relative to the expected edit.

- `targetLiteral` reports EXPECTED, OTHER or UNAVAILABLE for one literal at the requested address. A split run, missing address or ambiguous cell cannot establish that check. Cell coordinates do not establish the identity of the surrounding table.
- `targetSectionTextSequenceChanged` compares the ordered list of paragraph text node values in the target section with the expected list. It can be null if the target cannot be resolved. Equal lists do not imply identical layout or absence of changes elsewhere.
- `additionalChangedParts` counts changed, added and removed members by broad group without printing filenames or document text. Check the full manifest and resources even if an editor normally updates metadata. No group is ignored.

An EXPECTED literal never promotes a DIFFERENT result to MATCH. See the [native save check](FORMS.md#native-save-check).

## Inspect additional changes

Append `--explain --html review.html` to a comparison. Use a new output path. The offline Korean map compares the candidate against the requested edit, marks changed table coordinates and lists package members by category. It omits document text and filenames. Row and column positions can still disclose structure. Unmapped elements, incomplete tables, a different count of tables or too many cells require a manual check. The map shows logical coordinates, not a rendered page. XML serialization, preview and writer changes still fail exact comparison. A causal attribution to a particular editor cannot be inferred from a pair of files.


## Compare two actual printouts locally (0.4.0)

Install the optional dependency with `python -m pip install "Pillow>=10"` in the environment containing the wheel, or use `python -m pip install ".[render]"` from the source checkout.
Put Poppler's `pdfinfo` and `pdftoppm` on PATH. Core structural checks still use only Python.
Export the original and edited HWPX from the same application with the same print settings and fonts.
Use a fresh output directory.

```
hwpx-render original.hwpx edited.hwpx before.pdf after.pdf private-review
```

Open `private-review/review.html` offline. Orange outlines identify changed regions. Compare the paired crops and the whole page. The JSON stores RGB PNGs of changed pages plus SHA-256 values of the four supplied files. **Both files contain document content. Keep them private.**
The tool matches pages by position, rasterizes to a 1600 px long edge and counts pixels with any RGB difference. Adjacent occupied 32 px tiles form regions. Above 64 regions a page gets one enclosing box. The first twelve regions get close-ups. Added and removed pages or different page geometry require whole-page review. A page insertion can shift all following comparisons.

Limits are 64 MiB per input, 40 pages per PDF, 12 changed pages and 16 MiB per JSON report. Re-run smaller batches on failure. Use trusted local inputs. The operator supplies the HWPX/PDF pairing. This does not establish which software produced the PDFs, prove an edit was authorized, classify a changed seal, or replace the strict HWPX check. A clean raster comparison says nothing about hidden layers or text outside the output area. Tests with the extra and Poppler installed run via `python -m unittest discover`.

## Review a batch before selecting a cell

```sh
hwpx-inventory original.hwpx returned.hwpx --out inventory.json
# Or, directly from a checkout
python -B hwpx_inventory.py original.hwpx returned.hwpx
```

Up to 30 local files, in argument order. Exit 0 means every supported inventory completed. Exit 1 leaves a review row for each unsupported file and continues. Output is create-only. Keep the ordered input list privately. Each `hwpx.inventory/v1` row has a one-based index. Inspected rows include the package hash, a table-grid digest and a digest of declared BinData identifiers, paths and bytes, section references, and drawing kinds and IDs. These may identify a document even though filenames and text are omitted. Use the same order when comparing with Papers OS. Reordering assets or regenerating IDs can change the digest. A matching inventory does not establish text, shape geometry, styles, visual equivalence or submission readiness. Use the cell and render comparators for those reviews.

## Drawing placement checks in 0.6.0

After running `python demo.py demo-files`, try `hwpx-inventory demo-files/left.hwpx demo-files/right.hwpx`. The grid and media digests stay equal while the picture moves to a merged cell. Look for `firstPlacementDifference.kind` equal to `anchor`.

`hwpx-inventory first.hwpx copy.hwpx --out inventory.json` now adds a placementSha256 to each inspected v1 record. The original grid and media fingerprints retain their meaning. Consumers of earlier reports should display missing placement fields as unknown.

The first inspected file at index 1 is the only baseline. If index 1 cannot be read, no later file becomes the baseline. For differences, firstPlacementDifference identifies the first unequal drawing in section traversal order. Its ordinal starts at 1. Each endpoint lists the zero-based section, a path of one-based [table, row, column] triples from outermost cell to innermost cell, and the drawing type. Tables are numbered in document order within a section. A merged cell uses its upper-left corner. An empty path means outside a table. A null endpoint means one sequence ended.

- anchor identifies a section or cell path change.
- geometry identifies different recorded offset, size, position, flip or rotation fields.
- sequence identifies different drawing types or a sequence that ended early.

The comparison follows drawing order. It does not establish that two drawings are the same object. It omits text flow, absolute page coordinates, inherited styling, image fills outside supported drawings and any proof of seal authenticity. Review actual pages before approving. Reports contain structural locations and hashes. Keep them private.
