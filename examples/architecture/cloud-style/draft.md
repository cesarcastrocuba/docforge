---
title: "Cloud style: Fictional Order Platform"
subtitle: "The same deployment drawn as a C4 diagram and as a vendor cloud architecture"
doc_type: generic
language: en
---

# Two looks from one model

The two figures below describe the same fictional deployment. The first is the
C4 deployment diagram; the second is the same source with `style: cloud`, the
vendor architecture look. Both read from one model, so the elements, groups and
relations never drift apart.

The cloud figure names Azure group and service icons. With only the committed
`generic` pack synced, those icons fall back to DocForge's generic ones and the
build warns that the Azure pack is not installed; the figure still builds and
the group frames keep the published Azure frame colours.

## C4 deployment diagram

```diagram
type: deployment
id: fig-cloud-order-outline
title: "Deployment: Fictional Order Platform"
style: outline
legend: auto
orientation: landscape
layout: grid
elements:
  - {id: staff, kind: person, label: "Store associate", description: "Places and tracks orders", at: [0, 0]}
  - {id: gateway, kind: container, label: "API gateway", technology: "Azure Application Gateway", description: "TLS ingress and routing", icon: azure/application-gateways, at: [0, 1]}
  - {id: orders, kind: container, label: "Order service", technology: "Azure Kubernetes Service", description: "Validates and stores orders", icon: azure/aks, at: [0, 2]}
  - {id: db, kind: database, label: "Orders database", technology: "Azure SQL Database", description: "System of record", icon: azure/azure-sql, at: [1, 1]}
  - {id: queue, kind: queue, label: "Order events", technology: "Azure Service Bus", description: "Outbox to downstream services", icon: azure/service-bus, at: [1, 2]}
nodes:
  - {id: region, label: "West Europe", technology: "Azure region", contains: [vnet], icon: azure/region}
  - {id: vnet, label: "Order VNet", technology: "10.20.0.0/16", contains: [app-subnet, data-subnet], icon: azure/virtual-networks}
  - {id: app-subnet, label: "App subnet", technology: "10.20.1.0/24", contains: [gateway, orders], icon: azure/subnet}
  - {id: data-subnet, label: "Data subnet", technology: "10.20.2.0/24", contains: [db, queue], icon: azure/subnet}
relations:
  - {from: staff, to: gateway, label: "Submits orders", technology: HTTPS, step: 1}
  - {from: gateway, to: orders, label: "Routes requests", technology: HTTP, step: 2}
  - {from: gateway, to: db, label: "Writes orders", technology: TDS, step: 3}
  - {from: orders, to: queue, label: "Publishes events", technology: AMQP, step: 4}
```

## The same deployment in cloud style

```diagram
type: deployment
id: fig-cloud-order-cloud
title: "Deployment: Fictional Order Platform"
style: cloud
legend: none
orientation: landscape
layout: grid
elements:
  - {id: staff, kind: person, label: "Store associate", description: "Places and tracks orders", at: [0, 0]}
  - {id: gateway, kind: container, label: "API gateway", technology: "Azure Application Gateway", description: "TLS ingress and routing", icon: azure/application-gateways, at: [0, 1]}
  - {id: orders, kind: container, label: "Order service", technology: "Azure Kubernetes Service", description: "Validates and stores orders", icon: azure/aks, at: [0, 2]}
  - {id: db, kind: database, label: "Orders database", technology: "Azure SQL Database", description: "System of record", icon: azure/azure-sql, at: [1, 1]}
  - {id: queue, kind: queue, label: "Order events", technology: "Azure Service Bus", description: "Outbox to downstream services", icon: azure/service-bus, at: [1, 2]}
nodes:
  - {id: region, label: "West Europe", technology: "Azure region", contains: [vnet], icon: azure/region}
  - {id: vnet, label: "Order VNet", technology: "10.20.0.0/16", contains: [app-subnet, data-subnet], icon: azure/virtual-networks}
  - {id: app-subnet, label: "App subnet", technology: "10.20.1.0/24", contains: [gateway, orders], icon: azure/subnet}
  - {id: data-subnet, label: "Data subnet", technology: "10.20.2.0/24", contains: [db, queue], icon: azure/subnet}
relations:
  - {from: staff, to: gateway, label: "Submits orders", technology: HTTPS, step: 1}
  - {from: gateway, to: orders, label: "Routes requests", technology: HTTP, step: 2}
  - {from: gateway, to: db, label: "Writes orders", technology: TDS, step: 3}
  - {from: orders, to: queue, label: "Publishes events", technology: AMQP, step: 4}
```

The cloud figure has no C4 key: the icon labels name every icon, and the
numbered key explains the four steps under the figure.
