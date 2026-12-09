# Technology Evaluation (`tech-eval`)

The `tech-eval` document type provides a deterministic, evidence-backed evaluation framework for comparing multiple technological alternatives against objective criteria before selecting an architectural baseline.

## Standards

The `tech-eval` type implements established decision-making and software quality standards:

1. **Multi-Criteria Decision Analysis (MCDA)**: Employs the Weighted-Sum Model (WSM) multi-criteria decision method as formulated by Keeney & Raiffa (*Decisions with Multiple Objectives: Preferences and Value Trade-Offs*).
2. **ISO/IEC 25010:2023 Product Quality Characteristics**: Criteria are categorized according to the official [ISO/IEC 25010:2023 SQuaRE (System and Software Quality Requirements and Evaluation)](https://www.iso.org/standard/78176.html) model:
   - Functional Suitability
   - Performance Efficiency
   - Compatibility
   - Interaction Capability (Usability)
   - Reliability
   - Security
   - Maintainability
   - Flexibility (Portability)
   plus operational **Cost** and **Vendor & Community** criteria.

## Frontmatter

```yaml
---
title: "Distributed Message Broker Evaluation"
doc_type: "tech-eval"
question: "Which event streaming broker should we adopt for high-throughput transactional event processing?"
options:                                 # List of evaluated candidate options (required)
  - "Apache Kafka"
  - "RabbitMQ"
  - "AWS SQS/SNS"
scale: "1-5"                             # Scoring scale bounds (default: 1-5)
recommendation: "Apache Kafka"           # Recommended winning option (required)
related_adr: 1                           # Optional resulting or related ADR ID
language: "en"                           # en | es
date: "2026-11-22"
data:
  scores: "data/scores.csv"              # Matrix file containing criterion, group, weight, and scores
---
```

## Data file

### Data Scoring Matrix (`data/scores.csv`)

The data file defines criteria, groupings, weights, and ratings per option:

```csv
criterion,group,weight,Apache Kafka,RabbitMQ,AWS SQS/SNS
Throughput & Latency,Performance Efficiency,0.25,5,3,3
Message Ordering & Replay,Functional Suitability,0.25,5,2,2
Operational Simplicity,Maintainability,0.20,3,4,5
Infrastructure Cost,Cost,0.15,3,4,4
Ecosystem & Tooling,Vendor & Community,0.15,5,4,3
```

Weights can be specified as fractions summing to `1.0` or percentages summing to `100`.

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Context and Question | yes | Background context, technical drivers, and exact evaluation question. |
| 2 | Evaluated Options | yes | Description of the competing technologies or solutions. |
| 3 | Criteria and Weights | yes | Evaluation criteria based on ISO/IEC 25010 plus cost and vendor/community criteria, along with assigned weights. |
| 4 | Scoring Matrix | yes | Multi-criteria weighted scoring matrix with computed totals (marker <!-- tech-eval-matrix -->). |
| 5 | Sensitivity Analysis | no | Robustness check observing how altered weights impact the ranking. |
| 6 | Recommendation | yes | Chosen option and detailed architectural justification. |
| 7 | Risks and Mitigations | no | Identified adoption risks and mitigation strategies. |
| 8 | References | no | Benchmarks, product documentation, and reference links. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

## Generated content

### Generated Content (`<!-- tech-eval-matrix -->`)

Before rendering, DocForge expands `<!-- tech-eval-matrix -->` into a clean Markdown table containing:
- Each criterion, ISO 25010 quality group, and normalized weight percentage.
- Numerical scores per option.
- **Weighted Total** row with the winning total highlighted in **bold**.
- **Rank** row ranking the options from 1st place downwards.
- Full localization: decimal points in English (`4.35`), commas in Spanish (`4,35`).

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `tech_eval_weights_total` | error | Criteria weights MUST sum to 100 or 1.0 (with a ±0.05 margin). |
| `tech_eval_score_missing` | error | Every option MUST receive a score for every criterion. |
| `tech_eval_score_range` | error | Scores MUST fall within the declared `scale` bounds (e.g. `1-5`). |
| `tech_eval_unknown_option` | error | The `recommendation` MUST match one of the declared `options`. |
| `tech_eval_not_top` | warning | Warns if the recommendation is not the highest-scoring option and the recommendation section fails to mention or justify passing over the top-ranked option. |
| `tech_eval_adr_unknown` | error | When specified, `related_adr` MUST reference an existing ADR in the project. |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type tech-eval   # scaffold workspace/tech-eval/<slug>/
uv run docforge build workspace/tech-eval/<slug>/       # Word and PDF
uv run docforge validate workspace/tech-eval/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/tech-eval/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/tech-eval/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
