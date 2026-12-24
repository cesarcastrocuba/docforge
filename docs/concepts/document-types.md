# Document types and profiles

A document type is a profile: a YAML file that says what a document of that kind
must contain, how it looks and which checks it runs. A draft picks its type with
`doc_type` in its frontmatter; without one it is `generic`.

DocForge ships 51 types in eight packs. A project can add its own types or
change a built-in one without touching the code.

## What a profile decides

| Question | Profile fields | Example |
| --- | --- | --- |
| What must the frontmatter hold? | `required_frontmatter` | A proposal needs `client`, `reference`, `date` and `valid_until` |
| Which sections, in what order? | `sections` (with `required` and a `hint`), `section_order`, `sections_check` | An ADR has the MADR 4.0.0 sections in a strict order |
| Which public standard does it follow? | `standards` | `<!-- standards -->` in a draft names them in one sentence |
| Which checks run? | `checks` (`ats`, `evidence`, `lint`, `language`, `proposal`, `deck`) and `evidence_mode` | A CV runs the evidence and ATS checks |
| How long-document features behave | `cover_page`, `table_of_contents`, `toc_depth`, `section_numbering`, `caption_numbering`, `list_of_figures`, `list_of_tables`, `glossary`, `annexes_from` | A SAD has a cover, contents and numbered captions |
| What it looks like | `default_template`, `docx` (styles and themes), `base_docx` or `base_pptx` | A corporate Word template keeps its own styles |
| Which files it builds | `default_formats` | A presentation builds `pptx` and `pdf` |
| What it is called | `display_title`, `file_label` (per language) | "Architecture Decision Record" on the cover, `ADR` in file names |

Each type has its own page with these facts read from its profile: its sections,
its standards, its checks and its commands. The Document types
page of the Reference menu lists them all by pack.

## The built-in types

| Pack | Types | What they cover |
| --- | --- | --- |
| [Architecture](../packs/architecture/index.md) | 30 | The documents of an architecture practice, from the vision of an initiative to the postmortem of an incident, each following the public standard its profession uses |
| [Security](../packs/security/index.md) | 8 | The documents of a security practice, from the threat model and the control matrix to the detection, the playbook, the exercise and the incident report |
| [AI](../packs/ai/index.md) | 2 | What an AI system does to people, assessed before its use, and what an AI agent may do, for whom and within which limits |
| [Learning](../packs/learning/index.md) | 6 | Flashcards, a quiz, a study guide, a briefing, an executive summary and an infographic built from a handbook's study data (`handbookforge study`), quoting the edition and citing each section |
| [Career](../packs/curriculum/index.md) | `curriculum`, `cover_letter` | A CV and a cover letter, checked for evidence, ATS reading order, style and language |
| [Presentations](../packs/presentation/index.md) | `presentation` | Slides in PowerPoint and PDF, with layouts, speaker notes, variants and overflow checks |
| [Business](../packs/proposal/index.md) | `proposal` | A commercial proposal with a cover, numbered sections and financial checks |
| [Generic](../packs/generic/index.md) | `generic` | Any Markdown to Word and PDF, with no checks of a type; the default |

## The architecture types and their standards

