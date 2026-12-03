---
title: "Architecture Vision: Meridian Global Logistics Platform"
subtitle: "Supply chain orchestration and freight visibility modernisation"
doc_type: "arch-vision"
initiative: "Meridian Global Logistics Modernisation"
sponsor: "David Vance (Chief Supply Chain Officer)"
version: "1.0.0"
status: "Approved"
language: "en"
date: "2026-11-22"
data:
  stakeholders: "data/stakeholders.yaml"
document_control:
  version: "1.0.0"
  status: "Approved"
  owner: "Architecture Review Board"
  reviewers:
    - "Sarah Chen (Chief Architect)"
    - "Marcus Thorne (Lead Infrastructure Architect)"
  approvers:
    - "David Vance (Chief Supply Chain Officer)"
    - "Rebecca Lin (VP Engineering)"
  history:
    - version: "1.0.0"
      date: "2026-11-22"
      author: "Sarah Chen"
      changes: "Approved architecture vision baseline for Phase A"
contact:
  name: "Meridian Architecture Team"
  email: "architecture@meridian-logistics.example.com"
  location: "Rotterdam, Netherlands"
---

# Problem and Opportunity {#sec-problem_and_opportunity}

Meridian Global Logistics operates four legacy consignment tracking engines hosted in regional on-premises facilities. Due to disparate proprietary protocols, cross-border freight manifests experience batch synchronisation delays averaging three hours. Furthermore, third-party logistics (3PL) carriers lack automated event webhooks, forcing operational customer support teams to resolve shipment inquiries manually.

This transformation initiative consolidates disparate regional routing software into an event-driven, cloud-native logistics backbone. By standardising consignment events around CloudEvents schemas and decoupling warehouse telemetry from core transaction ledgers, Meridian gains the capability to offer real-time freight tracking to international enterprise customers and capture high-value multimodal contracts.

<!-- standards -->

# Business Goals and Drivers {#sec-business_goals_and_drivers}

The key business drivers compelling this architecture investment comprise:

- **End-to-End Visibility**: Provide sub-minute consignment tracking across road, maritime, and air freight corridors.
- **Operating Cost Efficiency**: Reduce regional server maintenance expenditures by migrating to managed cloud infrastructure.
- **Ecosystem Interoperability**: Expose standardized OpenAPI 3.1 and AsyncAPI 3.0 interfaces to third-party shipping carriers and port authorities.
- **Rapid Market Expansion**: Enable seamless onboarding of newly acquired freight forwarding subsidiaries within thirty calendar days.

# Scope {#sec-scope}

The architecture vision defines explicit boundaries for the Phase A through Phase D architecture definitions:

- **In-Scope**:
  - Global consignment ledger service and real-time state machine.
  - Multi-tenant partner API gateway supporting OpenAPI 3.1 and AsyncAPI 3.0 event streams.
  - Edge ingestion agents deployed across 24 regional hub distribution centres.
  - Fleet routing telemetry transformation pipelines.
- **Out-of-Scope**:
  - Warehouse robotics hardware and programmable logic controller (PLC) low-level firmware.
  - Corporate employee enterprise resource planning (ERP) payroll subsystems.
  - Custom consumer retail mobile applications.

# Stakeholders and Concerns {#sec-stakeholders_and_concerns}

Stakeholders across business, operational, regulatory, and engineering groups have been analyzed according to the TOGAF Stakeholder Management framework. Their power and interest levels determine the proactive communication and engagement model shown in @tbl-stakeholder-map.

<!-- vision-stakeholder-map -->

# Constraints {#sec-constraints}

Architectural design choices are governed by strict operational and regulatory constraints:

- **Regulatory Compliance**: European Union customs data and GDPR telemetry must reside within EU cloud regions.
- **Legacy Compatibility**: On-premises port terminal automated gate interfaces communicate exclusively via AS2 protocol and EDIFACT messages.
- **Budgetary Ceilings**: Annual cloud operating costs must remain below €1.8M during the first three years of operation.
- **Deployment Downtime**: Core consignment processing must achieve continuous availability with zero scheduled cutover downtime.

# Principles That Apply {#sec-principles_that_apply}

The initiative conforms to five foundational enterprise architecture principles:

