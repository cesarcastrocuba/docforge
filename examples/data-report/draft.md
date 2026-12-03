---
title: "Cloud Migration Budget"
subtitle: "Fictitious data-bound example"
doc_type: generic
language: en
data:
  costs: data/costs.csv
  project: data/project.yaml
---

# Cloud Migration Budget

Prepared for **{{ project.client }}** ({{ project.reference }}) by {{ project.prepared_by }}.

## Summary

The estimate covers {{ costs | count }} work packages for a total of
{{ costs | sum("amount") | money("EUR") }}. The largest package is
{{ costs | max("amount") | money("EUR") }} and the smallest is
{{ costs | min("amount") | money("EUR") }}.

<!-- table: costs columns="item,amount" headers="Item,Amount" align="left,right" format="amount:money(EUR)" total="amount" -->

## Notes

- All company names and figures in this example are fictitious.
- The CSV and YAML files are hashed into `.build.json`; changing one marks the
  build stale.
- The same table reaches DOCX, PDF, PPTX and TXT unchanged.
