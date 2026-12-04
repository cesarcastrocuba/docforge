# Samples

One invented document per document type, built with every DocForge release and
shown on the package pages of the DocForge site. Every person, company and
figure here is invented.

| Package | Samples |
| --- | --- |
| Architecture | One draft per type in [`architecture/`](architecture/), with the data files the generated tables read |
| Career | [`curriculum/`](curriculum/): a small project for Sam Rivera with a profile, an offer, a CV and a cover letter |
| Presentations | [`presentation/architecture-deck/`](presentation/architecture-deck/): ten slides with full, share and condensed variants |
| Business | [`proposal/ordering-platform/`](proposal/ordering-platform/): a proposal with cover, contents, plan and price |
| Generic | [`generic/operations-report/`](generic/operations-report/): a one-page report |

Two more show features of the core: [`long-document/`](long-document/) (cover,
document control, captions, cross-references, glossary, annexes) and
[`data-report/`](data-report/) (tables and figures read from data files).

Build any of them in place:

```bash
uv run docforge build examples/proposal/ordering-platform/
uv run docforge validate examples/proposal/ordering-platform/
```
