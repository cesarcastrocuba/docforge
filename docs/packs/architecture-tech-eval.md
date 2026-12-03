# Technology Evaluation (`tech-eval`)

The `tech-eval` document type provides a deterministic, evidence-backed evaluation framework for comparing multiple technological alternatives against objective criteria before selecting an architectural baseline.

## Standards and Citations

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

## Frontmatter Specification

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

## Data Scoring Matrix (`data/scores.csv`)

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

## Canonical Sections

The document skeleton guides comprehensive evaluation:

1. **Context and Question** (`# Context and Question {#sec-context_and_question}`, required): Background context, architecture drivers, and the precise decision question.
2. **Evaluated Options** (`# Evaluated Options {#sec-options}`, required): Overview and architectural summary of each candidate option.
3. **Criteria and Weights** (`# Criteria and Weights {#sec-criteria_and_weights}`, required): Rationale for selected criteria across ISO 25010 characteristics and assigned weights.
4. **Scoring Matrix** (`# Scoring Matrix {#sec-scoring_matrix}`, required): Contains the `<!-- tech-eval-matrix -->` placeholder, replaced deterministically by DocForge with the computed matrix table.
5. **Sensitivity Analysis** (`# Sensitivity Analysis {#sec-sensitivity_analysis}`, optional): Evaluation of how outcome stability holds up when weights are adjusted.
6. **Recommendation** (`# Recommendation {#sec-recommendation}`, required): Justification of the chosen technology based on matrix results.
7. **Risks and Mitigations** (`# Risks and Mitigations {#sec-risks}`, optional): Adoption challenges, mitigation strategies, and operational caveats.
8. **References** (`# References {#sec-references}`, optional): Official product benchmarks, performance whitepapers, and documentation.

## Generated Content (`<!-- tech-eval-matrix -->`)

Before rendering, DocForge expands `<!-- tech-eval-matrix -->` into a clean Markdown table containing:
- Each criterion, ISO 25010 quality group, and normalized weight percentage.
- Numerical scores per option.
- **Weighted Total** row with the winning total highlighted in **bold**.
- **Rank** row ranking the options from 1st place downwards.
- Full localization: decimal points in English (`4.35`), commas in Spanish (`4,35`).

## Validation Gates and Quality Checks

- `tech_eval_weights_total` (**error**): Criteria weights MUST sum to 100 or 1.0 (with a ±0.05 margin).
- `tech_eval_score_missing` (**error**): Every option MUST receive a score for every criterion.
- `tech_eval_score_range` (**error**): Scores MUST fall within the declared `scale` bounds (e.g. `1-5`).
- `tech_eval_unknown_option` (**error**): The `recommendation` MUST match one of the declared `options`.
- `tech_eval_not_top` (**warning**): Warns if the recommendation is not the highest-scoring option and the recommendation section fails to mention or justify passing over the top-ranked option.
- `tech_eval_adr_unknown` (**error**): When specified, `related_adr` MUST reference an existing ADR in the project.

## CLI Usage

### 1. Scaffold an Evaluation

```bash
uv run docforge new message-broker --type tech-eval --lang en
```

### 2. Compile to PDF and DOCX

```bash
uv run docforge build workspace/tech-eval/message-broker/
```

### 3. Validate Conformance

```bash
uv run docforge validate workspace/tech-eval/message-broker/
```
