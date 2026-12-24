---
title: "AI Impact Assessment: Ordering Applications for Social Housing"
subtitle: "Before the first use by the housing office of a fictional city"
doc_type: "ai-impact-assessment"
system: "Application ordering for social housing"
assessment_id: "AIIA-004"
version: "1.1.0"
status: "Approved"
owner: "Head of the housing office"
role: "deployer"
risk_class: "High-risk"
period: "Twelve months from 1 March 2027"
frequency: "Every working day, about 40 applications a day"
fria: "required"
decision: "conditional"
decided_by: "City board for digital services"
valid_until: "2027-12-15"
language: "en"
date: "2026-12-15"
data:
  parties: "data/parties.csv"
  impacts: "data/impacts.csv"
  measures: "data/measures.csv"
document_control:
  version: "1.1.0"
  status: "Approved"
  owner: "Head of the housing office"
  reviewers:
    - "Data protection officer"
    - "Tenants' advice centre"
  approvers:
    - "City board for digital services"
  history:
    - version: "1.0.0"
      date: "2026-10-20"
      author: "Housing office"
      changes: "First version, before the purchase"
    - version: "1.1.0"
      date: "2026-12-15"
      author: "Housing office"
      changes: "Second test, order hidden from the case workers, conditions of the board"
contact:
  name: "Housing office"
  email: "housing@example.com"
  location: "Fictional city"
---

# Summary and Decision {#sec-summary_and_decision}

The housing office of this fictional city receives about 9,800 applications a year and takes eleven weeks to read one. The system reads each application, checks which documents are missing and proposes one of three groups: urgent, complete or incomplete. It gives no score and rejects nobody. People in urgent need would be read in three days instead of eleven weeks, which is the main benefit.

The main harm is an urgent family placed in the wrong group. In the test this happened to 6 of 300 urgent applications, and more often when the application was written in simple or broken language. The board approved the use for one year, with three conditions: a person reads every application, the incomplete group is opened within ten working days, and the use stops when the weekly sample finds more than two urgent cases in a hundred outside the urgent group.

<!-- standards -->

<!-- impact-summary -->

# System and Intended Use {#sec-system_and_use}

The system supports one step of one process: the first reading of an application. It extracts the facts from the form and its attachments, compares them with the published list of urgent situations, and shows the group together with the sentence of the application that led to it. A case worker then reads the application and decides. The allocation of flats is a later step with its own rules, and the system has no part in it.

It is not intended to judge whether a statement is true, to predict whether somebody will pay rent, or to order the applications inside a group. The office compared four alternatives before choosing it.

| Alternative | What it would bring | Why it was not enough |
| --- | --- | --- |
| No AI, two more case workers | Eleven weeks become seven | Urgent cases still wait in the same queue |
| A shorter form without AI | Fewer missing documents | Helps the complete cases, not the urgent ones |
| A score from 0 to 100 | Fastest reading | A number looks exact, and low scores are read last or never |
| Three groups with the reason | Urgent cases read in three days | Chosen, with the conditions of this assessment |

: Alternatives considered {#tbl-alternatives}

# Data and Model {#sec-data_and_model}

The model is a language model hosted by the supplier in the European Union. The city does not train it. The supplier's documentation gives its tests on German, French and English forms and says that handwriting was not tested. The office therefore keeps handwritten applications out of the system.

The office built its own test set: 2,000 applications from 2025, each read by two case workers who did not know the answer of the other. They agreed on 93% of them, and a third person settled the rest. Names, addresses and health details were removed before the test, except where the health detail is the reason for urgency.

# Deployment Environment {#sec-deployment_environment}

The system runs in one office with 14 case workers, on applications in five languages. It is used on every working day, for about 40 applications a day, during a first period of twelve months. Applications on paper are scanned at the counter. When the service is unavailable, applications go to the queue in the order of arrival, which is how the office worked before.

# Affected Parties {#sec-affected_parties}

The office spoke with eleven applicants and with two advisers of the tenants' advice centre, who represent people that seldom write to the city themselves. Nobody asked for faster software. They asked to know that somebody had read their letter, and they wanted to correct a mistake without starting again. Both wishes changed the design: the reply now names the case worker, and a missing document can be sent later without losing the place in the queue.

<!-- affected-parties -->

# Benefits and Harms {#sec-benefits_and_harms}

Severity is judged from the position of the person and not of the city: a severe harm costs somebody their home, health or rights. The matrix shows the harms before any measure.

<!-- impact-matrix -->

<!-- impact-table -->

# Failures and Foreseeable Misuse {#sec-failures_and_misuse}

The most likely failure is quiet. The model misses a sentence such as "we have to be out by Friday" when it stands in the last paragraph of a long letter. The test set contains 60 letters of this kind, and they are run again after every change of the model.

Two misuses are foreseeable. An overloaded team could treat the incomplete group as rejected, and never open it. This is why the age of the oldest unopened application is on the first page of the weekly report. Another department could ask for the groups to plan evictions or inspections. The contract with the supplier and the access rules limit the result to the housing office, and any other use needs its own assessment.

# Human Oversight {#sec-human_oversight}

A case worker reads every application and decides on it. The group is a proposal that decides only the order of reading. Case workers have twelve minutes for an application, they see the sentence behind the proposal, and they can move the application with one click and no explanation. Two team leads were trained by the supplier and may stop the system for everybody.

Oversight is measured. Each week, ten applications with a known error are mixed into the work, and the office counts how many are moved to the right group. In the trial it was 41 of 50.

# Measures, Governance and Complaints {#sec-measures}

<!-- impact-measures -->

If an urgent application is found in the wrong group, it is read on the same day, the applicant is told, and the case goes to the monthly meeting of the office and the data protection officer. The reply says that an AI system proposed the order of reading. Applicants can complain at the counter, by telephone or through the advice centre, and nobody has to prove that the system was wrong. A complaint is answered by a person who did not handle the application, within ten working days.

# Fundamental Rights {#sec-fundamental_rights}

The city is a body governed by public law and the use is high-risk, so Article 27 of the AI Act applies to it. The duty starts on 2 December 2027, and the city answers it before the first use, nine months earlier. The rights at stake are human dignity, non-discrimination, the protection of personal data, the rights of the child and access to housing assistance. The data protection impact assessment DPIA-112 covers the processing of personal data and is not repeated here. The result is notified to the market surveillance authority once the duty applies.

<!-- fria-map -->

# Residual Impact and Approval {#sec-residual_impact}

What remains, in one sentence: up to two urgent applications in a hundred may wait ten working days instead of three, and the weekly sample should find them. The board for digital services accepted this on 15 December 2026, for one year and for this office only. It compared the figure with the present, in which every urgent application waits eleven weeks unless somebody calls. The approval ends on 15 December 2027, or earlier if a condition is broken.

# Monitoring and Review {#sec-monitoring_and_review}

Every assumption of the approval has a measure from the first day.

| Assumption | Measure | The use stops when |
| --- | --- | --- |
| Urgent cases reach the urgent group | Weekly sample of 100 applications | More than 2 in 100 are missed |
| A person reads every application | Share of applications opened before the reply | Below 100% |
| The incomplete group is not a rejection | Age of the oldest unopened application | More than 10 working days |
| Quality is equal for all languages | Missed cases by language, each quarter | One language misses twice the average |

: Assumptions, measures and stop values {#tbl-monitoring}

The assessment is reviewed after six months, and before any change of the model, the form or the list of urgent situations.
