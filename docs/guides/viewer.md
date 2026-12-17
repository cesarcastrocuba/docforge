# Documents in the browser

`docforge build <folder> --formats pdf,viewer` writes `draft.viewer/` beside the other files: a
folder that shows the document in a web page and works on its own, with no network access. Open
`index.html` or publish the folder on any static site. The page is DesignForge's viewer
(`DF-DEC-007`), the same one for every kind of document, so a deck, a set of flashcards and a report
look and behave alike.

| What the draft is | Viewer mode | What a reader sees |
| --- | --- | --- |
| A deck (`presentation`) | `slides` | One slide at a time, thumbnails, speaker notes, full screen ([deck viewer](../packs/presentation/index.md#viewer-in-the-browser)) |
| Flashcards or a quiz (`learning` pack) | `cards`, `quiz` | One card or question at a time, built from the book's own words ([study material](../packs/learning/index.md#in-the-browser)) |
| Any other document | `pages` | One PDF page at a time, thumbnails, full screen |

## Page by page

Any document that is not a deck and whose pack gives no viewer items is shown page by page:

- Each page is a picture of the PDF built in the same run (`pdftoppm`, 1240 px wide, an A4 page at
  150 dpi). Without `pdf` in the list, the viewer builds its own PDF first.
- Each page's words are read from the PDF and stored in `viewer.json` with the picture, for search
  and screen readers.
- The PDF and the Word file of the same run are the downloads.
- Keys: arrows, Page Up and Page Down, Home and End move; `F` goes full screen. Each page has its own
  address (`#page-3`).

A pack hook may add a References panel without giving items: the `learning` reports and infographic
open page by page with the chapters' sections of the book under the References button (`R`).

The viewer needs poppler (`pdftoppm`), as the previews do.

## On DocForge's site

Each sample on DocForge's site opens in the same viewer: its first page is the link, and the viewer
shows every page of the sample's PDF (`python -m docforge.docsite samples` writes
`samples/<path>/viewer/`).

## On example sites

On a case site (`docforge site build`), each document page that has a PDF gets a **View pages**
button beside its Download menu. It opens `<document>.viewer/`, written next to the page, with every
page of the PDF and the release's PDF and Word files as downloads. Decks keep their slides on the
page itself.
