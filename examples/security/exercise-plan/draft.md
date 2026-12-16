---
title: "Exercise Plan: Misuse of the Customer Support Assistant"
subtitle: "Tabletop exercise for the incident response team"
doc_type: "exercise-plan"
exercise_type: "tabletop"
scenario: "An attacker makes the support assistant issue refunds"
exercise_date: "2026-12-10"
version: "1.0.0"
status: "Approved"
owner: "Exercise director, Incident Response"
language: "en"
date: "2026-11-25"
data:
  objectives: "data/objectives.csv"
  injects: "data/injects.csv"
document_control:
  version: "1.0.0"
  status: "Approved"
  owner: "Incident Response"
  approvers:
    - "Head of Security Operations"
  history:
    - version: "1.0.0"
      date: "2026-11-25"
      author: "Incident Response"
      changes: "Plan for the December tabletop"
contact:
  name: "Incident Response"
  email: "incident-response@example.com"
  location: "Madrid, Spain"
---

# Overview {#sec-overview}

This tabletop exercise tests how the incident response team of a fictional retailer handles misuse of its customer support assistant, two months after a real incident of the same kind. It lasts two hours, on 10 December 2026, and involves the people who would respond for real. It tests decisions and communication, not systems: nothing is changed in production.

<!-- standards -->

# Objectives and Capabilities {#sec-objectives_and_capabilities}

Each objective is one that the team can meet or miss during the session, so the evaluators can judge it from what they see and hear.

<!-- exercise-objectives -->

# Scenario {#sec-scenario}

At 01:50 on a weekday, refunds issued by the support assistant start to rise. Participants know only what the first inject tells them; the controllers hold the rest. The scenario follows the October incident closely enough to test the changes made since, and differs in the press inquiry, which did not happen in October.

# Participants and Roles {#sec-participants_and_roles}

| Role | Who | What they do |
| --- | --- | --- |
| Players | Incident manager, SOC analyst, AI platform engineer, communications lead, data protection officer | Respond as they would in a real incident |
| Facilitator | Exercise director | Runs the session and keeps time |
| Controllers | Two members of the security team | Deliver the injects and answer questions in role |
| Evaluators | One per objective | Record what the players do against the criteria |
| Observers | Head of security operations | Watch; do not take part |

: Exercise roles {#tbl-exercise-roles}

# Schedule and Injects {#sec-schedule_and_injects}

The controllers deliver each inject at its time from the start of the session, by message in the exercise channel.

<!-- msel -->

<!-- objective-coverage -->

# Evaluation {#sec-evaluation}

Each evaluator records, for their objective, what the players decided, when and on what information, and whether the criterion was met. The facilitator collects the notes at the hot wash, before anyone leaves.

# Logistics {#sec-logistics}

The session runs in the incident room with the incident channel cloned into an exercise channel. Players use their usual tools in read-only mode.

# Safety and Ground Rules {#sec-safety_and_ground_rules}

Every message in the exercise starts with "EXERCISE". Nothing is changed in production. If a real incident starts, anyone may say "real world" and the facilitator stops the exercise at once. Players act on what they know; the controllers never reveal later injects.

# After-Action Review {#sec-after_action_review}

A hot wash follows the session for 20 minutes. The exercise director writes the after-action report within ten working days, with an improvement plan whose items each have an owner and a date, and the incident manager updates the playbooks it touches.
