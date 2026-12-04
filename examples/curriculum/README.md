# Career samples

A small DocForge project for an invented person, Sam Rivera, applying to an
invented offer at Example Bakeries. Nothing here describes a real person or
company. It shows the whole Career flow on files you can read:

| File | Role |
| --- | --- |
| `resources/curriculum/profile.md` | The career record: the only evidence a draft may use |
| `workspace/curriculum/example-bakeries/offer.md` | The job offer |
| `workspace/curriculum/example-bakeries/draft.md` | The CV for that offer |
| `workspace/cover_letter/example-bakeries/draft.md` | The cover letter |

Run the steps from this folder, which is its own project root:

```bash
cd examples/curriculum
uv run docforge match example-bakeries
uv run docforge build workspace/curriculum/example-bakeries/
uv run docforge validate workspace/curriculum/example-bakeries/
uv run docforge ats-check workspace/curriculum/example-bakeries/
uv run docforge build workspace/cover_letter/example-bakeries/
uv run docforge validate workspace/cover_letter/example-bakeries/
```

Build with `template: executive` in the CV frontmatter to see the second CV
template.
