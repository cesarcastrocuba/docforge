---
title: "Business Capability Map: Northwind Retail Group"
subtitle: "Omnichannel retail capabilities"
doc_type: "capability-map"
scope: "Northwind Retail Group — omnichannel retail operations"
heat: "maturity"
language: "en"
date: "2026-11-22"
data:
  capabilities: "data/capabilities.csv"
document_control:
  version: "1.0"
  status: "Approved"
  owner: "Enterprise Architecture Office"
  reviewers:
    - "Strategy Office"
    - "Technology Governance Board"
  approvers:
    - "Chief Operating Officer"
  history:
    - version: "0.1"
      date: "2026-10-06"
      author: "Ana Torres"
      changes: "First capability inventory"
    - version: "1.0"
      date: "2026-11-22"
      author: "Ana Torres"
      changes: "Heat assessment and application mapping"
---

# Purpose and Scope {#sec-purpose_and_scope}

This map describes the business capabilities of Northwind Retail Group, a
fictitious omnichannel retailer, at levels L1 to L3 as defined by the BIZBOK
Guide and TOGAF. It covers the customer, product and order-to-cash capabilities
of the retail division. Corporate finance, human resources and legal services
sit outside the scope of this version.

<!-- standards -->

# Capability Map {#sec-capability_map}

The map is generated from the capability inventory. Level 1 capabilities are the
three columns; level 2 capabilities are nested inside them and level 3
capabilities sit inside each level 2 box. The colour is the CMMI maturity level
from 1 (initial) to 5 (optimizing).

<!-- capability-map -->

# Capability Definitions {#sec-capability_definitions}

Each capability has one owner and a short list of the applications that support
it. The table and the summary below are generated from the same inventory as the
map, so the two never disagree.

<!-- capability-definitions -->

# Heat Map Analysis {#sec-heat_map_analysis}

Customer experience is defined at level 3 but its maturity is uneven: customer
service reaches level 4, while customer insight is still at level 3. Product and
merchandising is the weakest column at level 2, with catalog management and
product onboarding both initial or repeatable.

Order to cash carries the highest heat. Billing and payments is assessed at level
5 because invoice issuing and payment collection are measured, automated and
continuously improved. Order capture and fulfilment remain at levels 3 and 4,
which is consistent with the manual exceptions recorded in the fulfilment
backlog.

# Application Mapping {#sec-application_mapping}

The customer relationship management platform supports both customer insight and
customer segmentation, which makes it the most shared application in the map.
The warehouse management system covers fulfilment end to end, while the order
management system and the web store split order capture between assisted and
self-service channels.

Two overlaps deserve attention. The enterprise resource planning system appears
in both product and merchandising and order to cash, and the pricing engine is
the only application behind markdown rules. Neither overlap is a defect, but
both raise the cost of change and should be reviewed in the next planning cycle.

# Recommendations {#sec-recommendations}

1. Raise product and merchandising from level 2 to level 3 by standardising the
   product onboarding process and measuring its lead time.
2. Consolidate customer insight and customer segmentation on one data model so
   campaign targeting stops depending on manual extracts.
3. Keep billing and payments as the reference capability for measurement, and
   reuse its control model for invoice issuing across the other divisions.
4. Review the pricing engine dependency before the next markdown season, because
   a single application carries the whole capability.
