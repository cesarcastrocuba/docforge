# Google Cloud icon pack

- **Source**: <https://cloud.google.com/icons>
- **Archive**: <https://services.google.com/fh/files/misc/google-cloud-legacy-icons.zip>
  (the "legacy icons" download offered on that page)
- **Release**: legacy set as published on 2026-11-27; the download carries no
  version number, so the release name is the date this archive was read
- **Read on**: 2026-11-27
- **Files**: no icon file is committed. `docforge icons sync gcp` downloads the
  archive into the user's cache and extracts only the indexed icons.

## Terms quoted

> Google Cloud icons are offered for use in architecture diagrams.

A licence for the artwork was not confirmed on Google's own pages. DocForge
therefore ships none, keeps each file byte-for-byte, draws it at its aspect
ratio and puts the indexed product title next to it.

## Layout

```
<service>/<service>.svg
```

`index.yaml` records the exact path inside this archive for every icon.

## Why the legacy archive

Google's newer `core-products-icons.zip` on the same page contains 19 product
icons and 26 category icons; the legacy archive carries the per-service set
(216 icons) architects still draw. The index uses the legacy set, and both
archives are listed on the page so a user can switch with `--from`.
