---
title: "Agent Mandate: Matching Supplier Invoices"
doc_type: "agent-mandate"
agent: "Invoice matching agent"
mandate_id: "AM-003"
version: "1.0.0"
status: "Approved"
task: "Compare each supplier invoice with its order and its delivery note, and release the invoices that match"
principal: "Accounts payable of a fictional distributor"
owner: "Head of accounts payable"
identity: "agent-invoice-matching"
off_switch: "Head of accounts payable, shift lead of accounts payable, IT operations"
fallback: "Employees match the invoices by hand, in the order of their due date"
valid_from: "2027-01-11"
valid_until: "2027-07-10"
approved_by: "Finance director, 14 December 2026"
max_pages: 3
language: "en"
date: "2026-12-14"
data:
  actions: "data/actions.csv"
  limits: "data/limits.csv"
  effects: "data/effects.csv"
---

# Task and Principal {#sec-task_and_principal}

The agent reads about 900 invoices a week. It releases those that match and prepares the rest for an employee.

<!-- mandate-card -->

# Permitted Actions {#sec-permitted_actions}

<!-- mandate-actions -->

# Limits {#sec-limits}

The limits hold in the payment gateway, which refuses the call. The agent cannot read or change them.

<!-- mandate-limits -->

# Prohibited Actions {#sec-prohibited_actions}

<!-- mandate-prohibited -->

# Handover and Approval {#sec-handover_and_approval}

An invoice goes to an employee when a limit is reached, when price or quantity differ by more than 2%, or when the invoice comes from a new supplier. The employee sees the invoice, the order, the delivery note and the difference in one view. If nobody answers within two working days, the shift lead receives it. Nothing is released by silence.

# Effects on Others {#sec-effects_on_others}

<!-- mandate-effects -->

# Off Switch and Fallback {#sec-off_switch}

Each of the three roles may stop the agent without asking first. Released invoices are not paid until the evening run, so tasks in progress are held and checked by an employee. The stop is exercised twice a year. The exercise of 3 December 2026 took six minutes.

# Validity and Withdrawal {#sec-validity_and_withdrawal}

The mandate holds for six months. It ends early when the model or a tool changes, until the 400 test invoices have been run again. It falls back to proposals only when the weekly sample of 50 invoices finds more than one wrong release. The owner decides on a renewal with the figures of the period.

<!-- standards -->
