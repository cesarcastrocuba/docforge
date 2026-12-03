---
title: "Phase 10f bed: nested network with three roots"
doc_type: generic
language: en
---

Invented content. An office root with a nested hub, a resource group nested four
levels deep (group, network, two subnets) with many elements, a vendor root and
an external system; most relations carry a label and a port.

```diagram
type: deployment
id: fix-network-c4
title: "Parcel platform network, test environment"
style: classic
legend: auto
orientation: landscape
nodes:
  - {id: office, label: "Head office", contains: [office-hub, staff]}
  - {id: office-hub, label: "Office hub network", technology: "Routing subnet", contains: [edge]}
  - {id: group, label: "Resource group", technology: "Test", contains: [net, identity, vault, images]}
  - {id: net, label: "Virtual network", technology: "Peered with the office hub", contains: [apps, endpoints]}
  - {id: apps, label: "Application subnet", technology: "Security group: 443, 22, 9092", contains: [api, nodes, cluster, balancer, dns, pe-vault, pe-images]}
  - {id: endpoints, label: "Broker endpoint subnet", technology: "Security group: 443, 9092", contains: [pe-broker]}
  - {id: vendor, label: "Broker vendor", technology: "Test", contains: [link, broker]}
elements:
  - {id: staff, kind: person, label: "Operators and developers", description: "Laptops on the office network"}
  - {id: edge, kind: container, label: "Office firewall", technology: "Azure Firewall", description: "Inspects all traffic"}
  - {id: api, kind: container, label: "Cluster API", technology: "AKS control plane", description: "Management endpoint"}
  - {id: nodes, kind: container, label: "Node pool", technology: "VM scale set", description: "Worker machines"}
  - {id: cluster, kind: container, label: "Tracking cluster", technology: "AKS namespaces", description: "The tracking services"}
  - {id: balancer, kind: container, label: "Internal load balancer", technology: "Azure Load Balancer", description: "Private ingress"}
  - {id: dns, kind: container, label: "Private DNS", technology: "Private DNS zone", description: "Internal names"}
  - {id: pe-vault, kind: container, label: "Private endpoint", technology: "Key Vault", description: "Private access"}
  - {id: pe-images, kind: container, label: "Private endpoint", technology: "Container Registry", description: "Private access"}
  - {id: pe-broker, kind: container, label: "Private endpoint", technology: "Broker", description: "Private access"}
  - {id: identity, kind: container, label: "Managed identity", technology: "Entra ID", description: "Workload identity"}
  - {id: vault, kind: container, label: "Key Vault", technology: "Azure Key Vault", description: "Secrets"}
  - {id: images, kind: container, label: "Container Registry", technology: "Azure Container Registry", description: "Images"}
  - {id: link, kind: container, label: "Private Link service", technology: "Broker vendor", description: "Accepts the endpoint"}
  - {id: broker, kind: queue, label: "Broker cluster", technology: "Private API", description: "Topics and connectors"}
  - {id: carriers, kind: system, external: true, label: "Carrier APIs", description: "Third-party services"}
relations:
  - {from: staff, to: edge, label: "Admin access", technology: "HTTPS 443, SSH 22"}
  - {from: edge, to: api, label: "Cluster management", technology: "HTTPS 443"}
  - {from: edge, to: nodes, label: "Node management", technology: "SSH 22"}
  - {from: balancer, to: cluster, label: "Routes", technology: "TCP"}
  - {from: cluster, to: edge, label: "Egress", technology: "HTTPS 443"}
  - {from: edge, to: carriers, label: "Internet egress", technology: "HTTPS 443"}
  - {from: cluster, to: pe-broker, label: "Events", technology: "HTTPS 443, Kafka 9092"}
  - {from: pe-broker, to: link, label: "Private Link", technology: "TCP"}
  - {from: link, to: broker, label: "Private API", technology: "Kafka"}
  - {from: cluster, to: pe-vault, label: "Secrets", technology: "HTTPS 443"}
  - {from: pe-vault, to: vault, label: "Private Link", technology: "TCP"}
  - {from: cluster, to: pe-images, label: "Images", technology: "HTTPS 443"}
  - {from: pe-images, to: images, label: "Private Link", technology: "TCP"}
  - {from: cluster, to: identity, label: "Workload identity", technology: "HTTPS 443"}
```

