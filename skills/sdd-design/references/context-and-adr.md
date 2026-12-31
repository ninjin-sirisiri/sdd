# CONTEXT.md and ADRs

Read from `skills/sdd-design/SKILL.md` sections "CONTEXT.md" and "ADRs". SKILL.md keeps the rule against implementation detail in `CONTEXT.md` and the ADR gate; they are repeated here at their original positions.

Format files are `<pack-root>/docs/formats/context.md` and `<pack-root>/docs/formats/adr.md`.

Before authoring either HTML companion below, take the `auto status` branch in `<pack-root>/skills/sdd-design/references/target-companions.md`. With auto authoring enabled, do not author it; only run the check as described there.

When a term resolves, write it immediately using the template at `<pack-root>/docs/formats/context.md`. Then author the adjacent `CONTEXT.html` in the separate operation described above, run `python3 <pack-root>/scripts/html-docs finish CONTEXT.md`, and validate it with:

```text
python3 <pack-root>/scripts/html-docs check --paths CONTEXT.md CONTEXT.html
```

Never put implementation detail in `CONTEXT.md`.

Offer an ADR only when all three gates in `<pack-root>/docs/formats/adr.md` hold. After the human agrees, write `docs/adr/NNNN-slug.md` in the consuming repo, then author its adjacent `docs/adr/NNNN-slug.html` in a separate native file-edit operation, run `python3 <pack-root>/scripts/html-docs finish docs/adr/NNNN-slug.md`, and validate the pair with `python3 <pack-root>/scripts/html-docs check --paths docs/adr/NNNN-slug.md docs/adr/NNNN-slug.html`. If a gate is missing, put the decision in the spec instead (architectural) or keep it in the short chat design (bounded). Keep the ADR formatting requirements unchanged.
