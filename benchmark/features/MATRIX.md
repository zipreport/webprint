# Paged-media feature matrix — existing engines

Rendered from `features/*.html`; support detected by PDF introspection (text per page, geometry, annotations, outline, font descriptors, structure metadata, XMP). Chrome rendered via CDP `printToPDF` with `printBackground`, `generateTaggedPDF`, `generateDocumentOutline` and `preferCSSPageSize` enabled; all engines use print media.

Legend: **Y** supported · **~** partial/option-dependent · **N** not supported.

| Requirement | Chrome |
|---|---:|
| CSS @page size | Y |
| @page margin-box header | Y |
| counter(page) | Y |
| counter(pages) | Y |
| string-set running header | N |
| Repeating table header | Y |
| Repeating table footer | Y |
| break-before: page | Y |
| Named pages (mixed size) | Y |
| PDF hyperlink annotations | Y |
| PDF outline / bookmarks | N |
| Embedded / subset fonts | Y |
| Tagged PDF (structure) | Y |
| PDF/A metadata | N |
| SVG text preserved | Y |
| CSS grid layout | Y |
| Deterministic output | Y |

### Evidence

**CSS @page size**
- Chrome: 420x595pt (A5=420x595)

**@page margin-box header**
- Chrome: 7/7 pages carry header

**counter(page)**
- Chrome: 'PAGE 1'&'PAGE 2'=True, 7/7 pages

**counter(pages)**
- Chrome: expected 'TOTAL 7'

**string-set running header**
- Chrome: 0/3 pages show running string

**Repeating table header**
- Chrome: header on 3/3 pages

**Repeating table footer**
- Chrome: footer on 4/4 pages

**break-before: page**
- Chrome: pages=3 idx={'MARK1': 0, 'MARK2': 1, 'MARK3': 2}

**Named pages (mixed size)**
- Chrome: 2 distinct page sizes

**PDF hyperlink annotations**
- Chrome: link annotation present

**PDF outline / bookmarks**
- Chrome: empty outline

**Embedded / subset fonts**
- Chrome: font program embedded

**Tagged PDF (structure)**
- Chrome: MarkInfo=True StructTreeRoot=True

**PDF/A metadata**
- Chrome: no PDF/A XMP

**SVG text preserved**
- Chrome: SVG text extractable

**CSS grid layout**
- Chrome: 1 pages, all items=yes

**Deterministic output**
- Chrome: text-identical=True, bytes-identical-ex-dates=True

