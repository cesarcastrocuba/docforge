# Decisions

Owner decisions for DocForge, numbered `DOC-DEC-NNN`. Decisions that span repositories stay in the
register of the repository that owns them; the site's Decisions page lists the ones that name
DocForge next to this table.

| ID | Status | Decision | Rationale |
| --- | --- | --- | --- |
| DOC-DEC-001 | Approved | Owner decision 2026-12-20 (sites alignment plan, decision D6, "Sí, todo lo recomendado", and the Owner's request of the same day that roadmaps, status and dependencies update themselves): DocForge keeps this register and the site has eight Project pages (Roadmap, Releases, Status, Changelog, Decisions, Contributing, Security, Licences) plus Reference > Dependencies and versions. Every fact on them is read from data at build time: the version, `CHANGELOG.md`, this register, `SECURITY.md` and the installed packages from the checkout; releases, open pull requests and the runs on `main` from GitHub; the roadmap rows from the platform's `roadmap.json`; the pins' latest releases and the users from CoreForge's registry; the decisions that name DocForge from the other registers. Only the decisions and the "What's next" paragraph of `STATUS.md` are written by hand. The site rebuilds on every merge and every six hours. | The Project menu pointed at GitHub and the facts lived only there (22 releases, no changelog, register or roadmap); a page written by hand goes stale the day after. One computation per fact (the platform computes the roadmap once, `PLAT-DEC-011`) keeps the sites in step. |
