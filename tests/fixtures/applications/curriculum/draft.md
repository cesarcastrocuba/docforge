---
title: "Sam Rivera"
subtitle: "Backend Engineer | Ordering Platforms, Data Pipelines, Testing"
doc_type: "curriculum"
language: "en"
template: "executive"
target_company: "Example Bakeries"
target_role: "Backend Engineer (Ref. 4711)"
max_pages: 2
version_notes: "Fictitious fixture for regression tests; no real person or company."
contact:
  location: "Lyon, France"
  phone: "+33 1 00 00 00 00"
  email: "sam.rivera@example.com"
  linkedin: "linkedin.com/in/sam-rivera-example"
---

## Profile

Backend engineer with **eight years building ordering and delivery systems** for small food businesses. Builds services that take an order from a web shop to the oven and the delivery van, and writes the tests that keep them honest. Works in small teams that own their services end to end.

## Core Competencies

- **Service design:** Order, stock and delivery services with clear interfaces and small, well-named modules.
- **Data pipelines:** Nightly and streaming jobs that move orders, stock and sales figures into reports.
- **Testing:** Unit, contract and end-to-end tests, run on every change.
- **Working with bakers:** Turning a shop owner's request into a change that ships the same week.

## Professional Experience

### Bread & Co Online | Backend Engineer
Lyon, France | April 2021 – Present

Owns the ordering backend for twelve invented bakeries, with the shop managers and two other engineers.

- **Built the pre-order service** that lets customers reserve bread for a pickup time, with reminders by text message.
- **Rebuilt the stock sync** between the shops and the central kitchen, cutting sold-out surprises at opening time.
- **Wrote the contract tests** shared by the web shop and the delivery app.
- Keeps the on-call runbook and the service diagrams up to date.
- Stack: Python, PostgreSQL, Redis, Docker, GitHub Actions.

### Corner Deli Software | Developer
Lyon, France | September 2018 – March 2021

Developer on a point-of-sale add-on for delis and cafés.

- Built the loyalty-card feature used by forty invented cafés.
- **Halved checkout time** at the till by caching the product list on each device.
- Moved the nightly sales export from spreadsheets to a scheduled job with alerts.
- Stack: Python, SQLite, Flask, REST APIs.

### Earlier Career

- **Market Stall Apps | Junior Developer | France | 2016–2018:** Small web shops for market traders (PHP, MySQL).

## Selected Projects

- **Pickup slots:** A booking calendar that spreads pre-orders across the morning so the ovens are never idle and the queue at the counter stays short. Built with the shop managers over six weeks, released shop by shop, with a switch to turn it off per shop.
- **Allergen labels:** Generated shelf and box labels from the recipe database, so a change to a recipe updates every label the same day. Added a check that refuses to print a label whose allergen list is older than the recipe.
- **Delivery rounds:** A nightly job that groups delivery orders into rounds by postcode and van size, and prints the driver's sheet. Cut the time the dispatcher spent planning rounds from an hour to ten minutes.
- **Sales dashboard:** A small dashboard of sales by shop, product and hour, fed by the nightly export, that the owners read every Monday morning.
- **Offline till:** Made the point-of-sale add-on keep selling when the café's internet drops, and sync the sales when it comes back, without double counting.

## Open Source and Community

- Maintains a small library for parsing French bank transfer files, used by two invented accounting tools.
- Gives a yearly talk at a local meetup about testing services that talk to payment providers.
- Mentors two junior developers through an invented apprenticeship programme.

## Tools and Methods

- **Design:** C4 diagrams, sequence diagrams, short design notes before code.
- **Integration:** REST APIs, webhooks, message queues.
- **Delivery:** Trunk-based development, feature flags, continuous integration.

## Education & Languages

- **Bachelor's Degree in Computer Science**, Example University | 2012–2016
- **French:** Native · **English:** Fluent (C1)