1. **Event-First Asynchrony**: Cross-domain status updates communicate via immutable domain events rather than direct point-to-point HTTP requests.
2. **Standardized External Contracts**: Every external carrier touchpoint adheres to open schemas and semantic versioning.
3. **Data Residency and Sovereignty**: Regulated consignment data remains bounded within legal jurisdictions of dispatch and destination.
4. **Resilient Regional Independence**: Regional warehouse sorting operations must survive up to twelve consecutive hours of WAN disconnection.
5. **Security by Default**: Zero-trust identity and mutual TLS (mTLS) protect all internal and partner communications.

# Baseline Architecture Summary {#sec-baseline_architecture}

The baseline architecture consists of four siloed regional database clusters running relational engines on bare-metal servers in Rotterdam, Singapore, Chicago, and São Paulo. Batch jobs synchronise inventory and consignment manifests twice daily via scheduled FTP uploads. If a network disruption occurs, regional dispatch personnel rely on local spreadsheet logs, causing tracking inaccuracies and customer service escalations.

# Target Architecture Vision {#sec-target_vision}

The target architecture establishes an active-active event-driven topology across multi-region cloud clusters. Regional distribution centres stream status telemetry directly to a distributed event log. Ingestion adapters normalize heterogeneous carrier EDI streams into canonical shipment events, which stream into the global routing engine and partner notifications gateway.

```diagram
type: c4-context
id: fig-meridian-target-context
title: "Meridian Global Logistics Target Context"
legend: auto
elements:
  - id: carrier
    kind: person
    label: "Carrier Partner"
    description: "Third-party shipping carriers and fleet operators providing GPS and transit telemetry."
  - id: dispatcher
    kind: person
    label: "Regional Dispatcher"
    description: "Logistics coordinator monitoring warehouse sortation and transit bottlenecks."
  - id: meridian-platform
    kind: system
    label: "Meridian Logistics Backbone"
    description: "Cloud platform orchestrating consignment state and real-time events."
  - id: customs-authority
    kind: system
    external: true
    label: "Customs Authority System"
    description: "Government customs border control declaration and clearance gateway."
relations:
  - from: carrier
    to: meridian-platform
    label: "Publishes transit events"
    technology: "mTLS / Webhooks"
  - from: dispatcher
    to: meridian-platform
    label: "Manages consignments"
    technology: "HTTPS / UI"
  - from: meridian-platform
    to: customs-authority
    label: "Submits electronic manifests"
    technology: "AS2 / EDIFACT"
```

# Value Proposition and KPIs {#sec-value_proposition_and_kpis}

The initiative delivers concrete measurable value to commercial operations and executive stakeholders. The expected operational improvements are tracked against quantified target values in @tbl-meridian-kpis:

| Key Performance Indicator (KPI) | Baseline Architecture | Target Value | Verification Method |
| :--- | :--- | :--- | :--- |
| End-to-end event visibility latency | 180 minutes | < 20 seconds | Synthetic telemetry monitoring |
| Core dispatch service availability | 99.2% | >= 99.95% | Multi-region health probes |
| Carrier partner onboarding time | 45 days | < 5 days | Partner integration portal analytics |
| Regional WAN disconnection tolerance | 0 minutes | >= 12 hours | Edge queue durability testing |
: Operational KPIs and performance targets {#tbl-meridian-kpis}

# Risks and Mitigations {#sec-risks}

Key architecture risks and corresponding mitigation strategies include:

- **Carrier Protocol Diversity**: Heterogeneous partner payloads could lead to schema fragmentation. *Mitigation*: Develop a canonical data model enforced via schema registries and automated CI validation.
- **Cross-Region Cloud Egress Costs**: Continuous streaming across cloud regions may increase operating costs. *Mitigation*: Process filtering and aggregation at regional edge gateways, transmitting only state transitions across regions.
- **Port Authority Interface Delays**: Government customs agencies may delay API modernization. *Mitigation*: Provide legacy AS2/EDI bridges in the integration layer while offering modern REST interfaces.

# Next Steps {#sec-next_steps}

Following the approval of this Architecture Vision, the governance team will proceed with Phase A deliverables:

1. Draft the formal **Statement of Architecture Work** defining scope, funding, and phase deliverables.
2. Form the Architecture Project Team and assign lead domain architects for Event Ingestion and Security.
3. Convene the Architecture Review Board to establish conformance criteria for Phase B (Business Architecture) and Phase C (Information Systems Architecture).