```diagram
type: deployment
id: fix-network-cloud
title: "Parcel platform network, test environment"
style: cloud
legend: none
orientation: landscape
nodes:
  - {id: office, label: "Head office", contains: [office-hub, staff], icon: azure/management-groups}
  - {id: office-hub, label: "Office hub network", technology: "Routing subnet", contains: [edge], icon: azure/virtual-networks}
  - {id: group, label: "Resource group", technology: "Test", contains: [net, identity, vault, images], icon: azure/resource-groups}
  - {id: net, label: "Virtual network", technology: "Peered with the office hub", contains: [apps, endpoints], icon: azure/virtual-networks}
  - {id: apps, label: "Application subnet", technology: "Security group: 443, 22, 9092", contains: [api, nodes, cluster, balancer, dns, pe-vault, pe-images], icon: azure/subnet}
  - {id: endpoints, label: "Broker endpoint subnet", technology: "Security group: 443, 9092", contains: [pe-broker], icon: azure/subnet}
  - {id: vendor, label: "Broker vendor", technology: "Test", contains: [link, broker]}
elements:
  - {id: staff, kind: person, label: "Operators and developers", description: "Laptops on the office network"}
  - {id: edge, kind: container, label: "Office firewall", technology: "Azure Firewall", description: "Inspects all traffic", icon: azure/firewalls}
  - {id: api, kind: container, label: "Cluster API", technology: "AKS control plane", description: "Management endpoint", icon: azure/aks}
  - {id: nodes, kind: container, label: "Node pool", technology: "VM scale set", description: "Worker machines", icon: azure/vm-scale-sets}
  - {id: cluster, kind: container, label: "Tracking cluster", technology: "AKS namespaces", description: "The tracking services", icon: azure/aks}
  - {id: balancer, kind: container, label: "Internal load balancer", technology: "Azure Load Balancer", description: "Private ingress", icon: azure/load-balancers}
  - {id: dns, kind: container, label: "Private DNS", technology: "Private DNS zone", description: "Internal names", icon: azure/dns-zones}
  - {id: pe-vault, kind: container, label: "Private endpoint", technology: "Key Vault", description: "Private access", icon: azure/private-link}
  - {id: pe-images, kind: container, label: "Private endpoint", technology: "Container Registry", description: "Private access", icon: azure/private-link}
  - {id: pe-broker, kind: container, label: "Private endpoint", technology: "Broker", description: "Private access", icon: azure/private-link}
  - {id: identity, kind: container, label: "Managed identity", technology: "Entra ID", description: "Workload identity", icon: azure/managed-identities}
  - {id: vault, kind: container, label: "Key Vault", technology: "Azure Key Vault", description: "Secrets", icon: azure/key-vaults}
  - {id: images, kind: container, label: "Container Registry", technology: "Azure Container Registry", description: "Images", icon: azure/container-registries}
  - {id: link, kind: container, label: "Private Link service", technology: "Broker vendor", description: "Accepts the endpoint", icon: azure/private-link-service}
  - {id: broker, kind: queue, label: "Broker cluster", technology: "Private API", description: "Topics and connectors"}
  - {id: carriers, kind: system, external: true, label: "Carrier APIs", description: "Third-party services"}
relations:
  - {from: staff, to: edge, label: "Admin access", technology: "HTTPS 443, SSH 22"}
  - {from: edge, to: api, label: "Cluster management", technology: "HTTPS 443"}
  - {from: edge, to: nodes, label: "Node management", technology: "SSH 22"}
  - {from: balancer, to: cluster, label: "Routes", technology: "TCP"}
  - {from: cluster, to: edge, label: "Egress", technology: "HTTPS 443"}
  - {from: edge, to: carriers, label: "Internet egress", technology: "HTTPS 443"}
  - {from: cluster, to: pe-broker, label: "Events", technology: "HTTPS 443, Kafka 9092"}
  - {from: pe-broker, to: link, label: "Private Link", technology: "TCP"}
  - {from: link, to: broker, label: "Private API", technology: "Kafka"}
  - {from: cluster, to: pe-vault, label: "Secrets", technology: "HTTPS 443"}
  - {from: pe-vault, to: vault, label: "Private Link", technology: "TCP"}
  - {from: cluster, to: pe-images, label: "Images", technology: "HTTPS 443"}
  - {from: pe-images, to: images, label: "Private Link", technology: "TCP"}
  - {from: cluster, to: identity, label: "Workload identity", technology: "HTTPS 443"}
```
