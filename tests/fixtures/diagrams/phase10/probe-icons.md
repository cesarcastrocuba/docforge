---
title: "Phase 10d icon probe"
subtitle: "Synthetic icons only"
doc_type: generic
language: en
icon_theme: demo
---

# Icons in C4 shapes

Two synthetic icons stand in for a vendor pack: one square and one wide. The
first element names its icon, the second gets it from the theme through its
technology, and the third opts out with `icon: none`. The boundary carries its
own 16 pt icon in the header.

```diagram
type: c4-container
id: fig-icons-container
title: "Orders: icons above the label"
legend: auto
icon_theme: demo
elements:
  - {id: web, kind: container, label: "Customer web app", technology: "Kubernetes", description: "Renders the catalogue", icon: demo/alpha}
  - {id: orders, kind: container, label: "Order service", technology: "PostgreSQL", description: "Validates and stores orders"}
  - {id: batch, kind: container, label: "Batch importer", technology: "Go", description: "No vendor icon by design", icon: none}
  - {id: db, kind: database, label: "Orders database", technology: "SQL", description: "System of record"}
boundaries:
  - {id: platform, label: "Platform", contains: [web, orders, db], icon: demo/beta}
relations:
  - {from: web, to: orders, label: "Submits orders", technology: HTTPS}
  - {from: orders, to: db, label: "Reads and writes", technology: SQL}
  - {from: batch, to: orders, label: "Imports", technology: CSV}
```

# Icons in a deployment node

The deployment node draws its icon before the header label; the element inside
draws the square icon above its own label.

```diagram
type: deployment
id: fig-icons-deployment
title: "Orders: deployment"
legend: auto
icon_theme: demo
elements:
  - {id: orders, kind: container, label: "Order service", technology: "PostgreSQL", description: "Two replicas"}
nodes:
  - {id: region, label: "Primary region", technology: "Kubernetes", contains: [orders], icon: demo/alpha}
relations: []
```
