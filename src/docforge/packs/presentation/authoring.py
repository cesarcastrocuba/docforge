"""Presentation authoring: ``docforge deck`` scaffolds workspace/presentation/<slug>/."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from docforge.ingest.extractors import compute_file_sha256, extract_to_markdown
from docforge.scaffold import ScaffoldError, validate_slug


def create_deck_scaffold(
    root: Path,
    slug: str,
    topic: Optional[str] = None,
    from_files: Optional[List[Path]] = None,
    lang: str = "en",
    slides: Optional[int] = None,
    ocr: bool = False,
    ocr_lang: str = "spa+eng",
    structured: bool = False,
) -> List[Path]:
    """Scaffold workspace/presentation/<slug>/ with brief.md, draft.md, and material/."""
    slug = validate_slug(slug)
    from_files = from_files or []

    if not topic and not from_files:
        raise ScaffoldError("Presentation requires --topic, --from or both.")

    dest_dir = root / "workspace" / "presentation" / slug
    if dest_dir.exists() and (
        (dest_dir / "draft.md").exists()
        or (dest_dir / "brief.md").exists()
        or (dest_dir / "material").exists()
    ):
        raise ScaffoldError(f"Refusing to overwrite existing presentation at {dest_dir}")

    # Extract everything first, so that a bad input leaves nothing behind.
    extracted: Dict[str, Tuple[Path, str]] = {}
    for source_file in from_files:
        source_file = source_file.resolve()
        if not source_file.is_file():
            raise ScaffoldError(f"Material file not found: {source_file}")
        md_name = f"{source_file.stem}.md"
        if md_name in extracted:
            raise ScaffoldError(f"Two material files would both become material/{md_name}. Rename one.")
        try:
            markdown = extract_to_markdown(
                source_file,
                ocr=ocr,
                ocr_lang=ocr_lang,
                structured=structured,
            )
        except (OSError, ValueError, RuntimeError) as error:
            raise ScaffoldError(f"Could not read {source_file}: {error}") from error
        if not markdown.strip():
            raise ScaffoldError(
                f"No text found in {source_file}. If it is scanned, re-run with "
                "'docforge deck --ocr' (or convert with 'docforge convert --ocr')."
            )
        extracted[md_name] = (source_file, markdown)

    dest_dir.mkdir(parents=True, exist_ok=True)
    created: List[Path] = []

    materials_manifest: List[Dict[str, Any]] = []
    if extracted:
        material_dir = dest_dir / "material"
        material_dir.mkdir(parents=True, exist_ok=True)
        for md_name, (source_file, markdown) in extracted.items():
            target_md = material_dir / md_name
            target_md.write_text(markdown, encoding="utf-8")
            created.append(target_md)
            materials_manifest.append(
                {
                    "source_name": source_file.name,
                    "sha256": compute_file_sha256(source_file),
                    "extracted_chars": len(markdown),
                    "markdown_file": md_name,
                    "ocr": ocr,
                    "ocr_lang": ocr_lang,
                    "structured": structured,
                }
            )

        manifest_file = material_dir / "manifest.json"
        manifest_file.write_text(json.dumps(materials_manifest, indent=2) + "\n", encoding="utf-8")
        created.append(manifest_file)

    # Brief
    brief_lines = [
        f"# Brief: {topic or slug}",
        "",
        f"- **Topic**: {topic or 'From supplied materials'}",
        f"- **Language**: {lang}",
        f"- **Target Slides**: {slides or 'Recommended 5-8'}",
        "",
        "## Material Sources",
    ]
    if materials_manifest:
        for m in materials_manifest:
            brief_lines.append(f"- `{m['source_name']}`")
    else:
        brief_lines.append("- (No local files supplied; research topic before authoring)")
    brief_lines.append("")

    brief_file = dest_dir / "brief.md"
    brief_file.write_text("\n".join(brief_lines), encoding="utf-8")
    created.append(brief_file)

    # Draft skeleton with [TODO], from the presentation pack's scaffold.
    draft_title = topic or slug.replace("-", " ").title()
    try:
        from docforge.packs import PackError, render_scaffold, scaffold_path

        template = scaffold_path("presentation", root)
        if template is None:
            raise ScaffoldError(
                "The presentation pack provides no scaffolds/presentation.md"
            )
        content = render_scaffold(
            template,
            draft_title=draft_title,
            topic=topic,
            slides=slides,
            language=lang,
        )
    except PackError as error:
        raise ScaffoldError(str(error)) from error

    draft_file = dest_dir / "draft.md"
    draft_file.write_text(content, encoding="utf-8")
    created.append(draft_file)

    return created
