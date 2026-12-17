---
title: "Identity Architecture at a Glance"
subtitle: "Security Architecture Handbook, edition 1.1.0, chapter 6"
doc_type: "infographic"
study: "study.json"
chapters: [6]
decisions: 1
book: "Security Architecture Handbook"
edition: "1.1.0"
book_url: "https://cesarcastrocuba.github.io/handbook-security-architecture"
language: "en"
date: "2026-12-17"
---

# How to Read It {#sec-about}

Chapter 6 of the *Security Architecture Handbook*, edition 1.1.0, drawn for a reader who wants the
chapter on one page before reading it. The steps, the cycle and the comparison are generated from
`study.json` (written in the book with `handbookforge study --edition 1.1.0`) and quote the book;
each box links to its section. The pyramid and the key figures below them were added by hand from
Sections 6.2.2 and 6.6, in the book's words and numbers.

# The Chapter at a Glance {#sec-figures}

<!-- infographic -->

## From the Sections

```diagram
id: fig-aal-pyramid
type: pyramid
title: Authenticator assurance levels (Section 6.2.2)
alt: AAL3 at the top, AAL2 in the middle and AAL1 at the base, as Section 6.2.2 describes them.
items:
  - label: AAL3
    text: Multi-factor with a phishing-resistant, hardware-bound cryptographic authenticator.
  - label: AAL2
    text: Multi-factor; a phishing-resistant option must be offered.
  - label: AAL1
    text: Single-factor authentication.
```

```diagram
id: fig-consolidation-figures
type: stats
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
