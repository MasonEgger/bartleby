# Accomplishment: First-Run Experience and Docs Layout

**Archived**: 2026-10-15
**Convergence**: converged: 19 of 19 steps checked

## Spec Slice

Goal 8 in spec.md: a first-run experience as simple as Hugo's, with a docs layout as good as Zensical's.
`bartleby new site` scaffolds a docs-shaped site with a home page and a feature tour; `--full-config` writes every accepted option from one schema; a repeatable `--set key.path=value` plus `--base-url` and a `config` command (show, get, set, schema) reach config from the CLI without one flag per option.
Content types turn on and off with `enable` and `disable` through an `enabled` flag, each publishing its own RSS and Atom feeds plus one combined site feed.
markwright 0.3.0 is consumed through its public config API (`config_from_mapping`, `selected_extensions`, `extension_configs`), both themes style every class hook, and click-to-load is an opt-in that works.
The dev server moved to Starlette and uvicorn with same-port live reload.
The docs layout is a three-column shell with flags to fold the table of contents into the nav and to move sections into header tabs.
Goal 9 (accessible from day one) landed in the same cycle: axe-core clean, contrast pins, and an accessibility rule set in `bartleby lint`.

## What Got Done

- Config schema object with a drift test, the single source for `--full-config`, `config schema`, and the reference docs.
- Comment-preserving YAML writer and the full-config renderer shared by `config set`, `enable`, and `--full-config`.
- `--set` override layer, `--base-url`, config provenance resolver, and the `config` command group.
- `enable` and `disable` for content types, with a test that an enabled type's feeds carry entries and one combined feed aggregates them.
- markwright config section through markwright's public API, click-to-load host script and styles in both themes, and every markwright class hook styled.
- Dev server rewritten on Starlette and uvicorn with same-port reload.
- Three-column docs layout with the `nav.toc-fold` flag.
- Docs-shaped scaffold with a feature tour, Hugo-style first-run output, and the config/enable/markwright/layout reference written from the schema.
- ACKNOWLEDGMENTS.md crediting every borrowed asset with a license-compatibility verdict.
- Correctness sweep so every first-run claim has a failing-if-broken test, then the clean-install gate with an evidence file.
- Accessibility pass (Goal 9): accessible themes and rendered HTML, the `bartleby lint` accessibility rule set, the material forest-green palette, and the generated-UI tells stripped.

## Deferred or Dropped

- Config from environment variables stayed deferred; `--set` is the only override layer this cycle.
- `bartleby migrate mkdocs`, a fourth bundled theme, fountain-py, multi-site linking, and the skill-generation rework all stayed deferred per the spec.
- Version stayed on 0.1.x; no bump to 0.2.0.

## Notable Decisions

- Post-review fix passes (commits e071241 through 0ad4d05) resolved 49 findings; one was wrong and not applied (Pygments already emits the short class).
- A later remaining-issues pass split the config dataclasses into `config_model.py` (a leaf) to break the `apply_overrides` import cycle, taught the orphan lint rule to see posts through their generated listing, and put `tests/` under the strict mypy gate.
- scrivener dropped the colored left rule on callouts and environment blocks (a generated-UI tell), keeping only the wash; material moved from indigo to forest green with contrast-tested tokens.
- markwright was consumed, never changed; Bartleby uses markwright's own option defaults.

## Files Touched

- src/bartleby/config.py, config_model.py, config_schema.py, config_edit.py, content_shapes.py
- src/bartleby/cli.py, output.py, build.py, feeds.py, markdown_pipeline.py, server.py, accessibility.py
- src/bartleby/linting.py, linting_a11y.py, lint_rules.py
- src/bartleby/themes/base, material, scrivener (templates, Tailwind sources, compiled CSS, click-to-load script)
- src/bartleby/scaffold, scaffold_blog
- docs/content (configuration reference, how-tos, CLI reference, theme docs)
- ACKNOWLEDGMENTS.md, CHANGELOG.md, README.md, CLAUDE.md, spec.md
- tests across the suite

## Lessons Cross-Reference

- See .ai-sessions/lessons.md entries dated 2026-10-12 through 2026-10-14 (the Goal 8 run, the fix passes, and the visual check that dropped the left rule).
