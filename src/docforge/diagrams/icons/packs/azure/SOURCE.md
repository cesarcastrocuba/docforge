# Azure icon pack

- **Source**: <https://learn.microsoft.com/en-us/azure/architecture/icons/>
- **Archive**: <https://arch-center.azureedge.net/icons/Azure_Public_Service_Icons_V25.zip>
- **Release**: V25 (Azure Public Service Icons)
- **Read on**: 2026-11-27
- **Files**: no icon file is committed. `docforge icons sync azure` downloads the
  archive into the user's cache and extracts only the indexed icons.

## Terms quoted

> Microsoft permits the use of these icons in architectural diagrams, training
> materials, or documentation. You can copy, distribute, and display the icons
> only for the permitted use unless granted explicit permission by Microsoft.

Microsoft also asks that the icons not be cropped, flipped, rotated, distorted
or otherwise changed, and that the product name appears near the icon.
DocForge keeps the file byte-for-byte, draws it at its aspect ratio and puts the
indexed product title next to it.

## Layout

```
Azure_Public_Service_Icons/Icons/<category>/<number>-icon-service-<name>.svg
```

`index.yaml` records the exact path inside this archive for every icon.

## Group frame colours

Read from the same page and the Azure Architecture Center's published
architecture-diagram conventions
(<https://learn.microsoft.com/en-us/azure/well-architected/architect-role/design-diagrams>),
2026-11-27. These are colour values only; no group-icon artwork is stored.

| Kind | Stroke | Dashed |
| --- | --- | --- |
| Subscription / management group | `#0078D4` | yes |
| Region | `#0078D4` | yes |
| Virtual network | `#0078D4` | no |
| Subnet | `#8A8886` | yes |
| Resource group | `#8A8886` | yes |
