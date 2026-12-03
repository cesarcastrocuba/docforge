---
title: "Phase 10f bed: two cloud roots and a shared broker"
doc_type: generic
language: en
---

Invented content. Three root deployment nodes side by side (two clouds and a
broker vendor), one external system, numbered steps and unnumbered relations.

```diagram
type: deployment
id: fix-two-roots-c4
title: "Parcel tracking during the move"
style: classic
legend: auto
orientation: landscape
nodes:
  - {id: gcp, label: "Google Cloud", technology: "EU region", contains: [project]}
  - {id: project, label: "Tracking project", technology: "Shared VPC", contains: [gke, vpn, dns, registry, secrets]}
  - {id: gke, label: "GKE Autopilot", technology: "Private cluster", contains: [workers]}
  - {id: azure, label: "Microsoft Azure", technology: "Current region", contains: [hub, aks]}
  - {id: hub, label: "Network hub", technology: "Firewall and DNS", contains: [gateway, firewall]}
  - {id: aks, label: "AKS", technology: "Kept at zero replicas", contains: [standby]}
  - {id: broker-env, label: "Broker vendor", technology: "Hosted in Azure", contains: [broker]}
elements:
  - {id: workers, kind: container, label: "Tracking workers", technology: "Containers", description: "Active runtime"}
  - {id: vpn, kind: container, label: "HA VPN", technology: "Cloud VPN", description: "Two tunnels"}
  - {id: dns, kind: container, label: "DNS forwarding", technology: "Cloud DNS", description: "Broker private names"}
  - {id: registry, kind: container, label: "Artifact Registry", technology: "Container images", description: "Mirrors the old registry"}
  - {id: secrets, kind: container, label: "Secret Manager", technology: "Workload identity", description: "Runtime secrets"}
  - {id: gateway, kind: container, label: "VPN gateway", technology: "Active-active", description: "Ends the tunnels"}
  - {id: firewall, kind: container, label: "Hub firewall", technology: "Fixed egress IPs", description: "Inspects traffic"}
  - {id: standby, kind: container, label: "Tracking workers", technology: "Zero replicas", description: "Rollback target"}
  - {id: broker, kind: queue, label: "Event broker", technology: "Private Link", description: "Topics unchanged"}
  - {id: carriers, kind: system, external: true, label: "Carrier APIs", description: "Allowlist the egress IPs"}
relations:
  - {from: workers, to: vpn, label: "Cross-cloud traffic", technology: "TCP", step: 1}
  - {from: vpn, to: gateway, label: "Tunnels", technology: "IPsec, BGP", step: 2}
  - {from: gateway, to: firewall, label: "Inspected", technology: "IP", step: 3}
  - {from: firewall, to: broker, label: "Events", technology: "Private Link", step: 4}
  - {from: firewall, to: carriers, label: "Status calls", technology: "HTTPS", step: 5}
  - {from: standby, to: broker, label: "Same consumer group", technology: "Kafka"}
  - {from: workers, to: dns, label: "Resolves broker names", technology: "DNS"}
  - {from: workers, to: registry, label: "Pulls images", technology: "HTTPS"}
  - {from: workers, to: secrets, label: "Reads secrets", technology: "HTTPS"}
```

```diagram
type: deployment
id: fix-two-roots-cloud
title: "Parcel tracking during the move"
style: cloud
legend: none
orientation: landscape
nodes:
  - {id: gcp, label: "Google Cloud", technology: "EU region", contains: [project], icon: gcp/cloud}
  - {id: project, label: "Tracking project", technology: "Shared VPC", contains: [gke, vpn, dns, registry, secrets], icon: gcp/project}
  - {id: gke, label: "GKE Autopilot", technology: "Private cluster", contains: [workers], icon: gcp/gke}
  - {id: azure, label: "Microsoft Azure", technology: "Current region", contains: [hub, aks], icon: azure/region}
  - {id: hub, label: "Network hub", technology: "Firewall and DNS", contains: [gateway, firewall], icon: azure/virtual-networks}
  - {id: aks, label: "AKS", technology: "Kept at zero replicas", contains: [standby], icon: azure/aks}
  - {id: broker-env, label: "Broker vendor", technology: "Hosted in Azure", contains: [broker]}
elements:
  - {id: workers, kind: container, label: "Tracking workers", technology: "Containers", description: "Active runtime", icon: k8s/pod}
  - {id: vpn, kind: container, label: "HA VPN", technology: "Cloud VPN", description: "Two tunnels", icon: gcp/cloud-vpn}
  - {id: dns, kind: container, label: "DNS forwarding", technology: "Cloud DNS", description: "Broker private names", icon: gcp/cloud-dns}
  - {id: registry, kind: container, label: "Artifact Registry", technology: "Container images", description: "Mirrors the old registry", icon: gcp/artifact-registry}
  - {id: secrets, kind: container, label: "Secret Manager", technology: "Workload identity", description: "Runtime secrets", icon: gcp/secret-manager}
  - {id: gateway, kind: container, label: "VPN gateway", technology: "Active-active", description: "Ends the tunnels", icon: azure/vpn-gateways}
  - {id: firewall, kind: container, label: "Hub firewall", technology: "Fixed egress IPs", description: "Inspects traffic", icon: azure/firewalls}
  - {id: standby, kind: container, label: "Tracking workers", technology: "Zero replicas", description: "Rollback target", icon: k8s/pod}
  - {id: broker, kind: queue, label: "Event broker", technology: "Private Link", description: "Topics unchanged"}
  - {id: carriers, kind: system, external: true, label: "Carrier APIs", description: "Allowlist the egress IPs"}
relations:
  - {from: workers, to: vpn, label: "Cross-cloud traffic", technology: "TCP", step: 1}
  - {from: vpn, to: gateway, label: "Tunnels", technology: "IPsec, BGP", step: 2}
  - {from: gateway, to: firewall, label: "Inspected", technology: "IP", step: 3}
  - {from: firewall, to: broker, label: "Events", technology: "Private Link", step: 4}
  - {from: firewall, to: carriers, label: "Status calls", technology: "HTTPS", step: 5}
  - {from: standby, to: broker, label: "Same consumer group", technology: "Kafka"}
  - {from: workers, to: dns, label: "Resolves broker names", technology: "DNS"}
  - {from: workers, to: registry, label: "Pulls images", technology: "HTTPS"}
  - {from: workers, to: secrets, label: "Reads secrets", technology: "HTTPS"}
```
