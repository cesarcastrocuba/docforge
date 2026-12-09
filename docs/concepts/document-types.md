# Document types and profiles

`doc_type` is a profile name, not a closed enum. The built-in profiles are
`curriculum`, `cover_letter`, `generic`, `proposal`, `presentation`, and the thirty-one architecture types:
- `generic` (the default) builds clean DOCX and PDF from arbitrary Markdown without application checks.
- `curriculum` and `cover_letter` run evidence, ATS, style, and language quality gates.
- `proposal` generates commercial proposals with a cover page, pre-populated TOC, automatic section numbering, styled tables with repeating headers, two-column layout (`template: two-column`), and financial validation. Required frontmatter: `client`, `reference`, `date`, and `valid_until`. The DOCX TOC caches real page numbers measured with LibreOffice; without `soffice` it falls back to Word updating the field and reports a warning.
- The [architecture pack](../packs/architecture/index.md) covers the life of an architecture decision, each type following a published standard:
  - `adr` (MADR 4.0.0) and `sad` (arc42 9.1 with an ISO/IEC/IEEE 42010 viewpoints annex, C4 views, index of ADRs);
  - `rfc` (IETF RFC structure, PEP 1 lifecycle, RFC 2119/8174 keywords) and `tech-eval` (weighted decision matrix over ISO/IEC 25010:2023);
  - `tco` (FinOps cost categories, NPV, ROI, payback) and `roadmap` (TOGAF ADM phases E and F, quarter timeline);
  - `arch-review` (SEI ATAM) and `threat-model` (STRIDE over a data-flow diagram, OWASP risk levels);
  - `interface-spec` (ISO/IEC/IEEE 29148 with OpenAPI 3.1 or AsyncAPI 3.0, RFC 9457, SemVer), `principles` (TOGAF principle template) and `capability-map` (BIZBOK/TOGAF L1-L3 with a heat map);
  - `lld` (IEEE 1016-2009 design viewpoints, generated traceability) and `readiness` (production readiness review over the six AWS Well-Architected pillars, after Google SRE);
  - `migration-plan` (AWS 7 Rs per workload, TOGAF ADM phase F waves) and `bcdr` (ISO 22301:2019 with the ISO/TS 22317:2021 business impact analysis);
  - `arch-vision` (TOGAF 10 ADM phase A with a power/interest stakeholder map) and `arch-contract` (TOGAF Statement of Architecture Work or Architecture Contract);
  - `app-portfolio` (Gartner TIME over a TOGAF Application Portfolio Catalog) and `data-architecture` (DAMA-DMBOK 2nd edition, revised 2024);
  - `postmortem` (blameless incident postmortem following Google SRE 2016 chapter 15 and appendix D, with the 2018 Workbook on action items);
  - `reference-arch` (TOGAF Standard 10th Edition ABBs in the Architecture Continuum and SBBs in the Solutions Continuum, C4 overview);
  - `risk-register` (ISO 31000:2018 with the RAID grouping, a likelihood × impact matrix and technical debt);
  - `domain-model` (Domain-Driven Design: bounded contexts, a context map with Evans's patterns, the DDD Crew Bounded Context Canvas, ubiquitous language and aggregates) and `quality-scenarios` (six-part quality attribute scenarios in an SEI ATAM utility tree over ISO/IEC 25010:2023, with fitness functions);
  - `gap-analysis` (the TOGAF gap analysis technique: a gap matrix per domain with New and Eliminated, and the Phase E consolidated gaps, solutions and dependencies) and `value-stream` (TOGAF Series Guide and BIZBOK value stream stages, with the value stream diagram and the capability cross-mapping);
  - `tech-debt-register` (the SEI technical debt item template of Kruchten, Nord and Ozkaya, with principal, interest, the Li, Avgeriou and Liang debt types and Fowler's quadrant) and `tech-standards` (the TOGAF Standards Information Base: classes of standard, the five lifecycle stages and the phase-out of retiring standards);
  - `business-case` (the HM Treasury Five Case Model: strategic, economic, commercial, financial and management cases, with SMART spending objectives, critical success factors, the long and short list of options and a net present social value appraisal);
  - `api-guidelines` (API design rules with BCP 14 requirement levels, RFC 9457 problem details and the OpenAPI Specification) and `operating-model` (the Operating Model Canvas of Campbell, Gutierrez and Lancelott, with the operating model types of Ross, Weill and Robertson).
- `presentation` compiles PowerPoint (`.pptx`) and PDF slides via LibreOffice. Slide layouts include `title`, `section`, `content`, `two-column`, `image`, `closing`, `timeline`, `cards`, `comparison`, and `appendix` (with `<!-- appendix-index -->` and `A1, A2…` footer numbering). Supports optional `Kicker:` lines above slide titles, `variants: [full, share]` (stripping speaker notes and `<!-- private -->` slides into `draft.share.pptx`/`draft.share.pdf`), material evidence checks, overflow detection measured against the real template font via `fc-match` and Pillow, proportional table columns with Markdown alignment, and native PowerPoint charts (`<!-- chart: bar|column|line|pie -->`).

A project can add `profiles/<type>.yaml` to define a new type or override a
built-in. Project data is deep-merged over the built-in profile of the same name
(or over `generic` for a new type). A profile declares required frontmatter,
DOCX styles and themes, optional `docx.base_docx` (or `base_pptx`) template path,
default template, default formats (`default_formats: [pptx, pdf]`), closing text by language, and the `checks` it enables.
Setting `base_docx` or `base_pptx` allows using a corporate template while preserving its
styling and layouts. Profiles are validated with a pydantic model that
forbids unknown fields; an invalid profile or an unknown `doc_type` fails with the
file and field in the message.
