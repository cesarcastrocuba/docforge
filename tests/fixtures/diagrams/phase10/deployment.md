# Deployment during a cloud move

```diagram
type: deployment
id: fig-deployment
title: "Production during the move"
legend: auto
nodes:
  - {id: target, label: "Target cloud", technology: "EU region, landing zone", contains: [cluster]}
  - {id: cluster, label: "Managed Kubernetes", technology: "Private, regional", contains: [services]}
  - {id: source, label: "Current cloud", technology: "Same region as today", contains: [hub, old]}
  - {id: hub, label: "Network hub", technology: "Central firewall, DNS", contains: [firewall]}
  - {id: old, label: "Old cluster", technology: "Scaled to zero until cutover", contains: [rollback]}
  - {id: streaming, label: "Managed streaming", technology: "Provider environment", contains: [topics]}
elements:
  - {id: services, kind: container, label: "Order services", technology: "Same images, autoscaled", description: "Active runtime"}
  - {id: firewall, kind: system, label: "Hub firewall", description: "Same public egress IPs"}
  - {id: rollback, kind: container, label: "Order services", technology: "Zero replicas", description: "Warm rollback"}
  - {id: topics, kind: queue, label: "Event cluster", technology: "Private endpoint", description: "Topics and connectors, unchanged"}
  - {id: partners, kind: system, external: true, label: "Partner services", description: "Allowlist the hub IPs"}
relations:
  - {from: services, to: firewall, label: "VPN tunnels, BGP, DNS forwarding"}
  - {from: firewall, to: topics, label: "Private endpoint"}
  - {from: firewall, to: partners, label: "HTTPS egress"}
  - {from: rollback, to: topics, label: "Same consumer group"}
```