| Type | Standard it follows |
| --- | --- |
| `adr` | MADR 4.0.0 |
| `sad` | arc42 9.1, with an ISO/IEC/IEEE 42010 viewpoints annex and C4 views |
| `rfc` | IETF RFC structure, the PEP 1 lifecycle, RFC 2119 and RFC 8174 keywords |
| `tech-eval` | A weighted decision matrix over ISO/IEC 25010:2023 |
| `tco` | FinOps cost categories, with NPV, ROI and payback |
| `roadmap` | TOGAF ADM phases E and F, on a quarter timeline |
| `arch-review` | SEI ATAM |
| `interface-spec` | ISO/IEC/IEEE 29148, with OpenAPI 3.1 or AsyncAPI 3.0, RFC 9457 and SemVer |
| `principles` | The TOGAF architecture principle template |
| `capability-map` | BIZBOK and TOGAF capability levels 1 to 3, with a heat map |
| `lld` | IEEE 1016-2009 design viewpoints, with generated traceability |
| `readiness` | A production readiness review over the six AWS Well-Architected pillars, after Google SRE |
| `migration-plan` | The AWS 7 Rs per workload, in TOGAF ADM phase F waves |
| `bcdr` | ISO 22301:2019, with the ISO/TS 22317:2021 business impact analysis |
| `arch-vision` | TOGAF 10 ADM phase A, with a power and interest stakeholder map |
| `arch-contract` | The TOGAF Statement of Architecture Work or Architecture Contract |
| `app-portfolio` | Gartner TIME over a TOGAF Application Portfolio Catalog |
| `data-architecture` | DAMA-DMBOK, 2nd edition, revised 2024 |
| `postmortem` | A blameless postmortem after Google SRE (2016, chapter 15 and appendix D) and the 2018 Workbook |
| `reference-arch` | TOGAF 10 building blocks in the Architecture and Solutions Continuum, with a C4 overview |
| `risk-register` | ISO 31000:2018, with the RAID grouping and a likelihood and impact matrix |
| `domain-model` | Domain-Driven Design: bounded contexts, a context map, the Bounded Context Canvas and aggregates |
| `quality-scenarios` | Six-part quality attribute scenarios in an SEI ATAM utility tree over ISO/IEC 25010:2023 |
| `gap-analysis` | The TOGAF gap analysis technique and the Phase E consolidated gaps |
| `value-stream` | The TOGAF Series Guide and BIZBOK value stream, with the capability cross-mapping |
| `tech-debt-register` | The SEI technical debt item of Kruchten, Nord and Ozkaya, with Fowler's quadrant |
| `tech-standards` | The TOGAF Standards Information Base and its lifecycle stages |
| `business-case` | The HM Treasury Five Case Model |
| `api-guidelines` | BCP 14 requirement levels, RFC 9457 problem details and the OpenAPI Specification |
| `operating-model` | The Operating Model Canvas, with the operating model types of Ross, Weill and Robertson |

## The security types and their standards

| Type | Standard it follows |
| --- | --- |
| `threat-model` | STRIDE over a data-flow diagram, with OWASP risk levels |
| `control-matrix` | The ISO/IEC 27001:2022 Statement of Applicability (6.1.3 d, Annex A), mapped to NIST CSF 2.0 |
| `security-requirements` | OWASP ASVS 5.0.0 requirements at a target level |
| `detection-spec` | The Alerting and Detection Strategy framework, with MITRE ATT&CK ids and a Sigma rule |
| `ir-playbook` | NIST SP 800-61 Rev. 3 and ISO/IEC 27035-2:2023 |
| `exercise-plan` | HSEEP 2020 objectives and MSEL, with NIST SP 800-84 |
| `incident-report` | NIST SP 800-61 Rev. 3, with the NIS2 Article 23 and GDPR Articles 33–34 deadlines |
| `disclosure-policy` | ISO/IEC 29147:2018 and 30111:2019, RFC 9116 `security.txt` and CRA Article 14 |

## The AI types and their standards

| Type | Standard it follows |
| --- | --- |
| `ai-impact-assessment` | ISO/IEC 42005:2025, clause 6, with the points of AI Act Article 27(1) |
| `agent-mandate` | The IMDA Model AI Governance Framework for Agentic AI 1.5 and the OWASP Top 10 for Agentic Applications for 2026 |

Following a standard means using its structure and vocabulary; it is not a
certification of conformance.

## Adding or changing a type in a project

1. Create `profiles/<type>.yaml` in the project.
2. Write only the fields that differ. A file named after a built-in type is
   deep-merged over it; a new name is merged over `generic`.
3. Set `doc_type: <type>` in a draft and build it.

```yaml
# profiles/sad.yaml: the built-in SAD with the company's Word template
docx:
  base_docx: templates/company.docx
default_formats: [docx, pdf]
```

Profiles are validated when they load, and unknown fields are refused. An invalid
profile or an unknown `doc_type` stops the build with the file and the field in
the message.
