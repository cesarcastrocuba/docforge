---
title: "Order Service Platform Migration"
subtitle: "Moving order processing from stateful VMs to managed Kubernetes"
author: "Platform Architecture Team"
doc_type: "presentation"
language: "en"
template: "modern"
date: "2026-11-20"
topic: "Order service moves from VMs to Kubernetes"
variants:
  - full
  - share
  - condensed
sources: "sources.yaml"
---

<!-- layout: title -->
Kicker: Architecture review
# Order Service Platform Migration
Moving order processing from stateful VMs to managed Kubernetes

Note:
Frame the objective in thirty seconds: replace manual VM releases with declarative container rollouts while keeping the existing relational database and message broker intact during cutover.

---

<!-- layout: section -->
# Choosing the runtime

Three options, compared on toil, control and the work to move

---

<!-- layout: cards -->
Kicker: Runtime options
# Managed Kubernetes balances operational control and team toil

## Dedicated VMs
- Familiar deployment scripts
- Manual OS patching every month
- Slow horizontal scaling under peak load

## Managed Kubernetes {.highlight}
- Declarative GitOps rollouts with fast rollback
- Pod autoscaling driven by queue depth
- Managed control plane and automated node upgrades

## Serverless Containers
- Zero idle compute cost between bursts
- Request execution limits hurt long consumers
- Requires refactoring stateful connection pools

Note:
Walk through the three candidate runtimes. Managed Kubernetes wins because the order worker consumes continuous broker partitions and already ships as an OCI image.

---

<!-- layout: comparison -->
Kicker: Trade-off matrix
# Container orchestration removes VM toil without rewriting the worker

| Criterion | Dedicated VMs | Managed Kubernetes | Serverless Containers |
| :--- | :--- | :--- | :--- |
| Continuous queue consumers | Native | Native | Poor fit |
| **Operational toil** | High: manual patching | Low: managed nodes | Lowest |
| Rollback speed | Minutes via scripts | Seconds via GitOps | Seconds |
| Verdict {.highlight} | Retire after cutover | Recommended target | Revisit for batch jobs |

Note:
Emphasize the two highlighted rows: operational toil drops immediately and the final verdict keeps serverless as a future option for sporadic batch jobs only.

---

<!-- layout: section -->
# Moving in waves

Ten weeks to cut over, then a gated optimization phase

---

<!-- layout: timeline -->
Kicker: Delivery schedule
# Overlapping waves complete the migration inside ten weeks

- Assess | W1–2 | gate G1: workload inventory, dependency map [@migration-plan]
- Platform | W2–5 | gate G2: cluster baseline, GitOps pipelines [@migration-plan]
- Cutover | W4–8 | gate G3: canary consumers, progressive shift [@migration-plan]
- Retire | W8–10 | gate G4: VM decommission, runbook handover [@migration-plan]

Note:
Highlight the intentional overlap between Platform and Cutover: lower environments move in week four while production hardening finishes in week five.

---

<!-- layout: timeline -->
Kicker: Post-cutover roadmap
# Cost and storage optimization follow as a separate gated phase

- Stabilize | Q1 | gate G1: baseline latency, error budgets
- Migrate | Q2 | gate G2: stateless workers on Kubernetes
- Optimize | after Q2 | gate G3: database read replicas, FinOps

Note:
Keeping database changes outside the initial move protects the cutover window and keeps every step reversible.

---

<!-- layout: appendix -->
# Appendix
Supporting topology and rehearsal checklists

<!-- appendix-index -->

Note:
Use the appendix slides only when reviewers ask about container boundaries or internal cutover rehearsals.

---

<!-- layout: content -->
Kicker: Appendix · Target topology
# Order workers run in Kubernetes while persistence stays untouched

```diagram
type: c4-container
layout: auto
direction: LR
title: Order service target container view
elements:
  - id: buyer
    kind: person
    label: Retail buyer
    description: Places orders online
  - id: worker
    kind: container
    label: Order worker
    technology: Go, Kubernetes
    description: Validates and fulfils orders
  - id: db
    kind: database
    label: Orders DB
    technology: PostgreSQL
    description: Stores order state
boundaries:
  - id: k8s
    label: Kubernetes cluster
    contains: [worker]
relations:
  - from: buyer
    to: worker
    label: Submits orders
    technology: HTTPS
  - from: worker
    to: db
    label: Persists state
    technology: TLS
```

Note:
Only the order worker moves into the Kubernetes boundary; RabbitMQ and PostgreSQL remain in place so consumer groups can shift pod by pod.

---

<!-- layout: cards -->
<!-- private -->
Kicker: Internal rehearsal notes
# Internal cutover staffing and abort triggers

## On-call rotation
- Primary platform engineer on bridge
- Database administrator on standby

## Abort triggers {.highlight}
- Queue lag grows continuously across two intervals
- Dead-letter queue receives unexpected schema errors

Note:
Internal-only slide omitted from the external share deck.
