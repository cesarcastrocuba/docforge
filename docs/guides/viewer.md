# Documents in the browser

A document that has its own web page is read there: `--formats html` writes it as one page, and
DocForge's site and the case sites give every document its own page, with the PDF and Word files
as downloads that the browser opens in its own PDF viewer.

`docforge build <folder> --formats pdf,viewer` writes `draft.viewer/` only for the inner parts that
have no page of their own: a deck's slides, flashcards and a quiz. The folder works on its own,
with no network access; open `index.html` or publish it on any static site. The page is
DesignForge's viewer (`DF-DEC-007`, `DF-DEC-008`), the same for all three, so they look and behave
alike.

| What the draft is | Viewer mode | What a reader sees |
| --- | --- | --- |
| A deck (`presentation`) | `slides` | One slide at a time, thumbnails, speaker notes, full screen ([deck viewer](../packs/presentation/index.md#viewer-in-the-browser)) |
| Flashcards or a quiz (`learning` pack) | `cards`, `quiz` | One card or question at a time, built from the book's own words ([study material](../packs/learning/index.md#in-the-browser)) |
| Any other document | none | Its web page; `--formats viewer` reports that it has no viewer |

Slides stay pictures of the PDF built from the same PPTX: a slide is a fixed 16:9 composition, and
the picture shows exactly what PowerPoint shows. Their words and notes are stored with each picture,
for search and screen readers.

## On DocForge's site and example sites

Each sample on DocForge's site, and each document on a case site (`docforge site build`), is its own
web page. On DocForge's site the sample's first page, under its page count, opens the sample's PDF.
The samples of a deck, flashcards and a quiz are also built in the viewer: their type page and their
own page show the viewer inside the page, with a link to open it full screen, so you can play the
slides, flip the cards or take the quiz before building anything.
