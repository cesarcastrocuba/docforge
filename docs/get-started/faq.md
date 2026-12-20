# FAQ

Short answers to the questions people ask before and after their first document.

## Does DocForge send my documents anywhere?

No. Building, checking and publishing run on your machine and need no network. `docforge icons
sync` downloads vendor icon packs when you ask for them.

## Does it use a language model to write?

No. DocForge scaffolds, builds and checks; you, or the agent you work with, write the content.
The Learning pack builds cards, quizzes and reports from a book's own words, never from a model.
The MCP server and `--json` let a coding agent drive the same commands.

## Which formats does it write?

Word (`docx`) and PDF for documents, PowerPoint (`pptx`) and its PDF for decks, plus `html`,
`md`, `qmd`, `txt` and `viewer` (a web page for decks, flashcards and quizzes) on request.

## Can I use my own colours and fonts?

Yes: one set of design tokens styles Word, PDF, PowerPoint and diagrams, with contrast checks.
See [Brand tokens](../guides/brand-tokens.md).

## Can I add my own document types?

Yes, in a pack of your own, in the project or as an installed Python package.
See [Write your own pack](../packs/authoring.md) and the [Pack API](../packs/pack-api.md).

## How are diagrams written?

As YAML blocks in the draft, drawn by DiagramForge into every format. See
[Diagrams in documents](https://cesarcastrocuba.github.io/diagramforge/in-documents.html) on
DiagramForge's site.

## What is a release, and can I change it?

`publish` writes `v<N>` with a manifest and checksums; it is never changed. A new version is a new
`publish`, and `docforge verify` rebuilds a release and compares it. See [Releases and provenance](../guides/releases-and-provenance.md).

## What licence does it use?

MIT. See [Licences](https://cesarcastrocuba.github.io/docforge/project/licences.html), with the licence of every package it installs.
