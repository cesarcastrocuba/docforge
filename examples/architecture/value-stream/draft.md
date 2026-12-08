---
title: "Value Stream: Acquire Product"
doc_type: "value-stream"
subtitle: "Stages, stakeholders and enabling capabilities"
value_stream: "Acquire Product"
stakeholder: "Customer"
value: "Product obtained as promised"
version: "1.0.0"
status: "Reviewed"
owner: "Enterprise Architecture Team"
language: "en"
date: "2026-12-08"
data:
  stages: "data/stages.yaml"
document_control:
  version: "1.0.0"
  status: "Reviewed"
  owner: "Enterprise Architecture Team"
  reviewers: ["Architecture Review Board"]
  history:
    - version: "1.0.0"
      date: "2026-12-08"
      author: "Enterprise Architecture Team"
      changes: "Value stream agreed with the business units"
---

# Value Stream Overview {#sec-overview}

Acquire Product is the value stream through which a customer of Larkspur Outfitters, an invented
retailer, gets a product from the first visit to after-sales support. It is triggered by the
customer and ends when the customer has the product as promised: the right item, at the agreed
price, on the agreed date.

<!-- standards -->

# Value Stream Diagram {#sec-diagram}

The stream has five stages. Each stage lists its participating stakeholders, and the business
capabilities that enable it hang below it.

<!-- value-stream-diagram -->

# Value Stream Stages {#sec-stages}

Each stage follows the TOGAF Series Guide value stream stage template: description,
participating stakeholders, entrance and exit criteria and the value item it adds.

<!-- value-stream-stages -->

# Capability Cross-Mapping {#sec-cross_map}

Order Management enables two stages, so a weakness there is felt twice by the customer. The
cross-mapping comes from the level 1 capability map.

<!-- capability-cross-map -->

# Assessment and Opportunities {#sec-assessment}

Customers drop out most often in Place Order, where delivery dates are shown late. Fulfil Order
misses its promised date for about one order in twenty because store stock is not visible in
real time. Both point to Inventory Management, which the click-and-collect programme improves.
