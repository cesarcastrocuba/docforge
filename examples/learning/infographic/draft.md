---
title: "Identity Architecture at a Glance"
subtitle: "Security Architecture Handbook, edition 1.1.0, chapter 6"
doc_type: "infographic"
study: "study.json"
chapters: [6]
decisions: 0
book: "Security Architecture Handbook"
edition: "1.1.0"
book_url: "https://cesarcastrocuba.github.io/handbook-security-architecture"
language: "en"
date: "2026-12-17"
---

# How to Read It {#sec-about}

Chapter 6 on one sheet, before reading it. Steps, takeaway and decisions come from the book's
`study.json` and link to their sections; the key figures (6.6) were added by hand in the book's words
and numbers.

# The Chapter at a Glance {#sec-figures}

<!-- infographic -->

```diagram
id: fig-consolidation-figures
type: stats
orientation: landscape
title: Consolidating three workforce directories (Section 6.6)
alt: Key figures of the worked example in Section 6.6.
items:
  - value: "16,500"
    label: Workforce identities before
    text: Across three directories.
  - value: "13,800"
    label: People behind them
  - value: "108"
    label: Applications federated
    text: To the cloud identity provider.
  - value: "24"
    label: Legacy applications
    text: On the retained directory.
  - value: "18"
    label: Applications retired
  - value: "22 min"
    label: Leaver deprovisioning
    text: Down from a median of 3 days.
```
