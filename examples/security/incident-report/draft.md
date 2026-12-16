---
title: "Security Incident Report: Refund Fraud Through the Support Assistant"
subtitle: "Prompt injection in the customer support assistant, October 2026"
doc_type: "incident-report"
incident_id: "INC-2026-031"
severity: "2 (high)"
incident_status: "closed"
detected_at: "2026-10-14T02:10Z"
aware_at: "2026-10-14T02:25Z"
significant: true
personal_data: true
version: "1.0.0"
owner: "Incident Response"
language: "en"
date: "2026-11-12"
data:
  timeline: "data/timeline.csv"
  notifications: "data/notifications.csv"
document_control:
  version: "1.0.0"
  status: "Approved"
  owner: "Incident Response"
  reviewers:
    - "Security Operations Centre"
    - "Data Protection Office"
  approvers:
    - "Chief Information Security Officer"
  history:
    - version: "1.0.0"
      date: "2026-11-12"
      author: "Incident Response"
      changes: "Final report, sent to the CSIRT as the NIS2 final report"
contact:
  name: "Incident Response"
  email: "incident-response@example.com"
  location: "Madrid, Spain"
---

# Summary {#sec-summary}

On 14 October 2026, between 01:52 and 03:05 UTC, an attacker used the customer support assistant of a fictional online retailer to issue refunds for orders that had been delivered. Messages written to look like instructions to the assistant made it call its refund tool without the checks a human agent applies. 214 refunds were issued before the tool was disabled; all were reversed with the payment provider by 16:00 the same day. The incident is closed.

<!-- standards -->

# Impact {#sec-impact}

The direct loss before reversal was 38,600 euros across 214 orders. Every refund was reversed, so the final loss is the payment provider's fees. The assistant could not issue refunds for 31 hours, and refund requests waited for a human agent: the median wait rose from four minutes to 47. The attacker saw the names and delivery addresses of the 214 orders in the assistant's replies, which made the incident a personal data breach.

# Timeline {#sec-timeline}

Times are in UTC.

<!-- incident-timeline -->

# Detection and Response {#sec-detection_and_response}

The refund anomaly detection compares refunds per hour with the same hour of the previous four weeks and alerted 18 minutes after the rise began. The analyst confirmed that every refund came from the assistant, declared the incident and, following the playbook for misuse of an automated agent, disabled the assistant's refund tool rather than the whole assistant, so customers could still track orders. Eradication was a filter that drops tool-calling instructions found in customer messages and a limit of one refund per conversation, deployed at 09:30.

# Root Cause {#sec-root_cause}

The assistant's refund tool trusted the assistant's own decision. The checks a human agent makes (delivery status, previous refunds, the customer's identity) existed in the agent console, not in the refund service, so a model persuaded by a customer message could skip them. The design review of the assistant had listed prompt injection as a risk, with "model instructions" as the control; no control sat outside the model.

# Notifications {#sec-notifications}

The incident was significant under NIS2 for the retailer's online marketplace, and a personal data breach under the GDPR. Deadlines run from 02:25, when the incident was declared.

<!-- notification-deadlines -->

The GDPR notification was sent 9.5 hours after its 72-hour deadline. The reason, recorded in the notification itself, is that the list of affected customers was only complete once the payment provider confirmed the reversals; the authority received a first notice by phone within the deadline.

# Corrective Actions {#sec-corrective_actions}

| Action | Owner | Due | State |
| --- | --- | --- | --- |
| Move the refund checks into the refund service, whoever calls it | Payments platform | 2026-12-15 | Done |
| Require a human approval for any refund the assistant proposes above 50 euros | Customer service | 2026-11-30 | Done |
| Add prompt injection cases to the assistant's test suite and to the red team plan | AI platform | 2027-01-31 | In progress |
| Write the detection of tool calls from untrusted text as a detection specification | Detection engineering | 2026-12-31 | Done |

: Corrective actions {#tbl-corrective-actions}

# Lessons Learned {#sec-lessons_learned}

The detection worked and the playbook's choice to disable one tool, not the assistant, kept the service up. What did not work was the assumption that a model's instructions are a control: a control has to hold when the model is wrong. The notification deadline was missed because the list of affected people was treated as a precondition; the next report goes out with the best list available and is completed later, as Article 33(4) allows.
