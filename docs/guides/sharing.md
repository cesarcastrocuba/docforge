# Sharing documents

A built file still knows how it was written. `docforge share` writes a clean copy that you can send to a reviewer:

```bash
# Default destination: <draft dir>/share/, named by the published file stem
uv run docforge share workspace/proposal/payments-platform/

# Keep PowerPoint speaker notes, or choose another folder
uv run docforge share workspace/presentation/order-move/ --keep-notes --out /tmp/order-move

# Publish as usual and include share/ inside the immutable release
uv run docforge publish workspace/proposal/payments-platform/ --share

# Report what one file still reveals, without changing it
uv run docforge share --check published/proposal/payments-platform/v1/Payments_Platform_Proposal.pdf
```

The clean copy removes what a writer template leaves behind:

- **Word and PowerPoint:** the template's `app.xml` application name, company, manager, template path and stale counts are replaced with honest values; empty or default description, keywords, category and subject are dropped. The build replaces the template thumbnail with a first-slide preview when one exists; a share copy removes it.
- **PowerPoint:** speaker notes (the full spoken script) and comments with their authors are removed unless `--keep-notes` keeps the notes.
- **Word:** comments, their authors and custom XML properties are removed. A document with tracked changes is refused: accept or reject them in Word first.
- **PDF:** `Creator` and `Producer` are removed unless the draft sets `application:`, comment annotations are removed, and tool names in XMP are dropped. Bookmarks, links, tagged structure and the page count are kept.

Set the optional frontmatter field `application: "Your Suite"` only when you want your own tool named in the metadata. Without it, DOCX, PPTX and PDF metadata claim no writer at all.

`--check` is a diagnostic gate: it exits non-zero when it finds a tool name in `app.xml`/XMP/`Producer`, speaker notes, comments, a template thumbnail, template dates (1970 or 2013), or a default author such as `python-docx`, `python-pptx`, `Steve Canny` or `Microsoft Office User`. It never modifies the file. `publish --share` writes `share/` inside the release, lists the copies under `"share"` in `release.json`, and includes them in `manifest.json` and `SHA256SUMS.txt`.

One open-and-save in Word or PowerPoint remains the most natural final pass: it refreshes anything the application itself wants to recalculate, without adding a tool name back.
