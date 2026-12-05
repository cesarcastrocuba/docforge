---
title: "Online ordering platform"
subtitle: "Technical and commercial proposal"
doc_type: proposal
template: modern
language: en
client: "Example Bakeries"
reference: "HLS-2026-031"
date: "2026-11-16"
valid_until: "2027-01-15"
cover_page: true
table_of_contents: true
section_numbering: true
version_notes: "Sample: invented client and supplier."
---

# Summary

Example Bakeries sells bread and pastries in eight shops and takes orders by
phone. Harbour Lane Software proposes an online ordering platform that lets
customers order for a pickup time, keeps each shop's stock in step with the
orders, and sends each shop its baking list every evening.

The work takes fourteen weeks in three phases, for a fixed price of 86,000 €.

# Context and goals

Phone orders are written on paper, so the shops learn what to bake only when
the phone rings, and about one order in twenty is collected late or not at all.

| Goal | Measure at the end of the project |
| --- | --- |
| Customers order online | Every shop accepts orders for any pickup time in the next seven days |
| Shops bake what was ordered | The baking list reaches each shop by 20:00 the evening before |
| Fewer lost orders | Every order has a confirmation and a reminder by text message |

# Scope

**Included**

- A web shop for customers, in French and English, that works on phones.
- An order service with stock per shop and per pickup slot.
- The evening baking list per shop, as a printable page and an email.
- Text-message confirmations and reminders through the client's existing provider.

**Not included**

- Payment online: customers pay at the shop, as today.
- Delivery to the customer's door.

> [!NOTE]
> Online payment can be added in a second project; the order service
> keeps a payment status from the start so no data has to move later.

# Approach

| Phase | Weeks | What is delivered | Gate |
| --- | --- | --- | --- |
| 1. Discovery | 1–3 | Order flow per shop, stock rules, pickup slots | Client signs the flow |
| 2. Build | 4–11 | Web shop, order service, baking list, messages | Demo in two shops |
| 3. Pilot and roll-out | 12–14 | Pilot in two shops, then all eight | Two weeks without lost orders |

Every change ships with unit, contract and end-to-end tests, and the client's
team sees a working demo every two weeks.

# Team

| Role | Time | Responsibility |
| --- | --- | --- |
| Lead engineer | Full time | Architecture, order service, quality |
| Engineer | Full time | Web shop and messages |
| Designer | Weeks 1–6 | Order flow and screens |
| Project manager | Two days a week | Plan, risks, client contact |

# Price

| Concept | Amount |
| --- | ---: |
| Discovery | 9,000.00 € |
| Build | 61,000.00 € |
| Pilot and roll-out | 16,000.00 € |
| Total | 86,000.00 € |

Prices exclude VAT. Hosting runs on the client's account and is not included;
we estimate it at under 150 € a month for eight shops.

# Assumptions and terms

- The client names one person per shop for the pilot.
- The text-message provider offers an API the platform can call.
- Payment: 30 % at signature, 40 % at the end of phase 2, 30 % at the end of the roll-out.
- This proposal is valid until the date on its cover.
