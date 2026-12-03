# AWS icon pack

- **Source**: <https://aws.amazon.com/architecture/icons/>
- **Archive**: the `Icon-package` asset package linked from that page, release
  `07312026`
- **Release**: 2026-07-31 (asset package build)
- **Read on**: 2026-11-27
- **Files**: no icon file is committed. `docforge icons sync aws` downloads the
  archive into the user's cache and extracts only the indexed icons.

## Terms quoted

> Customers and partners may use the AWS Architecture Icons to create
> architecture diagrams and to put them in whitepapers, presentations, data
> sheets and posters.

The icons are AWS copyright. AWS asks that they not be modified; DocForge keeps
the file byte-for-byte, draws it at its aspect ratio and puts the indexed
product title next to it. The AWS terms do not grant an explicit permission to
redistribute the icons inside a tool, which is why DocForge ships none.

## Layout

```
Architecture-Service-Icons_07312026/Arch_<category>/64/Arch_<name>_64.svg
Architecture-Group-Icons_07312026/<name>_32.svg
```

`index.yaml` records the exact path inside this archive for every icon, chosen
at the 64 px size (32 px for the group icons, which are published at that size).

## Group frame colours

Read from the same page and the Group Icons sheet of the Microsoft PowerPoint
toolkit it links to, 2026-11-27. These are colour values only; no group-icon
artwork is stored.

| Kind | Stroke | Dashed |
| --- | --- | --- |
| Account | `#CD2264` | no |
| Region | `#00A4A6` | yes |
| Virtual private cloud | `#8C4FFF` | no |
| Public / private subnet | `#00A4A6` | no |
| AWS Cloud | `#232F3E` | no |
