# Kubernetes icon pack

- **Source**: <https://github.com/kubernetes/community/tree/main/icons>
- **Archive**: <https://codeload.github.com/kubernetes/community/zip/refs/heads/main>
  (the whole repository; the icons live under `icons/svg/`)
- **Release**: `main` at the time of sync. A branch moves, so this pack has no
  stable release to pin; `--from` a snapshot you keep is the reproducible path.
- **Read on**: 2026-11-27
- **Files**: no icon file is committed. `docforge icons sync k8s` downloads the
  repository archive into the user's cache and extracts only the indexed icons.

## Terms quoted

> The Kubernetes Icons Set is licensed under a choice of either Apache-2.0 or
> CC-BY-4.0 (Creative Commons Attribution 4.0 International). The Kubernetes
> logo is a registered trademark of The Linux Foundation, and use of it as a
> trademark is subject to The Linux Foundation's Trademark Usage Guidelines.

DocForge uses the unlabeled drawings so the product name is drawn once, by
DocForge, next to the icon.

## Layout

```
community-main/icons/svg/resources/unlabeled/<name>.svg
community-main/icons/svg/infrastructure_components/unlabeled/<name>.svg
```

`index.yaml` records the exact path inside this archive for every icon.
