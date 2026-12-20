# Changelog

Notable changes to DocForge. Each release's notes are on its
[GitHub release](https://github.com/cesarcastrocuba/docforge/releases); the site's Changelog page
shows them after the changes below, which are not released yet.

## Unreleased

### Added

- The site's Project pages are generated from data at every build (`DOC-DEC-001`): Roadmap,
  Releases, Status, Changelog, Decisions, Security and Licences, on the site instead of GitHub,
  and Reference > Dependencies and versions (pinned forges, packages, licences, the repositories
  that use DocForge). `python -m docforge.docsite fetch-project` gathers the network facts; the
  site rebuilds every six hours.
- This changelog, `STATUS.md` and the decision register (`docs/decisions.md`).
- Get started has its own pages: What is DocForge, Install, Quickstart (a first ADR from draft to
  release, and the first command of all seven packs), FAQ and Troubleshooting (what
  `unresolved_placeholders`, `stale_artifact` and the other common messages mean), with a menu in
  the top bar.

### Changed

- The site's menu follows the common template of the forge sites: Get started, Packs, Guides,
  Examples, Reference, Project, with an icon on every item; guides are grouped (Writing,
  Publishing, Automation, Extending) and every sample has its page under Examples.
