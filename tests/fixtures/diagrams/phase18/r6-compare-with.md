# Depot views

Two hand-written blocks of one depot. The second disagrees with the first on a label and on a
line's direction, so the check warns.

```diagram
type: deployment
id: depot-today
title: Depot today
elements:
  - {id: desk, kind: container, label: Front desk, technology: Web app}
  - {id: parcels, kind: container, label: Parcels, technology: Container}
  - {id: store, kind: database, label: Parcel store, technology: PostgreSQL}
relations:
  - {from: desk, to: parcels, label: Books parcels, technology: HTTPS 443}
  - {from: parcels, to: store, label: Stores parcels, technology: PostgreSQL 5432}
```

```diagram
type: deployment
id: depot-target
title: Depot target
compare_with: depot-today
elements:
  - {id: desk, kind: container, label: Counter app, technology: Web app}
  - {id: parcels, kind: container, label: Parcels, technology: Container}
  - {id: store, kind: database, label: Parcel store, technology: PostgreSQL}
relations:
  - {from: desk, to: parcels, label: Books parcels, technology: HTTPS 443}
  - {from: store, to: parcels, label: Feeds parcels, technology: PostgreSQL 5432}
```
