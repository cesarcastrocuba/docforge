---
title: "Incident Response Playbook: Customer Account Takeover"
subtitle: "From the first suspicious sign-in to the post-incident review"
doc_type: "ir-playbook"
playbook_id: "PB-03"
scenario: "Takeover of a customer account in the online store"
version: "1.1.0"
status: "Approved"
owner: "Incident Response"
review_date: "2027-05-31"
language: "en"
date: "2026-11-20"
data:
  steps: "data/steps.csv"
document_control:
  version: "1.1.0"
  status: "Approved"
  owner: "Incident Response"
  reviewers:
    - "Security Operations Centre"
    - "Customer Service"
  approvers:
    - "Head of Security Operations"
  history:
    - version: "1.1.0"
      date: "2026-11-20"
      author: "Incident Response"
      changes: "Added the order hold and the privacy assessment after the October exercise"
contact:
  name: "Incident Response"
  email: "incident-response@example.com"
  location: "Madrid, Spain"
---

# Scope and Trigger {#sec-scope_and_trigger}

This playbook handles the takeover of one or more customer accounts in the online store of a fictional retailer: someone other than the customer signs in and uses the account. It starts when the identity provider raises the alert "successful sign-in after repeated failures from a new device and country", when a customer reports orders they did not place, or when customer service sees an address change the customer denies.

<!-- standards -->

It does not cover staff accounts, which follow the privileged access playbook, nor fraud with a stolen payment card on a guest checkout, which the payments team handles. A takeover that spreads to more than 20 accounts from the same source becomes a credential-stuffing incident and moves to that playbook at step S-03.

# Severity and Escalation {#sec-severity_and_escalation}

A single account with no order placed is severity 4 and stays with the Security Operations Centre. An account that placed orders, changed its delivery address or added a payment card is severity 3, and the incident manager on call is paged. More than 20 accounts, or any account of a member of staff, is severity 2: the head of security operations is told within one hour and the privacy officer joins the incident.

Escalation follows the severity, never the time of day. When the analyst is unsure between two levels, the higher one applies until the analysis in S-02 and S-03 says otherwise.

# Roles and Contacts {#sec-roles_and_contacts}

| Role | Who | How to reach them |
| --- | --- | --- |
| Incident manager | On-call incident manager | Paging rota "IR-primary" |
| SOC analyst | Analyst on shift | SOC queue |
| Identity operations | On-call identity engineer | Paging rota "IAM" |
| Order operations | Fulfilment duty manager | Order operations channel |
| Customer service | Team lead on shift | Customer service channel |
| Privacy officer | Data protection office | Privacy request form; phone for severity 2 |

: Roles and contacts {#tbl-roles}

# Response Steps {#sec-response_steps}

The steps run in phase order; steps in the same phase may run in parallel. Target times run from the alert unless the step says otherwise.

<!-- playbook-steps -->

<!-- playbook-owners -->

# Decision Points {#sec-decision_points}

Three decisions shape the response. The first, in S-02, is whether the account was used: an address or card change means the attacker acted and the customer is contacted. The second, in S-03, is whether this is one account or many; the threshold of 20 accounts from one source is set from last year's incidents, where every real campaign passed it within an hour. The third, in S-09, is whether personal data reached the attacker, which the privacy officer decides, not the responders.

# Communication {#sec-communication}

The customer hears from us through the e-mail address and phone number on the account before the attacker changed them, never through a new contact the attacker may control. Messages say what happened, what we did and what the customer should do, and never ask for a password. Internal updates go to the incident channel every hour during severity 2 and at the start and the end of severity 3.

# Evidence Handling {#sec-evidence_handling}

Before revoking sessions, the analyst exports the sign-in log and the audit events of the account, because revocation and the password reset overwrite the session records. Exports are stored in the incident case with their hash, and only the incident manager may share them outside the security team.

# Recovery and Closure {#sec-recovery_and_closure}

Service returns when the customer has signed in with the new password and confirmed the address and the cards. Held orders are cancelled or released on the customer's word. The incident manager closes the incident when every step has its evidence and the privacy decision is recorded.

# Post-Incident Review {#sec-post_incident_review}

Every severity 2 and 3 incident has a review within ten working days. The review checks the target times, the decisions and the evidence, and changes this playbook when a step was missing or late. The last review added the order hold (S-05).
