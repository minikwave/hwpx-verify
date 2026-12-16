# Local form compatibility checks

Use the original application or settlement form as a trusted baseline. Only change a specified cell in a **copy**. Numbers below are test values. They are unrelated to actual payments. No agency form is included or needed for unit tests.

| Form and source | Table, row, column (1-based) | Check |
| --- | --- | --- |
| [Seocho, attachment 2](https://www.seocho.go.kr/site/seocho/ex/bbs/View.do?bcIdx=403390&cbIdx=57) | 6, 4, 5 | First entry 1,200 |
| [Gangnam, settlement](https://www.gangnam.go.kr/board/B_000060/1071160/view.do?mid=ID03_010104) | 4, 2, 4 | First entry 100,000 |
| [Dangjin, grant application](https://www.dangjin.go.kr/cop/bbs/BBSMSTR_000000000032/selectBoardArticle.do?bbsId=BBSMSTR_000000000032&nttId=1130456) | 3, 2, 2 | First entry 1,200,000 |
| [Jeonbuk, settlement](https://www.jeonbuk.go.kr/board/view.jeonbuk?boardId=BBS_0000054&dataSid=573566&menuCd=DOM_000000105002002000&paging=ok&startPage=4) | 14, 2, 6 and 16, 2, 6 | Existing amount 500,000 replaced with 501,000 and 502,000 in separate copies |
| Same Jeonbuk form | 15, 3, 6 | Existing amount 300,000 replaced with 301,000 |
| Dangjin, contractor attachment on the same notice | 1, 1, 1 | Complex pledge cell rejected as UNSUPPORTED |

For each of the six amount locations the local test independently constructed a minimal change in a temporary ZIP. It checked the change and a subsequent correction, then checked rejection of a wrong expectation, missing edit, incompatible mode, formatting change and independent image or header change. A seventh trial exercised the unsupported pledge cell. All 43 expectations passed. See [file digests](form-checks.json) to distinguish revisions. Unit tests use only generated fixtures.

For the first row run this on your own original and copy.

```sh
python hwpx_verify.py original.hwpx candidate.hwpx --table 6 --row 4 --column 5 --fill-empty --after 1,200
```

Only an empty, unprotected, single-paragraph cell with one self-closing `hp:run` and its existing numeric `charPrIDRef` is supported for first entry. No whitespace replacement or style inference is attempted. A form may contain hundreds of other unsupported cells. The tests compare package content. They do not cover Hangul or Word re-saving, visual layout, totals, agency acceptance or digital signature validity.

## Native save check

Four of these local fixtures were also opened in Hangul 2022 (12.0.0.4426). Each original and its separately prepared one-cell variant were saved again as HWPX and exported to PDF. The original package and a resaved variant differed in all four trials. All requested literal values were present. Each ordered text list in the target section matched the intended edit. The exact result remained DIFFERENT.

| Input | Hangul pages per copy | PDF pages per copy | PDF page with visible changes |
| --- | ---: | ---: | ---: |
| Seocho | 9 | 5 | 2 |
| Gangnam | 3 | 3 | 2 |
| Dangjin application | 6 | 6 | 3 |
| Jeonbuk table 14 | 10 | 10 | 8 |

Poppler at 144 dpi found changed pixels only within the edited amount's text rectangle with two PDF points of padding. In a second control comparison between both resaved HWPX files, all four had package manifest differences. Gangnam also had a preview difference. This is evidence for these copies and render settings only. Keep reviewing all additional changes. No original form, rendered page, user metadata or native automation code is bundled here.

## Read-only batch checks

The field run used the four earlier public forms and seven additional downloads from [Gangnam](https://www.gangnam.go.kr/board/B_000060/1071350/view.do?mid=ID03_01) and Seocho ([1](https://www.seocho.go.kr/site/seocho/ex/bbs/View.do?bcIdx=407814&cbIdx=368), [2](https://www.seocho.go.kr/site/seocho/ex/bbs/View.do?bcIdx=399677&cbIdx=57), [3](https://www.seocho.go.kr/site/seocho/ex/bbs/View.do?bcIdx=404210&cbIdx=277), [4](https://www.seocho.go.kr/site/seocho/ex/bbs/View.do?bcIdx=408294&cbIdx=57)). Across eleven downloads the inventory counted 108 tables, 3,428 cells, 1,387 spanning cells, 58 pictures and 101 shapes. These results cover the inspected versions only.

In five local variants a dangling reference, zero span, missing asset and unreadable archive each yielded a review row. A media byte change altered only the media and file digests, leaving the grid digest unchanged. The CLI and browser produced the same JSON objects in input order. No rendering or content approval is implied by an inventory match.
