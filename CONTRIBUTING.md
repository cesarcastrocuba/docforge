# Contributing

Open an issue or a pull request against `main`. Keep one concern per pull request; the
Owner reviews and merges. See [`AGENTS.md`](AGENTS.md) for roles and rules.

## Repository checks

Besides this repository's own checks, every pull request runs the `hygiene` workflow, the common
tier of the [SDLC baseline](https://github.com/cesarcastrocuba/coreforge/blob/main/sdlc/README.md)
shipped by CoreForge:

- the branch is named `<type>/<topic>` (for example `fix/broken-link` or `content/chapter-5`) and the
  pull request title is a Conventional Commit (for example `fix(ch05): correct the latency figure`);
  `main` takes squash merges only, so the title becomes the commit;
- workflow lint (actionlint) and workflow security (zizmor);
- a secret scan of the whole history (gitleaks);
- spelling (typos), with this repository's exceptions in `_typos.toml`.

The workflow is blocking (`enforce: true`): a finding fails the job and the pull request cannot
merge until it is fixed. Dependabot keeps the pinned actions current, and
[`SECURITY.md`](SECURITY.md) explains how to report a vulnerability.

The `code` workflow, the code tier of the same baseline, runs Ruff (rules `E4,E7,E9,F`), a
known-vulnerability audit of the installed packages (pip-audit) and a license check
(`coreforge licenses`). It is blocking too; a line that must keep a pattern Ruff flags carries a
`# noqa: <code>` comment that says why.
