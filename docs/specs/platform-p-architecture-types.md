# Platform P: software and enterprise architecture types

Wave 7. The `architecture` pack covers solution architecture well; this wave adds the
documents and diagrams that the *Software Architecture Handbook* and the *Enterprise
Architecture Handbook* rely on, so that their worked cases can be written with DocForge.

Each template follows the format its standard or framework defines. Where a standard fixes no
document format, the type uses the published template most practitioners use for it and says so.
The rules of Platform K ("Rules for every type", "Tests", "Report") apply unchanged, with one
addition: the new types share `packs/architecture/tabular.py` (data loading, tables, checks) instead
of copying those helpers.

## Batches

| Batch | Types | Diagrams | Standard or template |
| --- | --- | --- | --- |
| 1 | `domain-model`, `quality-scenarios` | `context-map` | DDD (Evans 2003, Vernon 2013), DDD Crew Bounded Context Canvas v5; SEI six-part scenario, ATAM utility tree, ISO/IEC 25010:2023, fitness functions |
| 2 | `gap-analysis`, `value-stream` | layered view (ArchiMate-style), value stream | TOGAF gap analysis matrix; BIZBOK and TOGAF Series Guide value stream stages |
| 3 | `tech-debt-register`, `tech-standards`, `business-case`, Statement of Architecture Work | state machine, class/entity-relationship, module dependencies | SEI technical debt item (Kruchten, Nord and Ozkaya 2019); TOGAF Standards Information Base; HM Treasury Green Book Five Case Model; TOGAF Statement of Architecture Work |
| 4 | `api-guidelines`, `operating-model` | — | RFC 9457, OpenAPI 3.1; Operating Model Canvas (POLISM) |

The Statement of Architecture Work is already one of the two forms of `arch-contract`; batch 3
decides whether it becomes its own type or a fuller form of that one.

## Batch 1

- `domain-model`: contexts, relationships, terms and aggregates in data files; a context catalog,
  the relationship table, one Bounded Context Canvas per context, the ubiquitous language and the
  aggregates are generated, and `<!-- context-map -->` becomes a `context-map` diagram.
- `quality-scenarios`: one data file of scenarios; the utility tree, the six-part scenario tables
  and the fitness functions are generated.
- `context-map`: a new extended diagram type. Like `dataflow`, it is laid out as a C4 diagram and
  drawn with its own boxes (coloured by subdomain type) and pattern labels.
