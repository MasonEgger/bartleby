# Bartleby

## Starting context

Captured verbatim from Mason during the 2026-10-06 retrofit.

On the project and why it is being re-specced:

"That old spec is dated, this is one of my first projects so it's using bpe before it was even bpe. So we need to get this setup properly as it will be one of my flagship projects."

On the current state and the near-term direction:

"We have to stabilize just this version. I just checked the Docs and they don't render for shit. I don't know if we have a base theme yet, but we need to get to one. We need to make the developer an agent experience the absolute best it can possibly be. So basically we won't even be getting to a 0.2.0 until we can actually have something we're proud of showing off to people. At this point in time, I'm not even sending it to people. It's that bad."

On the first-run review against MkDocs, Material for MkDocs, Sphinx (with furo), Hugo, and Zensical (2026-10-11):

"I really like the default experience for zensical and mkdocs material's landing page. I think that's probably one of the best looking ones given the things that you showed me. I like the dual column docs and that's how most people build their docs now. So since this is a documentation site we should do that kind of dual or triple column thing basically column space content, space column."

"Full support should be baked in for Mark Wright. In reality that is our flagship marked down processing the library. I wrote it so I say integrated as you want."

"As you take anything from these other tools, such as any direct code or any inspiration you get, I think it would be wise for us to acknowledge this just for inspiration, but also because we need to be sure that we're remaining in compliance with their open source licenses."

"It's for me first. I want to rewrite my blog with this."

## Project overview

Bartleby is a batteries-included, agents-first static site generator written in Python (3.14+).
It is published on PyPI as `bartleby-ssg`; the import package and the CLI command are both `bartleby`.

It takes Markdown with YAML front matter and produces a site built for two audiences at once.
For humans: HTML, bundled themes (`scrivener` by default, `material` for that look), and client-side search (lunr.js).
For agents: a Markdown variant of every page, `llms.txt` and `llms-full.txt`, JSON-LD, `schema.json`, `content-index.json`, and deterministic agent-skill generation.
Treating AI crawlers and coding agents as a first-class audience alongside humans is the project's differentiator.

It is general-purpose, not docs-only: content types such as a blog, taxonomies, listings, pagination, RSS and Atom feeds, sitemap, SEO tags, cross-references, shortcodes, and a `hooks/*.py` plugin seam.
Rendering is Python-Markdown plus pymdownx plus markwright; templates are Jinja2; the theme CSS compiles via the Tailwind standalone CLI, so users need no Node toolchain.
The primary author is one person, a solo writer or a solo library author, and every default must grow cleanly into a small team.

Where it is going: 0.1.0 is the published release, and the work since then stays on 0.1.x.
0.2.0 is the next stable release, and it waits until the default output and the docs are good enough that Mason is willing to send the tool to people.
The bar for the default experience is a first run as simple as Hugo's, a docs layout as good as Zensical's, every feature on the mkdocs-material reference rendering in both bundled themes, and accessibility held from day one.
fountain-py integration for screenplay content is a committed later goal, after that bar is cleared.

## Invariants

- Python 3.14 or later; uv is the package manager and `uv.lock` is the lock file; the build backend is hatchling.
- The distribution is `bartleby-ssg`; the import package and the CLI command are `bartleby`.
- Rendering is Python-Markdown plus pymdown-extensions plus markwright; templates are Jinja2; the CLI is argparse.
- Config is YAML: PyYAML loads it, and ruamel-yaml does the comment-preserving writes.
- The dev server is Starlette on uvicorn with watchdog file watching, on one port.
- The frontend stack is Tailwind CSS, Alpine.js, HTMX, and lunr.js, written for Bartleby and not ported from mkdocs-material.
- Theme CSS compiles with the Tailwind standalone CLI, and the wheel ships compiled CSS; users never need a Node toolchain.
- Python: per the python:python skill.
- `just check` is the gate for every diff: ruff lint and format check, mypy strict over `src/` and `tests/`, pytest, and the end-to-end smoke test.
- mypy strict everywhere with no `Any` escape hatch; `Any` is allowed only at the YAML boundary and is narrowed at once.
- Test-driven development: the test comes first, then the minimal code to pass.
- Every source file starts with a two-line comment whose first line begins `ABOUTME: `.
- Bartleby is MIT licensed and free.
- Code or design taken from another project is credited in `ACKNOWLEDGMENTS.md`, and its license is checked for compatibility with MIT before it lands.
- Anything the scaffold or the docs claim works, works, and each claim has a test.
- Prose that quotes a number (the module count, the ejected file count) is pinned by a test and updated in the same change.
- `spec.md` is canonical: nothing implements a Non-goal or a Deferred item without a spec change first.
- No built page requests a CDN or any other external host for anything Bartleby adds: bundled scripts, styles, and fonts load from the site's own static path, and only on a page that uses them; an embed an author writes (YouTube, CodePen, Twitter, Instagram) loads from its provider, eagerly by default, the scaffold tour's embeds included.
- No mkdocs-material alias keys; the theme vocabulary (config keys, feature names, design tokens) is Bartleby-native.
- markwright owns the authoring syntax and the HTML contract for each Markdown feature, and Bartleby owns the CSS, the scripts, and the bundled assets.
- markwright's option defaults are not changed here (`warn`, which Bartleby defaults on, and the host-supplied icon pack directories are the only exceptions); a default that should change, changes in markwright.
- Bartleby never reimplements markwright's config schema, and only `bartleby.yml` configures markwright.
- Never import `pymdownx`, which has no type stubs; its callables are named by dotted-path strings.
- No em dash or en dash anywhere in the tree, generated output included; straight quotes only in source files.
- No colored left rule on admonitions, `details`, or fence blocks in a bundled theme.
- No name that says "improved", "new", or "enhanced"; no error handling for impossible cases; validation at system boundaries only; existing comments stay unless false.
- One builder per derived value, never a per-module copy: absolute URLs, taxonomy term URLs, config file reads and writes, rendered page bodies for commands, and the template lookup cascade each have a single source.
- Never commit to `main` and never merge into `main`; only Mason merges, and work lands through a feature branch. [D-0008]
- Commits are signed and carry no AI attribution trailer. [D-0008]
- Committed Markdown prose is one sentence per line with Title Case headings. [D-0008]

## Available tooling

Tools the `bpe:validator` agent should consult when reviewing diffs in `/bpe:goal` runs.
`/bpe:plan` propagates these to per-section declarations in plan.md.

**MCPs:**
- (none apply)

**Skills:**
- python:python
- frontend-design:frontend-design
- content-design:diataxis
- content-design:style-linting
- content-design:tutorial-writing

**Notes:** Validator consults `python:python` for all code under `src/bartleby/` and `tests/` (strict typing, ruff, pytest, idioms). For theme templates, theme CSS, and theme scripts it consults `frontend-design:frontend-design`. For changes to `docs/` content it consults the content-design skills for Diataxis structure, prose style, and tutorial conventions. No domain MCPs apply. The project's full gate is `just check` (ruff lint and format check, mypy strict, pytest, and an e2e smoke test); `/bpe:goal` autodetects `pytest` from `pyproject.toml`, but `just check` is the canonical pass to hold diffs to. [D-0046]

## External tool candidates

Cached from `/bpe:plan` Pass 2 discovery (bpe:cheap-research) on 2026-10-08.
Installed entries can be folded into plan.md per-section Tools blocks; not-installed entries are leads for later, not available to the validator yet.

- frontend-design:frontend-design :: installed (official plugin); distinctive, production-grade front-end visual design guidance, fits theme polish across page types :: /home/mmegger/.claude/plugins/cache/claude-plugins-official/frontend-design/
- content-design:diataxis :: installed; Diataxis doc authoring for the docs-site cleanup :: mmegger-private-plugins/content-design
- content-design:style-linting :: installed; prose linting and voice for docs-site copy :: mmegger-private-plugins/content-design
- Frontend Design Review (dauquangthanh/hanoi-rainbow) :: not installed; UI/UX quality, design-system compliance, accessibility, responsive review :: https://claudemarketplaces.com/skills/dauquangthanh/hanoi-rainbow/frontend-design-review
- Tailwind CSS Accessibility (josiahsiegel) :: not installed; WCAG 2.2 reference for accessible Tailwind UIs :: https://claudemarketplaces.com/skills/josiahsiegel/claude-plugin-marketplace/tailwindcss-accessibility
- Frontend Design Deslop (samber/cc-skills) :: not installed; counters generic AI-looking output, strategy-first typography and color tokens :: https://claudemarketplaces.com/skills/samber/cc-skills/frontend-design-deslop

**Gap:** no Jinja2-specific, llms.txt, JSON-LD/schema.org, or HTML-validation skill was found; those sections rely on `python:python` plus hand review.

## Roadmap / phase log

**Shipped:**
- v0.1.1-stabilization: the theme system with bundled base, material, and scrivener themes, plus the docs site, developer experience, and agent surface stabilization (.ai-sessions/v0.1.1-stabilization/)
- goal-8-first-run: the first-run experience and three-column docs layout, markwright 0.3.0 integration, the config command surface, and the accessibility pass (.ai-sessions/goal-8-first-run/)
- reference-features: every mkdocs-material reference feature in both bundled themes, the new page command, and markwright 0.5.0 with its render diagnostics [D-0003]
- gap-cleanup: the must-fix Known gaps closed, so that a typo is loud, a user's mistake is a labeled error with a fix hint, `--output json` holds for every command, two things never land on one URL in silence, and `render` and `validate` go through the build's own render path [D-0012] [D-0013] [D-0023]

**Upcoming:**
- decided fixes: the five Known gaps whose fix was chosen on 2026-12-28 (a warning when a static file and a built file share a path, a draft listing intro, hook output on stderr, the rebuild test and the swap window, `validate` after the hooks), what the drift check for them found (a `slug` that works on the path-based default, a listing that owns the files beside its intro, one shared decision for what is listed), and the `hidden` front matter key. [D-0028] [D-0035]

**Deferred:**
- remaining gaps: every `Known gap:` sentence in Goals that no Upcoming item covers waits here, and all of them are closed before the 0.2.0 release, under their own plan after `gap cleanup` ships. [D-0014]
- gap cleanup neighbors: a `float` metadata schema type, `--strict` covering more warnings than cross-references, and the release work (the version bump, the release, and the duplicate `[0.1.0]` heading in `CHANGELOG.md`) wait for the remaining gaps plan or the release checklist. [D-0024]
- decided fixes neighbors: a `noindex` robots meta tag on hidden pages, a per-content-type `hidden` default in config, scheduled publishing by date, redirects or aliases for a page whose `slug` moved its URL, and `--strict` failing on the warnings `decided fixes` adds; each waits for someone to ask or for the remaining gaps plan. [D-0045]
- `bartleby migrate mkdocs`: a one-shot command that reads `mkdocs.yml`, writes `bartleby.yml`, and reports what did not map; the answer for migrators in place of a config alias layer.
- Additional bundled themes beyond `base`, `material`, and `scrivener`: for example a blog-first theme; waits for a need.
- fountain-py integration: first-class screenplay and Fountain content support; committed, and sequenced after the 0.2.0 bar is cleared.
- Multi-site linking: cross-site links between related sites, a shared header and nav across sites, and an optional shared theme, all optional and configurable; not yet designed, motivated by the PyTexas sites.
- Config from environment variables: `--set` covers CI for now; add a third layer only when someone asks.
- skill generation rework: generate skills for agents in general, not only one tool's layout, and only when a flag asks for it; gets its own plan.
- Full bundled sets and shortcode prefixes for Material Design Icons, FontAwesome Free, and Simple Icons: a full pack adds 10 to 30 MB to the wheel and waits for someone to ask.
- 0.2.0 feature work: waits until the default output and the docs clear the bar in Success criteria.

## Goals

Goals describes Bartleby as it behaves today, one entry per feature, and is the first place to look for what exists. [D-0001]
A sentence that starts `Planned (ITEM):` is behavior the named Roadmap Upcoming item will build; it is not built yet, and it loses the prefix when the item ships.
A sentence that starts `Known gap:` is a place where the code or the docs fall short of the entry; a gap that no Upcoming item covers waits under the Deferred item `remaining gaps`.
A phase edits the entry of the feature it changes; it never adds a section named for a release or an issue.
The Feature Status table has three State values: `Released` (as published in 0.1.0), `Changed since 0.1.0` (released, with unreleased changes), and `Unreleased` (not in any published release). [D-0002]
Decision records live in `.ai-sessions/decisions.md`, and the two archives named under Shipped hold the records of the plans that built most of this.

### Feature Status

| Feature | State | Open Work | Docs | Code |
|---------|-------|-----------|------|------|
| Configuration | Changed since 0.1.0 | none | `docs/content/reference/pages/configuration.md`, `docs/content/reference/pages/cli.md` | `src/bartleby/config.py`, `src/bartleby/config_model.py`, `src/bartleby/config_schema.py` |
| Scaffold | Changed since 0.1.0 | none | `docs/content/quickstart.md`, `docs/content/reference/pages/cli.md` | `src/bartleby/cli.py`, `src/bartleby/scaffold/`, `src/bartleby/scaffold_blog/` |
| Content Types | Changed since 0.1.0 | none | `docs/content/reference/pages/configuration.md`, `docs/content/reference/pages/cli.md` | `src/bartleby/content_shapes.py`, `src/bartleby/cli.py`, `src/bartleby/config.py` |
| Content and Front Matter | Changed since 0.1.0 | decided fixes | `docs/content/concepts/front-matter.md`, `docs/content/concepts/content-organization.md` | `src/bartleby/content.py`, `src/bartleby/authors.py`, `src/bartleby/metadata.py` |
| URLs and Assets | Changed since 0.1.0 | decided fixes | `docs/content/concepts/urls.md`, `docs/content/concepts/content-organization.md` | `src/bartleby/urls.py`, `src/bartleby/assets.py`, `src/bartleby/build.py` |
| Markdown Pipeline | Changed since 0.1.0 | none | `docs/content/concepts/markdown-pipeline.md`, `docs/content/reference/pages/markdown-extensions.md` | `src/bartleby/markdown_pipeline.py`, `src/bartleby/config.py`, `src/bartleby/build.py` |
| Shortcodes | Changed since 0.1.0 | none | `docs/content/reference/pages/shortcodes.md`, `docs/content/concepts/customization-seams.md` | `src/bartleby/shortcodes.py`, `src/bartleby/templates.py`, `src/bartleby/build.py` |
| Cross-References | Changed since 0.1.0 | none | `docs/content/concepts/urls.md`, `docs/content/concepts/content-organization.md` | `src/bartleby/crossrefs.py`, `src/bartleby/build.py`, `src/bartleby/linting.py` |
| Navigation | Changed since 0.1.0 | decided fixes | `docs/content/reference/pages/configuration.md`, `docs/content/concepts/content-organization.md` | `src/bartleby/navigation.py`, `src/bartleby/theme_loader.py`, `src/bartleby/themes/base/templates/partials/nav_macros.html` |
| Taxonomies and Listings | Changed since 0.1.0 | decided fixes | `docs/content/concepts/taxonomies.md`, `docs/content/concepts/content-organization.md` | `src/bartleby/taxonomies.py`, `src/bartleby/listings.py`, `src/bartleby/pagination.py` |
| Templates | Changed since 0.1.0 | none | `docs/content/concepts/templates.md`, `docs/content/reference/pages/template-context.md` | `src/bartleby/templates.py`, `src/bartleby/build.py`, `src/bartleby/content.py` |
| Theme System | Unreleased | none | `docs/content/reference/pages/themes.md`, `docs/content/reference/pages/configuration.md` | `src/bartleby/theme_loader.py`, `src/bartleby/theme_compile.py`, `src/bartleby/themes/__init__.py` |
| Bundled Themes | Unreleased | none | `docs/content/reference/pages/themes.md`, `docs/content/guides/posts/choose-and-customize-a-theme.md` | `src/bartleby/themes/base/`, `src/bartleby/themes/material/`, `src/bartleby/themes/scrivener/` |
| Reference Features | Unreleased | none | `docs/content/reference/pages/markdown-extensions.md`, `docs/content/reference/pages/` (one page per feature, `admonitions.md` through `tooltips.md`) | `src/bartleby/build.py`, `src/bartleby/markdown_pipeline.py`, `src/bartleby/themes/base/static/js/` |
| Icons | Changed since 0.1.0 | none | `docs/content/reference/pages/icons-and-emoji.md`, `docs/content/reference/pages/configuration.md` | `src/bartleby/icons.py`, `src/bartleby/markdown_pipeline.py`, `src/bartleby/themes/base/icons/` |
| Search | Changed since 0.1.0 | none | `docs/content/reference/pages/themes.md`, `docs/content/guides/posts/write-a-theme.md` | `src/bartleby/search.py`, `src/bartleby/themes/base/static/js/search.js`, `src/bartleby/themes/base/templates/base.html` |
| Feeds, Sitemap, and SEO | Changed since 0.1.0 | none | `docs/content/reference/pages/configuration.md`, `docs/content/reference/pages/build-pipeline.md` | `src/bartleby/feeds.py`, `src/bartleby/sitemap.py`, `src/bartleby/seo.py` |
| Agent Surface | Changed since 0.1.0 | decided fixes | `docs/content/reference/pages/agent-surface.md`, `docs/content/reference/pages/cli.md` | `src/bartleby/llm.py`, `src/bartleby/agent_surface.py`, `src/bartleby/schema_introspection.py` |
| Skill Generation | Changed since 0.1.0 | none | `docs/content/reference/pages/agent-surface.md`, `docs/content/reference/pages/cli.md` | `src/bartleby/skills.py`, `src/bartleby/cli.py`, `src/bartleby/config.py` |
| Lint | Changed since 0.1.0 | decided fixes | `docs/content/reference/pages/cli.md`, `docs/content/guides/posts/check-accessibility-before-you-publish.md` | `src/bartleby/lint_rules.py`, `src/bartleby/linting.py`, `src/bartleby/linting_a11y.py` |
| Accessibility | Unreleased | none | `docs/content/guides/posts/check-accessibility-before-you-publish.md`, `docs/content/reference/pages/markdown-extensions.md` | `src/bartleby/accessibility.py`, `src/bartleby/linting_a11y.py`, `src/bartleby/lint_rules.py` |
| Plugins and Hooks | Changed since 0.1.0 | decided fixes | `docs/content/reference/pages/plugin-hooks.md`, `docs/content/concepts/plugins-and-hooks.md` | `src/bartleby/plugins.py`, `src/bartleby/build.py`, `src/bartleby/server.py` |
| Build Pipeline | Changed since 0.1.0 | none | `docs/content/reference/pages/build-pipeline.md`, `docs/content/reference/pages/cli.md` | `src/bartleby/build.py`, `src/bartleby/cli.py`, `src/bartleby/config.py` |
| Dev Server | Changed since 0.1.0 | decided fixes | `docs/content/reference/pages/cli.md`, `docs/content/reference/pages/configuration.md` | `src/bartleby/server.py`, `src/bartleby/cli.py`, `src/bartleby/build.py` |
| CLI and Errors | Changed since 0.1.0 | decided fixes | `docs/content/reference/pages/cli.md`, `docs/content/reference/pages/errors.md` | `src/bartleby/cli.py`, `src/bartleby/errors.py`, `src/bartleby/output.py` |
| Docs Site | Unreleased | none | `docs/bartleby.yml`, `docs/content/index.md` | `tests/test_docs_reference.py`, `tests/test_linting_a11y.py`, `Justfile` |

### Rules Every Feature Follows

- Every error message has one shape, `<source>: <key path>: <message> (fix: <hint>)`, with absent parts dropped, and every user-facing error carries a concrete fix hint.
- Exit codes are `0` success, `1` the command ran and found a problem, and `2` usage error; each error type maps to a stable error code, and the CLI prints no traceback for a labeled error.
  A user's mistake never prints a traceback, with one exception, a content file Bartleby has no permission to read, which is an `internal_error`; an exception inside a plugin hook is a `plugin_error` and any other unlabeled exception is an `internal_error`, and both are caught only at the outermost CLI boundary, which prints the labeled line and then the full traceback on stderr, prints the JSON error object on stdout under `--output json`, and exits 1. [D-0025]
- Nothing is dropped or overwritten in silence: a config key, a front matter value, a `nav` target, or an output URL that Bartleby cannot use as written is an error or a warning that names it. [D-0026]
- Every command takes the global flags `--output {text,json}`, `--config PATH`, and `--quiet` or `--verbose`, before or after the subcommand name; `--output json` is the stable machine contract.
- Results print to stdout; warnings and progress go to stderr.
- Output is deterministic: the same input yields byte-identical agent files, feeds, sitemap, skills, and JSON command output, and nothing generated for agents carries a timestamp.
- Published means not a draft, decided in one place that the build, the feeds, the sitemap, the agent files, and the CLI share.
  Planned (decided fixes): what is built and what is listed are both decided in that one place: listed means published and not hidden, and listings call it like every other feature. [D-0040]
  Today the listing code tests `page.draft` itself.
- Absolute URLs come from `site.url` through one builder.
- A failed build never touches the previous output.
- Whatever the build renders, `lint` and `export --include-html` read the same HTML through the same render phase.
- Agent-facing facts have one derivation: `bartleby schema`, `schema.json`, and the generated skills agree because they share it.
- Nothing conveys meaning by color alone: a type or a state carries an icon, a shape, or hidden text as well as a tint.
- Every bundled theme gets the same accessibility cues, keeps the global `prefers-reduced-motion` rule, and is audited with axe-core, not by eye.
- The docs, the scaffold content, and the feature tour pass `bartleby lint` with zero findings.
- A bundled script, style, or font loads only on a page that uses it, from the site's own static path, and nothing Bartleby adds requests another host; an embed an author writes loads from its provider.

### Configuration

- `bartleby.yml` in the project root is the only config file; every command reads `./bartleby.yml` or the path given by `--config`, and relative paths in it resolve against the directory that holds it.
- Top-level keys are `site`, `nav`, `theme`, `authors_file`, `content_types`, `taxonomies`, `exclude_patterns`, `markdown_extensions`, `markwright`, `plugins`, `extra_css`, `extra_js`, `ai`, `dev_server`, `output_dir`.
  Any other top-level key is a `config_error` with a closest-match hint.
  `site.title` and `site.url` are the only required keys.
- Defaults that other features depend on: `theme.name` `scrivener`, `authors_file` `.authors.yml`, `output_dir` `site`, `exclude_patterns` `["_drafts/**", "_*.md", ".git/**"]` (setting the key replaces the list), `site.language` `en`, `site.feed.enabled` `true`, `site.feed.formats` `[rss, atom]`, `site.feed.include` `[]`, `site.feed.limit` `50`, `dev_server.host` `127.0.0.1`, `dev_server.port` `8000`, `ai.llms_txt`, `ai.llms_full_txt`, `ai.markdown_variants`, `ai.agent_surface` all `true`, `ai.skills.output_dir` `.claude/skills`, `ai.skills.regenerate_on_build` `false`.
- Validation rules that are decisions:
  - A key repeated in one mapping is an error that names the line; an empty file, invalid YAML (with its line), and a non-mapping root are errors.
  - A key left null reads as its default; a boolean key accepts only `true` or `false`; an integer key accepts an integer or a string of digits; a list key rejects a scalar.
  - `site.url` must be an absolute `http` or `https` URL with a host.
  - `theme` accepts at most one of `name`, `path`, `package`; `theme.features` accepts only the nine native names; the mkdocs-material names (`navigation.tabs`, `navigation.sections`, `navigation.indexes`, `navigation.top`, `theme.palette`, `theme.font`) and `theme.color_mode.toggle` are errors whose hint names the native replacement; `theme.tokens` values must be strings; `theme.color_mode.default` is `light` or `dark`.
  - `ai.skills.analyze_content` and `ai.skills.include_examples` are rejected as unsupported.
  - A content type may list only taxonomies declared under `taxonomies`; `site.feed.include` may name only defined content types that have `feeds`.
  - `output_dir` may not be the project directory, a directory above it, or overlap `content`, `static`, `templates`, `overrides`, `hooks`, `data`, `shortcodes`, `partials`, or a `theme.path` directory; an absolute path outside the project is allowed.
  - `plugins` takes a list (no effect on discovery) or a name-to-boolean mapping where `false` disables an installed plugin.
- The `markwright` section has the shape of `markwright.toml` (`enable` or `disable`, `warn`, one table per extension) and is validated at load time through markwright's public config API, so a bad section fails `validate`, `config set`, `--set`, and the build with markwright's message under the `markwright` key.
  Bartleby defaults `warn` to true, supplies the bundled icon pack directories, and otherwise keeps markwright's option defaults.
  A `markwright.toml` or a `[tool.markwright]` table beside `bartleby.yml` is never read, and the build warns that it is ignored.
- `--set KEY.PATH=VALUE` (repeatable; on `build`, `validate`, `serve`, `config show`, `config get`) overrides config for one run without touching the file.
  The override is applied to the parsed file before validation, a later override of the same key wins, and missing parent mappings are created.
- `--base-url URL` (same five commands) is an override of `site.url` applied after every `--set`, so it wins over `--set site.url=...`.
- The other dedicated flags are `--include-drafts` and `--strict` on `build`, and `--host` and `--port` on `serve`; there is no flag per config key.
- Value typing is shared by `--set` and `config set`.
  - A string key keeps the text verbatim (`Yes` and `Hello: World` stay text); empty text sets the key to null, which reads as its default.
  - Every other key parses the text as YAML and must match the schema type; a date parses to its ISO text.
  - A path the schema lacks is refused with a closest-key hint, unless it names a section (`site.feed`, `content_types.blog`) or sits under an open mapping (`markwright`, `theme.tokens`, `theme.icon_packs`, `ai.robots`).
  - Everything after `theme.tokens.` is one key, so `theme.tokens.color.primary` addresses the token `color.primary`.
- Every config error prints `<source>: <key path>: <message> (fix: <hint>)`; the source is the config file path, or `--set` when an override (or `--base-url`) caused it.
- `bartleby config show` prints every resolved leaf value sorted by key path, as `path = <JSON value>  (source)`, where the source is `default`, `file`, or `--set`.
  Values are the parsed ones the build uses; keys under a user-chosen name get no default rows.
  JSON: `status`, `values` (objects with `path`, `value`, `source`).
- `bartleby config get KEY` prints one resolved leaf (a string bare, anything else as JSON); a section path or an unknown key is a usage error (exit 2) that points at `config show` and `config schema`.
  JSON: `status`, `key`, `value`, `source`.
- `bartleby config set KEY VALUE` writes one value into `bartleby.yml`, keeping comments, key order, the byte order mark, and line endings.
  It validates the edited text in memory first, so a rejected value leaves the file untouched; a value the file already holds is not rewritten.
  The write is a temp file beside the target followed by one rename; a read-only file or unwritable directory is a `config_error`.
  It takes no `--set` or `--base-url`.
  JSON: `status`, `key`, `value`, `file`, `changed`.
- `bartleby config schema` lists every accepted key with type, default, allowed values, and description, and reads no project file.
  JSON: `status`, `fields` (objects with `path`, `type`, `default`, `choices`, `repeatable`, `required`, `description`).
  A repeatable key has a `<name>` or `<field>` segment in its path.
- `CONFIG_SCHEMA` is the one list behind `config schema`, `new site --full-config`, the option reference in `configuration.md`, and the typing of `--set` and `config set`; tests fail when the schema, the dataclass defaults, the accepted top-level keys, or the docs page disagree.
- `config set`, `enable`, `disable`, and `new site` share one comment-preserving reader and writer for `bartleby.yml`.
- One schema is the contract: validation, `--full-config`, `config schema`, and the configuration reference accept the same keys. [D-0005]
- Validation walks `CONFIG_SCHEMA`, so an unknown key at any depth in the file is a `config_error` with a closest-key hint, exactly as `--set` and `config set` refuse it; keys under an open mapping (`markwright`, `theme.tokens`, `theme.icon_packs`, `ai.robots`), under `plugins`, and under a user-chosen name stay open, a mapping, a list, or a boolean under a string key is `must be a string`, and `config set` on a section path refuses a mapping that holds an unknown key. [D-0023]
- Config from environment variables does not exist.
- Bartleby supplies markwright's `icons.packs` option for the `octicons` and `lucide` packs; a site's own `markwright.icons.packs` entries merge over the two with the site's key winning, and `theme.icon_packs.<pack>: false` drops a pack.
  A relative directory under `markwright.icons.packs` resolves against the directory that holds `bartleby.yml`.
  The `warn` default and these pack directories are the only markwright options Bartleby sets.

### Scaffold

- `bartleby new site NAME [--blog] [--full-config]` creates `NAME/` under the current directory and needs no `bartleby.yml`; `--config` has no effect on it.
- An existing `NAME` is a usage error (exit 2); a failure after the directory is created removes the directory before the error is reported.
- The plain scaffold is docs-shaped: `bartleby.yml`, `README.md`, `content/index.md` (the home page), `content/tour/index.md` (the feature tour) with five SVG files beside it, and empty `templates/`, `static/`, and `hooks/` directories.
- The starter `bartleby.yml` holds only `site.title` (the name), `site.url` (`https://example.com`), `theme.features` (`search`, `search.highlight`, `nav.sidebar`, `nav.back-to-top`, `content.code.copy`, `color-mode.toggle`), and `nav` (Home, Feature Tour).
  It defines no content types, no taxonomies, and no `markwright` section, so embeds in the tour load eagerly.
- Starter files are package data copied with `${name}`, `${title}` (the name as a quoted YAML scalar, so quotes and backslashes survive), and `${today}` filled in; `content/tour/` is copied byte for byte because it shows `$` math.
- `--blog` adds `content/blog/posts/welcome.md` and `.authors.yml`, and merges the same block `bartleby enable blog blog` writes: the `blog` content type, the `tags` taxonomy, and a `Blog: blog/` entry in `nav`.
- `--full-config` writes every non-repeatable schema key with its description as a comment above it, over the starter config.
  Keys the starter sets keep their values, every other key is written at its default (null where it has none), and `content_types` and `taxonomies` appear as one commented-out example named `example`, so the site builds the same pages as the plain scaffold. [D-0004]
  `--blog` and `--full-config` combine.
- Text output lists the top-level entries created and the next command (`cd NAME && bartleby serve`); `--quiet` hides it.
  JSON: `path`, `config`, `created`, `next_command`, `blog`, `full_config`.
- `bartleby new post TITLE [--type TYPE]` (default type `blog`) writes `<slug>.md` under `content/<type path>/` with `title`, `date` (today), `draft: true`, and a one-line body, creating the directory when missing.
  An undefined type, a disabled type, or an existing file is a usage error (exit 2).
  JSON: `path` (absolute).
- `new site`, `new post`, and `new page` are the `new` subcommands.
- Contracts held by tests: the plain scaffold and the `--blog` scaffold build with no warnings, and both pass `bartleby lint` with zero accessibility findings in both bundled themes.
  The lint tests run both scaffold shapes under `material` as well as the default theme. [D-0023]
- The scaffold README covers the quickstart (which adds a page with `bartleby new page`), a command table, the directory layout, click-to-load embeds (`load: click` under `markwright`), adding a blog, and setting `site.url` before deploying.
- `new post` writes its title as a JSON-quoted YAML scalar, the way `new page` does, so any title round-trips. [D-0023]
- Known gap: the fix hint for a disabled type in `new post` always reads `run bartleby enable blog <type>`, whatever shape the type has.
- `bartleby new page TITLE [--dir DIR]` writes `content/<slug>.md`, or `content/DIR/<slug>.md` with `--dir`, holding `title` in its front matter and a one-line body; the slug comes from the title, any title round-trips through the front matter, and the directory is created when missing.
  - `--dir` is a relative path under `content/`; an absolute path or one that holds `..` is refused (exit 2).
  - When `nav` is explicit and does not list the page, the command appends `- TITLE: <path>` through the shared comment-preserving config writer, after validating the edited config in memory.
  - `nav` lists the page when an entry at any depth targets the file, or when a directory target expands into a section that holds it; a directory that is or holds a content-type path is a listing link, so a page under it gets its own entry.
  - With no `nav`, `bartleby.yml` is left alone and the page joins the automatic navigation.
  - A rerun with the same title leaves the existing page alone, exits 0, and appends the `nav` entry again when it is missing.
  - Usage errors (exit 2) that write nothing: a title with no letter or digit, an existing file at the destination whose title differs or that has no title, a destination that cannot be read as UTF-8 text (a directory, for one), and a page that cannot be written (a `--dir` that names a file, for one).
  - Text output is one line for the page and one for `nav`; `--quiet` hides it.
    JSON: `status`, `path` (project-relative), `created`, `config`, and `nav` with `title`, `target`, and `status` (`appended`, `present`, or `automatic`).
- The scaffold home page and the scaffold README quickstart lead with `bartleby new page`.
- The feature tour has one section per reference feature, in alphabetical order by feature name (Admonitions through Tooltips), followed by Embeds and Not Shown Here.
  Each feature shows its source beside a visible result, and the attribute-list example is a link styled as a button.

### Content Types

- A content type is a named block under `content_types`; `path` (a directory under `content/`) is its only required key.
- Keys and defaults: `enabled` `true`, `url_base` none, `url_format` none (placeholders `{slug}`, `{date:FORMAT}`, `{title}`, `{categories}`), `taxonomies` `[]`, `feeds` `[]` (allowed `rss`, `atom`), `readtime` `false`, `excerpt_separator` none, `pagination.enabled` `false`, `pagination.per_page` `10`, `pagination.url_format` `page/{page}`, and `metadata.<field>` with `type` (required; `string`, `integer`, `boolean`, `date`, `list`), `required` `false`, and `choices`.
- A site may define any number of content types, and no content type exists until the site adds one; the plain scaffold has none.
- `bartleby enable SHAPE NAME` adds a content type to `bartleby.yml`.
  - `SHAPE` is a template and `blog` is the only one; `NAME` is the instance name (ASCII letters, digits, `-`, and `_`), so one shape can be enabled under several names.
  - The blog block is `path: NAME/posts`, `readtime: true`, `excerpt_separator: "<!-- more -->"`, `taxonomies: [tags]`, `feeds: [rss, atom]`.
  - The command adds the `tags` taxonomy (`slug_format: "{slug}"`) when the site lacks it.
  - When `nav` is explicit and has no entry pointing at `NAME/`, it appends `- <Title>: NAME/`, where the title is the name with `-` and `_` turned into spaces and title-cased; a site without `nav` is left to auto-navigation.
  - It creates no content directory or file.
  - A name that is already defined and enabled changes nothing; a name that is defined and disabled gets `enabled: true` and keeps every other key, and the `SHAPE` argument is ignored in both cases.
  - The edited config is validated in memory before the write.
  - JSON: `status`, `action`, `shape`, `name`, `file`, `enabled`, `changed`.
- `bartleby disable NAME` sets `enabled: false` on the block and deletes nothing; it takes no shape, and an undefined name is a usage error (exit 2).
  JSON: the same fields without `shape`.
- A disabled type produces no output on any surface: its whole `path` is excluded from content discovery (pages and co-located assets), and it has no listing, feeds, or place in the site feed.
  Its `nav` entry stays in the file, and the build warns about a `nav` entry whose URL is `/NAME/`.
  The block is still parsed and validated.
- Feeds:
  - An enabled type with `feeds` writes `<name>/feed.xml` (RSS) and `<name>/atom.xml` (Atom) under the output directory, named by the type's name, not its `path` or `url_base`.
  - An empty `feeds` is the per-type opt-out.
  - A type with `feeds` and no published pages still writes a valid feed with zero entries.
  - The combined site feed is `feed.xml` and `atom.xml` at the output root, controlled by `site.feed.enabled`, `formats`, `include`, `limit`, and `title`; an empty `include` merges every enabled type that has `feeds`.
  - `site.feed.enabled: false` removes only the combined feed.
  - Only published pages become entries, including under `--include-drafts` and `serve`.
- `new site --blog` and `enable` share one merge path, so the two cannot write different blocks.
- `bartleby new post` and `bartleby schema NAME` both read the content type from `bartleby.yml`; `schema` reports `enabled: false` for a disabled type.
- The combined site feed is written only when at least one enabled type has `feeds`. [D-0006]
  A site where no enabled type has `feeds` writes no `feed.xml` or `atom.xml` at the output root and no site-feed link in any page head. [D-0023]
- `SHAPE` must be a defined shape, checked by argparse before the name is read; for a name that already exists the shape is echoed in the JSON `shape` field and not applied. [D-0016]

### Content and Front Matter

- Discovery walks `content/` recursively in sorted path order: every `.md` file is a page, every other file is a co-located asset.
  A project with no `content/` directory fails the build with a labeled error.
- `exclude_patterns` (default `["_drafts/**", "_*.md", ".git/**"]`; a configured list replaces the default) skips paths relative to `content/`.
  A pattern ending in `/**` matches that directory and everything under it, a pattern with no `/` matches any single path segment, and any other pattern matches the whole path; matching is case-sensitive `fnmatch`.
- A page belongs to the first content type whose `path` is a directory prefix of its source path; a page under no type is a static page (URL only: no listing, feed, read time, excerpt, or metadata schema).
  A content type with `enabled: false` contributes no pages and no assets.
- Front matter is a YAML mapping between a first line that is exactly `---` and the next line that begins with `---`.
  A file without the opening line, or without a closing line, has no front matter and is all body; an empty block is valid.
  Invalid YAML or a non-mapping block fails the build with the file, the front matter line, and a fix hint.
- Standard fields and defaults: `title` (the filename without its extension), `description` (none), `date` (none), `draft` (`false`), `template` (none), `url` (none), `url_base` (none), `slug` (none), `authors` (`[]`; a scalar becomes a one-item list).
- `date` accepts a YAML date, a YAML datetime (the time is dropped), or an ISO date string.
- Any other key that names a taxonomy declared under `taxonomies` becomes a list of strings on `page.taxonomies`; every remaining key goes to `page.custom_metadata`.
  Custom metadata keeps strings, integers, booleans, dates, and lists (items coerced to strings).
- Drafts: a page with `draft: true` is dropped from `bartleby build` unless `--include-drafts` is passed, and `bartleby serve` always includes drafts.
  The filter runs before the `on_files` hook, and a co-located asset whose directory holds only draft pages is dropped with them.
  "Published" means `draft` is false, and the build, `content list`, feeds, the sitemap, and the agent files share that one selection.
- Authors come from `authors_file` (default `.authors.yml`): a root `authors:` mapping of id to `name` (required), `description`, `avatar`, and `url`.
  A missing file means no authors; a repeated id, a non-mapping entry, or a missing `name` is an `AuthorError` that names the file, the id, and a fix.
  Templates get `page.authors` as `Author` objects with `key`, `name`, `description`, `avatar`, and `url`, in front matter order.
- Metadata validation runs after draft filtering and before URL generation and rendering; it collects every problem across all pages and fails the build (and `bartleby validate`) with one line per problem.
  - An empty `title` is rejected on every page.
  - An author id the authors file does not define is rejected on every page, and the message lists the known ids.
  - For a page in a content type, `content_types.<type>.metadata.<field>` checks `type` (required; one of `string`, `integer`, `boolean`, `date`, `list`), `required` (default `false`), and `choices` (default none).
    `integer` rejects booleans, `date` accepts a date or an ISO string, and fields the schema does not name are allowed.
  - The message format is `<file>: content_types.<type>.metadata.<field>: <message> (fix: <hint>)`.
- Excerpts exist only for a page in a content type that sets `excerpt_separator` (no default).
  The excerpt is the text above the separator, or the first paragraph when the page has no separator, taken after shortcodes expand.
  `page.excerpt_html` is the rendered, cross-reference-rewritten HTML (listings and taxonomy templates); `page.excerpt` is its plain text (feeds, `llms.txt`); both are empty strings otherwise.
- `readtime: true` on a content type (default `false`) sets `page.readtime` to whole minutes at 265 words per minute over the raw Markdown body, minimum 1.
- A `date` that is not an ISO date (a string in another format, an impossible date such as `2026-02-30`, or a value of another type) is a metadata error on that page, collected with the others, with the hint `use YYYY-MM-DD`. [D-0023]
- Custom metadata keeps floats and mappings, a null value reads as an absent key, and a float in an `integer` field is a metadata error. [D-0023]
- A `draft` value that is not a boolean is a metadata error with the hint `use true or false without quotes`. [D-0024]
  The commands that read pages without validating them (`content list`, `content get`, `export`, `schema taxonomies`, `generate-skill`) log one warning per rejected `date` or `draft` value and treat a page whose `draft` was rejected as a draft.
- Planned (decided fixes): `hidden` is a standard field, default `false`, and a value that is not a boolean is a metadata error with the hint `use true or false without quotes`. [D-0039]
  Planned (decided fixes): a page with `hidden: true` is published: it is rendered at its URL with its Markdown variant and its JSON-LD, and links to it resolve, but it is left off every list: the navigation, listings and taxonomy pages (it adds no terms), previous and next links, feeds, the sitemap, the search index, `llms.txt`, `llms-full.txt`, and `content-index.json`. [D-0039] [D-0044]
  Today no `hidden` key exists, and the only way to keep a built page off the lists is to leave it out of an explicit `nav`, which removes it from the navigation alone.

### URLs and Assets

- Every page gets one `output_url`, assigned before rendering; it starts and ends with `/`, doubled slashes collapse, and the page is written to `<output_url>/index.html`.
  Cross-references, navigation, the sitemap, feeds, search, and the agent files all read that field.
- Precedence: front matter `url` (used as written, then normalised), then the content type's `url_format` and `url_base`, then the path-based default.
- Path-based default: the URL mirrors the source path under `content/`, and `index.md` maps to its directory.
  It applies to static pages and to a content type that sets neither `url_base` nor `url_format`.
- `url_base` without `url_format` gives `/{url_base}/{slug}/`; subdirectories under the type's `path` do not appear in the URL.
- `url_format` gives `/{url_base}/{formatted}/`, or `/{formatted}/` at the site root when the type has no `url_base`.
- `url_format` placeholders: `{slug}`, `{title}` (the slugified title), `{date}` (ISO `%Y-%m-%d`), `{date:FORMAT}` (strftime), and `{categories}` (the slug of the page's first `categories` taxonomy value, empty when it has none).
  Any other placeholder is rejected, and so is `{date}` on a page with no date.
- The slug is the front matter `slug` when set, otherwise the filename stem; both pass through python-slugify with `&` mapped to `and`.
- Front matter `url_base` replaces the content type's `url_base` for that page and has no effect on a static page.
- Co-located assets follow the page's output URL, not the source path.
  - An asset whose source directory holds exactly one page is copied to `<that page's output_url>/<file name>`.
  - An asset whose directory holds no page is copied at its source path under the output root.
  - An asset whose directory holds more than one page fails the build with one labeled error per page ("split it into one bundle directory per page"); a shared directory with no assets is legal.
  - Asset references in Markdown are not rewritten; a relative reference works because the asset lands beside the page's `index.html`.
- Static copying order, later writes winning at the same path: the theme chain's `static/` directories from root layer to leaf, the project `static/` directory to the output root, the compiled theme CSS, then co-located assets.
  A project `static/robots.txt` replaces the generated one.
- `urls.absolute_url(site_url, path)` is the single builder for site-absolute URLs: it joins `site.url` and a path with exactly one `/`, and seo, the sitemap, feeds, `llm`, and the agent surface all call it.
- An unknown `url_format` placeholder is a `config_error` at `content_types.<name>.url_format` when the config loads, and a `{date}` placeholder on a dateless page is a page error collected with the metadata errors, with a hint to add a `date` or drop the placeholder. [D-0023]
- Two pages written to the same output file fail the build with one error that names both source files, and `validate` reports it as `E002`; the hint offers `slug` or `url` for a content page and a config or term change for a generated page, and generated listing and taxonomy pages are part of the check. [D-0023]
  A page whose `url` puts it at or inside a file the build writes (`/index.html`, `/sitemap.xml`, `/llms.txt`, `/schema.json/x/`) is a build error with a hint, except a published page at `schema.json` or `content-index.json` itself, which is the `agent_surface_error` the Agent Surface entry names.
- Planned (decided fixes): when a file from `static/` or a co-located file and a file the build writes land on the same output path, the build logs one warning that names both files and says which one won; the winner does not change, and `static/robots.txt` stays the documented override and logs nothing. [D-0029] [D-0036]
  Today a co-located `index.html` beside a page, `static/<url>/index.html`, or `static/404.html` replaces the rendered page, and a generated file (the sitemap, a feed, `llms.txt`, an agent file, a Markdown variant, the search index) replaces a static file at its path, each with no message.
- Planned (decided fixes): with neither `url_base` nor `url_format`, a front matter `slug` replaces the last path segment of the page's URL, for a page in a content type or outside one; for an `index.md` it replaces the directory name, and the other pages in that directory keep their URLs; the page's path is the same under `serve` and `build`, since `url_base` is a content type's path prefix and not the site's address. [D-0037] [D-0041]
  Today `slug` is read only under `url_base` or `url_format`, and on the path-based default it is ignored with no message.
- Planned (decided fixes): a file beside a listing intro belongs to the listing and is copied to the listing's URL, and an intro never makes its directory a shared one. [D-0038]
  Today the intro counts as one more page of its directory, so an intro, one post, and a file beside them fail the build with the shared-directory error.
- A page bundle's `index.md` takes its directory name as the slug under `url_base` or `url_format`; an `index.md` directly in the type's `path` keeps the slug `index`. [D-0023]

### Markdown Pipeline

- Rendering is Python-Markdown with output format `html`; one renderer per build renders every page body, every excerpt, and every listing intro.
- Dependency floors in pyproject.toml are `markwright>=0.5.0`, `markdown>=3.11.1`, and `pymdown-extensions>=11.0.1`; the lock holds markwright 0.5.0, markdown 3.11.5, and pymdown-extensions 12.2.
- Load order is fixed: the markwright extensions, the bundled pymdownx and Python-Markdown extensions, any extra names from `markdown_extensions`, then Bartleby's accessibility pass last.
  The order keeps the `markwright.fence` preprocessor (priority 40) ahead of `pymdownx.superfences` (priority 25), with the fence postprocessor injecting labels after superfences writes its HTML.
- Bundled extensions, always loaded:
  - pymdownx: `superfences`, `highlight`, `inlinehilite`, `tabbed`, `details`, `tasklist`, `arithmatex`, `keys`, `mark`, `caret`, `tilde`, `critic`, `smartsymbols`, `emoji`, `snippets`, `blocks.caption`.
  - Python-Markdown: `tables`, `toc`, `attr_list`, `def_list`, `footnotes`, `admonition`, `abbr`, `md_in_html`.
- Bundled options: `pymdownx.tabbed` sets `alternate_style: true`; `pymdownx.arithmatex` sets `generic: true` (math is `\(...\)` and `\[...\]` inside `.arithmatex` elements); `pymdownx.emoji` sets `emoji_index: pymdownx.emoji.twemoji` and `emoji_generator: pymdownx.emoji.to_alt` (emoji are characters, no CDN image).
- `markdown_extensions` (list, default `[]`) takes a bare extension name or a mapping with `name` and `config`.
  A name outside the bundled set is appended after it; `config` merges key by key over the bundled options for that extension, override keys winning.
  `emoji_index` and `emoji_generator` are dotted-path strings resolved to callables, and a path that names nothing is a `ConfigError` at `markdown_extensions.pymdownx.emoji.<key>`.
  No setting removes a bundled pymdownx or Python-Markdown extension.
- The `markwright:` section (mapping, default `{}`) has the shape of a `markwright.toml`: `enable` or `disable` (not both), `warn`, and one option table per extension.
  markwright validates it at config load through its public config API (`config_from_mapping`, `selected_extensions`, `extension_configs`), and a rejected section is a `ConfigError` under the `markwright` key path for `validate`, `config set`, `--set`, and the build.
  Bartleby loads whatever markwright selects; with no section that is all fifteen extensions of markwright 0.5.0: `youtube`, `slideshow`, `image_compare`, `codepen`, `twitter`, `instagram`, `fence`, `highlight`, `button`, `lightbox`, `mermaid`, `icons`, `grid`, `annotate`, `tabs`.
- Bartleby keeps markwright's option defaults with two exceptions: `warn` is `true` unless the section sets it, and `icons.packs` gets the bundled pack directories.
  Each distinct markwright `ConfigWarning` is logged once as a build warning.
- Only `bartleby.yml` counts: a `markwright.toml` or a `[tool.markwright]` table in `pyproject.toml` beside the config is ignored, and the build logs one warning that names it.
- Embeds load eagerly by default; a site opts in to click-to-load with `load: click` in an embed's option table (`lazy` is YouTube only).
  markwright emits the preview markup (`.mw-embed` with `data-mw-load="click"`, `data-mw-version`, `data-mw-embed`, `data-mw-script`, a `template.mw-embed-content`, and a `button.mw-embed-load`) and ships no script or CSS.
  The `base` theme ships `js/click_to_load.js` and `css/click_to_load.css`, linked only on a page whose body, listing intro, or printed excerpts hold `data-mw-load="click"`; the script swaps the preview for the live markup on click, injects each provider script once per page, calls the provider's processor, and leaves any markup version other than `1` alone.
- Render diagnostics: when `warn` is on, each diagnostic markwright records while it renders a page body is one build warning, printed as `<source path>:<file line>: <message> (fix: <hint>)`.
  - The reasons with their own message and hint are `unclosed`, `stray-closer`, `card-outside-grid`, `disallowed-environment`, `no-target`, `malformed-marker`, and `unmatched-marker`; any other reason names the directive and the reason, and its hint points at markwright's docs.
  - The file line counts the front matter; it is dropped when markwright gives no line, when `on_page_read_source` replaced the source, or when a shortcode or an `on_page_markdown` hook changed the page's line count.
  - Each `[environment NAME]` directive outside `markwright.fence.allowed_environments` is one warning (`[environment NAME] is not in markwright.fence.allowed_environments and stays in the code block`), so a name written twice on a page warns twice; the directive stays in the code block.
  - A diagnostic is a warning in every mode, `--strict` included; `markwright.warn: false` silences all of them; `lint` and `export --include-html` print the same lines.
  - The report is markwright's own, read through its public API; Bartleby walks no fenced blocks itself.
- Per-page render order: the `on_page_read_source` hook may replace the source, shortcodes expand, `on_page_markdown` runs, the body renders, `on_page_content` runs; `page.toc` holds the renderer's TOC tokens for every theme.
  `bartleby lint` and `export --include-html` render through the same path as the build, so they read the HTML the built page embeds.
- `tests/test_markwright_contracts.py` pins the HTML hooks of the seven extensions added at markwright 0.5.0 (`button`, `lightbox`, `mermaid`, `grid`, `annotate`, `tabs`, `icons`); the contracts of the other eight are covered in `tests/test_markdown_pipeline.py` and `tests/test_markwright_config.py`.
- Consecutive `[tab NAME]` ... `[/tab]` blocks render as one tab set with the `pymdownx.tabbed` alternate-style classes plus `mw-tabs`; the `pymdownx.tabbed` `===` syntax renders the same set markup without `mw-tabs`.
- Bartleby supplies `markwright.icons.packs` for the `octicons` and `lucide` packs, so `:octicons-NAME-SIZE:` and `:lucide-NAME:` shortcodes render inline SVG; a site's own `packs` entries merge over the two defaults, and a relative directory resolves against the config file's directory.
- A `mermaid` fence at column 0 or indented under a list item renders as `pre.mermaid`; one inside a block quote stays a highlighted code block.
- `pymdownx.highlight` has the bundled options `anchor_linenums: true`, `line_spans: __span`, and `linenums_style: pymdownx-inline`, so a numbered code block is a `pre > code` with linked line numbers.
  A site override `linenums_style: table` wins, keeps `anchor_linenums`, and renders `table.highlighttable`.
- A `markdown_extensions` entry that is a mapping without a `name` key (the mkdocs shape, `- toc: {permalink: true}`) is a `config_error` whose hint shows the native shape, `name: toc` with `config: {permalink: true}`. [D-0023]
- An extension name that cannot be imported is a `config_error` at `markdown_extensions.<name>`, raised when the config loads so `validate` reports it. [D-0023]
  An option an extension refuses (`config: {permalnk: true}` under `name: toc`) is a `config_error` too, raised when the renderer is built or at the first page that uses the option, by every command that renders.

### Shortcodes

- A shortcode is a Jinja2 fragment called from Markdown with `[% name key="value" %]`; names start with a letter or `_` and continue with letters, digits, `_`, or `-`.
- Block form: when a closing tag `[% /name %]` appears anywhere later in the page, everything between the two tags is the shortcode's `content`, with surrounding whitespace trimmed.
  Inline form: with no later closing tag, the tag stands alone and `content` is an empty string.
- The first matching closer ends a block, so a shortcode cannot nest inside itself, and shortcode tags inside a block's content are passed through as text, not expanded.
- Arguments are `key="value"` pairs with double quotes; every value is a string, a value cannot hold `"` or `%`, and any other argument form is ignored without a message.
- Shortcode syntax inside a fenced code block (backtick or tilde fences) or an inline code span stays literal.
- Lookup is `shortcodes/<name>.html` on the Jinja2 search path: `overrides/`, `templates/`, the project root, then the theme chain leaf-first.
  There are no built-in shortcodes; no bundled theme ships one.
- The fragment's context is `page` (the page being rendered), `build` (`date`, `bartleby_version`), one variable per argument, and `content`; `site`, `config`, `nav`, and `data` are not available.
  Autoescaping applies, so `{{ content }}` and argument values are HTML-escaped unless the fragment marks them `| safe`.
- Shortcodes expand first: before the `on_page_markdown` hook and before Markdown renders, so a fragment's output is parsed as Markdown, and excerpts are cut from the expanded source.
- An unknown shortcode fails the build with `<page>: unknown shortcode 'NAME' (fix: create shortcodes/NAME.html under your project's templates/ directory, or fix the name in the page)`; failures on every page are collected into one report, and there is no silent passthrough.
- `bartleby generate-skill` lists the shortcode names found in those same search locations in the generated skills.
- Known gap: shortcodes in a listing intro (`content/<type>/index.md`) are not expanded and reach the page as literal `[% %]` text.
- `validate` and `render` expand shortcodes through the build's render phase, with the full context (`page`, `build`, the arguments, `content`) and the site's own theme chain, and `validate` reports an unknown shortcode as an error. [D-0020]
- A Jinja error raised inside a shortcode fragment is a labeled page error that names the page and the shortcode, collected with the other page errors, with a hint that names the fragment file. [D-0023]

### Cross-References

- Authors link pages by source file: a link whose path ends in `.md` is rewritten to the target page's `output_url`, and a `#fragment` is carried over unchanged.
- The rewrite works on rendered HTML and reads only double-quoted `href="..."` attributes.
- A relative path resolves against the directory of the file that holds the link; a path with a leading `/` resolves from `content/`; `..` segments above `content/` are clamped to it.
- Left as written: bare `#anchor` links, scheme-relative `//` links, anything containing `://`, `mailto:` and `tel:` links, links to non-`.md` files (assets included), single-quoted `href` attributes, and `src` attributes.
- Three kinds of HTML are rewritten: each page body, each `excerpt_html`, and each listing intro (links there resolve relative to `content/<type>/index.md`).
  Links written in templates are not rewritten.
- The rewrite runs after every page body has rendered (after the `on_page_content` hook) and before any template renders.
- Targets are the pages in the build, so a link to a draft or an excluded file is unresolved in a normal build.
- An unresolved link stays as written and logs `crossref: <source> -> <target>: link target not found: <target>`; a link that appears in both a body and its excerpt is reported once.
- `--strict` turns unresolved links into a failed build, with one labeled `strict mode: unresolved cross-reference` error per link.
- `bartleby validate` reports unresolved links as errors, and `bartleby lint` reports them through the `broken-crossref` rule.
- Fragments are not checked against the target page's headings.
- A markwright `[button URL TEXT]` whose URL is a `.md` path is rewritten to the page's output URL, and a button to a missing `.md` file is an unresolved link like any other.
- Known gap: text that looks like `href="x.md"` inside an inline code span is treated as a link: it is rewritten when the target exists and reported as unresolved when it does not (fenced code is unaffected because Pygments escapes the quotes).

### Navigation

- `nav` in `bartleby.yml` (a list, absent by default) is the explicit navigation: each entry is a one-key mapping of title to target.
  With no `nav`, Bartleby generates the navigation from the content tree.
- Explicit targets:
  - A `.md` path relative to `content/` links that page.
  - A list makes a section with those entries as children; the section has no URL of its own, and its `index_url` is the URL of a direct child whose source file is `index.md`.
  - A directory target ending in `/` expands into a section built from that directory.
  - A directory that is a content-type `path`, or contains one, stays a single link to `/<dir>/` (the generated listing), so posts stay out of the tree.
  - Any other string becomes the link `/<target>/`.
- A directory section holds the pages directly in the directory as children sorted by title (case-insensitive), with subdirectories nested as sections titled from the directory name (`-` and `_` become spaces, title case).
  Its `index.md` supplies the section's `url` and `index_url` and stays the first child.
- Auto-nav: each top-level page is a link and each top-level directory is a directory section (or a listing link when it is or contains a content-type path), all sorted by title, case-insensitive.
- To give pages inside a content type a sidebar tree, the author lists those pages under a section in `nav`.
- Templates receive `nav` as a list of `NavItem` objects with `title`, `url`, `children`, `page`, `is_section`, and `index_url`; plugins can replace the tree in the `on_nav` hook.
- `page.previous` and `page.next` follow the depth-first order of the pages in the nav; a page the nav does not hold has neither.
- A nav entry that links to a disabled content type logs a warning that names the entry and the type.
  Known gap: the warning fires only when the entry's URL is `/<name>/` of the disabled type, so a type whose `path` differs from its name logs nothing for a nav entry by either spelling, and the entry by name becomes an empty section. [D-0048]
- Layout is controlled by `theme.features` (default `[]`; the scaffold enables `nav.sidebar`), and both bundled themes implement every name below.
  - `nav.sidebar`: the section tree renders as a sidebar; the whole nav without tabs, or the children of the top-level section that holds the current page with tabs.
  - `nav.tabs`: top-level entries render as header tabs, and the sidebar title is the section itself.
  - `nav.section-index`: a section's index page is the section's own entry (the heading links to `index_url`) and is not repeated as a child.
  - `nav.toc-fold`: when the page has headings and the sidebar tree holds the page, the headings print under the page's own sidebar entry and the right-hand table of contents column goes away; other pages keep the right column.
  - Under `nav.tabs` with `nav.section-index`, the sidebar title links to the index page and carries that page's folded headings.
- Feature names are Bartleby-native; an mkdocs-material name such as `navigation.tabs` is a config error whose hint gives the native name.
- `bartleby new page` (see Scaffold) appends a `nav` entry for the page it writes only when `nav` is explicit and does not already list the page; with automatic navigation it leaves `bartleby.yml` alone.
- An explicit `nav` target that names a `.md` file that does not exist under `content/` is a `config_error` that names the entry and carries a closest-match hint, in `build`, `validate`, and `serve` rebuilds. [D-0019]
  A target whose file exists but whose page is not in the build (a draft, an excluded file) is left out of the nav with a warning. [D-0023]
- A `nav` target that carries a URL scheme (`https://example.org/x`, `mailto:`) is an external link, passed through as written, and its `NavItem` reports `external` as true; a URL that cannot be parsed is a `config_error`. [D-0023]
- Planned (decided fixes): an explicit `nav` target that names a hidden page is left out of the nav with a warning, as a draft target is, and automatic navigation leaves hidden pages out. [D-0044]
  Today no `hidden` key exists.

### Taxonomies and Listings

- A taxonomy is declared under `taxonomies.<name>` (a mapping) with `slug_format` (default `{slug}`), and a content type opts in through its `taxonomies` list (default `[]`); naming an undeclared taxonomy there is a config error.
- A page sets terms with a front matter key equal to the taxonomy name.
  Only pages in an enabled content type that opts in contribute terms; a term's name is the value as written, and its slug is `slug_format` with `{slug}` replaced by the slugified value.
- Generated pages, from one opt-in, at two scopes:
  - Global: an index at `/<taxonomy>/` and a term page at `/<taxonomy>/<slug>/`, covering every opted-in type.
  - Scoped: an index at `/<type>/<taxonomy>/` and a term page at `/<type>/<taxonomy>/<slug>/`, created once a page of that type carries a value.
  - Titles keep the scopes apart: `Tags` and `Tags: python` globally, `Tags in Blog` and `Tags in Blog: python` scoped.
- `taxonomies.term_url(taxonomy, slug, content_type=None)` is the single URL builder for term pages, used by page generation and by `page.taxonomy_links`.
  `page.taxonomy_links` maps each taxonomy to `TermLink` objects (`term`, `url`): a page in a content type links to that type's scoped term page, a page outside any type links to the global one, and `url` is `None` when the term has no page.
- A term page lists its pages newest first by `date`, undated pages last; term pages and taxonomy indexes are not paginated.
- Term pages render with the template type `taxonomy` and indexes with `taxonomy_index`.
  Their `page.custom_metadata` carries `taxonomy_name`, `taxonomy_kind` (`index` or `term`), and on term pages `taxonomy_term` and `posts`.
- The template context key `taxonomies` is `{"global": {name: TaxonomyData}, "by_content_type": {type: {name: TaxonomyData}}}`; `TaxonomyData` has `name`, `terms`, and `content_type`, and each term has `name`, `slug`, `pages`, and `count`.
- Every enabled content type gets a generated listing at `/<type name>/`, titled with the type name in title case, rendered with the template type `list`.
  It lists the type's non-draft pages newest first, undated last; drafts stay off listings even under `--include-drafts`.
- A listing's intro is the rendered body of `content/<type name>/index.md` when that file exists; it appears above the list, and under pagination only on the first page.
- Pagination is per content type: `pagination.enabled` (default `false`), `pagination.per_page` (default `10`), `pagination.url_format` (default `page/{page}`).
  Page 1 stays at `/<type>/` and page N is at `/<type>/<url_format with {page}>/`; a type with no pages still gets one listing page.
- A listing's `page.custom_metadata` carries `listing_kind` (`content_type`), `posts`, `intro_content`, and, when paginated, `paginator` (`items`, `page_number`, `total_pages`, `has_next`, `has_prev`, `next_url`, `prev_url`, `page_range`).
- Generated pages have a `source_path` that starts with `__generated__` and report `page.generated` as true; they are in the template `pages` list and the sitemap, and outside the nav, search index, feeds, and agent files.
- A disabled content type gets no listing, no taxonomy terms, and no scoped taxonomy pages.
- Known gap: the listing URL, the scoped taxonomy URLs, and the intro file lookup all use the content type's name, not its `path` or `url_base`, so a type whose pages live at another URL prefix still lists at `/<name>/`.
- `content/<name>/index.md` for an enabled content type named `<name>` is the listing intro only and is never built as a static page, so `/<name>/` appears once in the sitemap and not in the search index or the Markdown variants, and `render` and `content get` do not accept the intro's path. [D-0023]
- Planned (decided fixes): `draft: true` on a listing intro leaves the intro out of the listing unless drafts are included (`--include-drafts`, `serve`); the listing itself is still built. [D-0030]
  Today `draft` on an intro has no effect, so its text is published.
- Planned (decided fixes): `hidden: true` on a listing intro has no effect and logs a warning that names the file. [D-0044]
  Today no `hidden` key exists.
- Term values that slugify to the same slug before `slug_format` applies (`Python` and `python`, or `C` and `C++`) are one term holding the pages of both, named by the first spelling in source-path order. [D-0023]

### Templates

- Templates are Jinja2, with autoescaping on for `.html`, `.htm`, and `.xml` and trailing newlines kept.
- `templates.template_search_bases()` is the single source of the search cascade: the project's `overrides/`, the project's `templates/`, the project root, then each theme layer's `templates/` directory leaf-first.
  `{% extends %}`, `{% include %}`, and shortcode lookup all follow it, so a project file beats a theme file of the same name and a child theme beats its parent.
- Each page has a template type: `taxonomy` (term page), `taxonomy_index`, `list` (listing), `post` (a page in a content type), or `page` (a static page).
- `templates.resolve_template_name()` picks the per-page template; the first candidate that exists wins, in this order:
  - Front matter `template`, used as written with no existence check and resolved on the full search cascade.
  - For a term page of a content type: `<type>/taxonomy/<taxonomy>.html`, then `<type>/taxonomy.html`.
  - `<type>/<kind>.html`, then `<type>/base.html`, for a page with a content type.
  - `defaults/<kind>.html`.
  - `<kind>.html`, then `page.html` for any kind except `page`.
- Candidates are checked in `overrides/`, `templates/`, and the theme layers (not the project root).
  When none exists, the build logs the candidate list and Jinja2 fails on the last candidate by name.
- The context contract, present for every page: `site` (`title`, `url`, `description`, `author`, `default_image`, `twitter`, `language`), `page`, `nav`, `pages` (every page, generated ones included), `taxonomies`, `config` (the full parsed config), `build` (`date`, `bartleby_version`), `data`, `extra_css`, `extra_js`, `seo` (`og`, `twitter`, `canonical`), `feed_links`, `jsonld` (a serialized string), and `markdown_url` (`None` when the page has no Markdown variant).
- `page` is the `Page` object itself, so every attribute is reachable.
  The template-facing names are `title`, `description`, `date`, `draft`, `content`, `url`, `excerpt`, `excerpt_html`, `readtime`, `authors`, `taxonomies`, `taxonomy_links`, `custom_metadata`, `toc`, `asset_usage`, `previous`, `next`, `content_type_name`, `source_path`, and `generated`.
- The global function `feature(name)` returns whether `name` is in the site's `theme.features`.
- `data/` files load into `data` keyed by file stem: top-level `.yaml`, `.yml`, and `.toml` files only.
- `extra_css` and `extra_js` (lists, default `[]`) pass through to the context, and the bundled themes emit a `<link>` or `<script>` for each.
- `404.html` renders from the `404.html` template through the same cascade, with a synthetic page titled `404 - Not Found` at `/404.html`.
- Seams for code: the `on_env` hook receives the Jinja2 environment and is the place to register custom filters and globals (there is no config key for filters and Bartleby registers none of its own); `on_page_context` may replace a page's context; `on_post_page` receives the final HTML.
- A template error on any page is collected with the page's source path, and the build fails with every such error in one report, leaving the previous output in place.
- Known gap: docstrings and docs/content/concepts/templates.md call the lookup "six-level", but a term page of a content type has up to seven candidates and a static page has two.

### Theme System

- A theme is a directory that holds a `theme.yml` manifest and optional `templates/`, `static/`, and `icons/` directories, plus the optional Tailwind sources `tailwind.css`, `tailwind.config.js`, and `safelist.txt`.
- Manifest keys: `name` (string, required), `version`, `description`, `extends` (strings, optional), and `features` (list of native feature names, default empty).
  A missing manifest, a missing `name`, a key of the wrong type, or an unknown feature name is a `ThemeError` (CLI code `theme_error`, exit 1) that names the directory or file and carries a fix hint.
- `theme:` in `bartleby.yml` selects a theme with exactly one of `theme.name` (a bundled theme: `base`, `material`, `scrivener`), `theme.path` (a directory, absolute or relative to the project), or `theme.package` (an entry point in the `bartleby.themes` group whose loaded value is a `Path` or `str` naming an existing directory).
  Setting more than one is a config error.
  Setting none selects `scrivener`.
- `extends` resolves in this order: a bundled theme of that name, a sibling directory of the extending theme, an entry point in `bartleby.themes`.
  The resolved chain is leaf-first, and for any template, static file, icon, or Tailwind source the nearest layer that has the file wins.
  A cyclic chain is an error that prints the cycle.
  Bundled themes and path or package themes resolve through the same loader and the same layout.
- The Jinja search order is project `overrides/`, project `templates/`, the project root, then each theme layer's `templates/` leaf-first.
  The per-page template candidates are `<type>/taxonomy/<taxonomy>.html` and `<type>/taxonomy.html` (taxonomy pages in a content type), `<type>/<template-type>.html`, `<type>/base.html`, `defaults/<template-type>.html`, `<template-type>.html`, then `page.html`; a front matter `template` value names the template directly.
- The feature vocabulary is nine names: `search`, `search.highlight`, `nav.tabs`, `nav.sidebar`, `nav.toc-fold`, `nav.section-index`, `nav.back-to-top`, `content.code.copy`, `color-mode.toggle`.
  `theme.features` in `bartleby.yml` and `features` in a manifest accept only these names.
  `theme.features` defaults to an empty list, so a site with no list gets none of them; the scaffold writes `search`, `search.highlight`, `nav.sidebar`, `nav.back-to-top`, `content.code.copy`, and `color-mode.toggle`.
- Templates test a feature with the `feature('<name>')` global.
  A feature enabled in config that no manifest in the chain declares is a build warning, not an error.
- The theme vocabulary (config keys, feature names, design tokens) is Bartleby-native with no alias layer.
  The rule covers config vocabulary only; it does not cover CSS class names an author attaches in Markdown. [D-0011]
  The mkdocs-material names `navigation.tabs`, `navigation.sections`, `navigation.indexes`, and `navigation.top` are config errors that name the native replacement; every other unknown feature name is a config error that lists the nine.
  `theme.palette` and `theme.font` are config errors that point at `theme.tokens`, and `theme.color_mode.toggle` is a config error that points at the `color-mode.toggle` feature.
- The other `theme` keys are `theme.color_mode.default` (`light` or `dark`, unset by default), `theme.icon_packs` (pack name to flag, default empty), `theme.logo`, and `theme.favicon` (a path under `static/` becomes root-relative; a URL or rooted path is kept).
- `theme.tokens` is a flat map of dotted names to string CSS values (default empty); a non-string value is a config error and names are not validated.
  A token `color.primary` becomes the custom property `--bb-color-primary` in a `:root` block.
  The bundled themes read `color.primary`, `color.accent`, `color.bg`, `color.text`, `color.bg-dark`, `color.text-dark`, `font.text`, `font.code`, `radius`, and `logo.height`; `scrivener` also reads `font.ui`; `base` reads none.
  Tokens reach the page only after `bartleby theme compile` runs.
- `bartleby theme compile [--refresh]` writes `.bartleby/tokens.css` (always, empty when there are no tokens), `.bartleby/input.css` (imports `tokens.css`, then the nearest `tailwind.css` in the chain, or the three `@tailwind` directives when no layer has one), and `.bartleby/theme.css`.
  It passes the nearest `tailwind.config.js` as `--config` and scans `templates/**/*.html` in every theme layer plus the project's `overrides/`, `partials/`, `shortcodes/`, and `templates/`.
  The result reports `css_path`, `binary` (`path`, `cached`, or `downloaded`), `duration_ms`, and `classes_scanned`; a Tailwind failure is a `theme_compile_error`.
- The Tailwind standalone binary is pinned at 3.4.17 and resolves in this order: `tailwindcss` on `PATH`, the cached binary at `$XDG_CACHE_HOME/bartleby/tailwindcss-3.4.17` (or `~/.cache/bartleby/`), then a download from the Tailwind GitHub release checked against a recorded SHA-256 digest per platform.
  `--refresh` skips `PATH` and the cache.
  Users need no Node toolchain.
- The build uses `.bartleby/theme.css` as `css/main.css` only when the file exists and is at least as new as every file in the project's `templates/` and in the `templates/` of every theme layer inside the project; otherwise it uses the theme's shipped `static/css/main.css`.
- The shipped CSS of a bundled theme comes from `just theme-css`, which runs `python -m bartleby.theme_compile [--binary PATH] [THEME ...]`: a package-build command that uses the same content globs as a user site, imports no tokens, minifies into the theme's `static/css/main.css`, and never downloads a binary.
- Each theme's `tailwind.config.js` owns its safelist by reading the sibling `safelist.txt` through `__dirname` (one class per line, `#` starts a comment).
  The compile passes `--content`, which overrides the config's own content list, so a component class that no template references must be in `safelist.txt` or Tailwind purges it.
- `bartleby theme eject [--to DIR] [--force]` copies the resolved chain, flattened with the leaf winning, into one directory (default `themes/<theme-name>`), writes a `theme.yml` with the leaf's `name`, `version`, and `description`, the union of the chain's features, and no `extends`, and prints the `theme: path:` snippet to add.
  An existing destination without `--force` is an error, and the destination cannot be, contain, or sit inside a theme directory of the chain.
  JSON output has `status`, `theme`, `target`, `files`, and `config`.
- `bartleby theme inspect` lists every theme file with the layer that provides it and marks a template `[shadowed by <path>]` when a file in project `overrides/`, `templates/`, or the project root replaces it.
  JSON output has `status`, `theme`, `chain`, and `files`, each file with `path`, `kind` (`template`, `static`, `icon`, `tailwind`), `layer`, and `shadowed_by`.
- `schema.json` carries a `theme` block `{name, chain, features: {enabled, implemented, active}}`; `active` is the intersection of enabled and implemented.
- The dev server watches a theme directory inside the project or at an outside path and rebuilds on a change; bundled themes are not watched.
- Rejected or deferred: a `migrate mkdocs` command, a fourth bundled theme, and a theme marketplace.

### Bundled Themes

- Three themes ship under `src/bartleby/themes/`: `base`, `material`, and `scrivener`.
  `scrivener` is the default for new sites and for the docs site.
- `base` has no visual opinion, no Tailwind sources, and declares no features.
  It owns `base.html` (blocks `head_extra`, `header`, `nav`, `sidebar`, `content`, `toc`, `footer`, `scripts`), `page.html`, `404.html`, `defaults/list.html`, `defaults/post.html`, and the partials `seo_meta.html`, `jsonld.html`, `logo.html`, `header.html`, `footer.html`, `color_mode_toggle.html`, `lightbox.html`, `section_nav.html`, `nav_macros.html` (`holds`, `first_url`), and `toc_macros.html` (`entries`, `tracker`).
  It owns every shared script and vendored asset: Alpine, HTMX, lunr, `search.js`, the click-to-load script and stylesheet, KaTeX with `math.js`, tablesort with `tables.js`, `floating.js`, `tooltips.js`, `annotations.js`, `code_lines.js`, `linked_tabs.js`, Mermaid with `mermaid_init.js`, `lightbox.js`, and the icon files.
  `base.html` also owns the `/css/main.css` link, the feed and Markdown alternate links, the inline `.visually-hidden` and `.skip-link` rules, the skip link, the `lang` attribute, and the color mode pre-paint script.
- `material` extends `base`, declares all nine features, and follows the look and layout of mkdocs-material (a colored header bar, tabs under it, a left section sidebar, a right table of contents); the markup and CSS are Bartleby's own, not a copy.
- `scrivener` extends `base`, declares all nine features, and is Bartleby's own identity: the system sans stack, neutral colors, one accent used for links, the current place, and fence labels, a 2px radius, and a 66ch reading column.
  Neither visual theme downloads a webfont.
- Both visual themes cover every page type with no user styling: home and plain page (`page.html`), listing (`defaults/list.html`), post (`defaults/post.html`), docs page with sidebar and table of contents, taxonomy term (`taxonomy.html`), taxonomy index (`taxonomy_index.html`), and `404.html`.
  `doc_layout.html` is the shared layout for pages, posts, and listings in both themes.
  In `base` alone, taxonomy pages render with `page.html`.
- The docs layout is up to three columns: section navigation, content, and the page's table of contents (`.layout-docs`, with `.layout-docs--no-sidebar` and `.layout-docs--no-toc` dropping an empty column).
  A page with neither a sidebar nor headings is a single reading column (`.layout-prose`).
  The table of contents column hides below 76rem, the layout is one column with the section tree behind a toggle below 60rem, and the header nav wraps below 40rem.
- Layout flags: `nav.sidebar` turns on the left column (the whole nav tree, or with `nav.tabs` the tree of the section that holds the page); `nav.tabs` moves top-level sections into header tabs; `nav.toc-fold` prints the page's headings under its own sidebar entry and removes the right column, only when the page is in the sidebar tree; `nav.section-index` makes a section's index page the section's own entry.
  Under `nav.tabs` with `nav.section-index`, the sidebar title links to the section's index page and carries that page's folded headings.
- Color mode is `data-theme` (`light` or `dark`) on `<html>`, and both themes switch dark styles on `[data-theme="dark"]`.
  With `color-mode.toggle` on, the pre-paint script reads the `localStorage` key `bartleby-color-mode`, then `theme.color_mode.default`, then `prefers-color-scheme`, and both themes include the shared switch from `base` (`role="switch"` with `aria-checked`), which writes the same key.
  With the feature off, `data-theme` is `theme.color_mode.default` or `light`, and no script runs.
  The script and the toggle are never duplicated per theme.
- Material's palette is forest green: primary `#1f801f` (header bar and buttons), light links at the primary mixed 80% toward black, accent `#2e7d32`, dark-mode link `#6fbf6f` and accent `#8fd48f`, page `#ffffff` light and `#1e2129` dark.
- Scrivener's palette is paper `#fafaf9`, ink `#1f2328`, and one forest green `#1a6b1a` for both accent and links; dark mode is paper `#16181d`, ink `#e6e6e3`, and the green mixed toward `#cfeccf`.
- Both themes underline prose links at all times, because neither link color reaches 3:1 against the body text.
- Neither theme draws a colored left rule on admonitions, `details`, fence environment blocks, or cards: type and environment show as a wash over the block.
  The only `border-left` rules in the theme CSS are navigation.
- Both themes style the five fence environments `environment-local`, `environment-second`, `environment-third`, `environment-fourth`, and `environment-fifth` with one hue each as a wash, and print the name through `pre.environment-<name>::before` as a tab welded to the block's top-right edge, outside the code area; the block reserves a top band and the Copy button shifts left to clear the tab.
  Known gap: an environment name outside those five gets the hidden "Environment NAME." text but no tint and no tab, because the tab text is a per-name CSS rule.
- Both themes style every class hook markwright 0.5.0 emits: `code-label`, `secondary-code-label`, `prefixed`, `command`, `super_user`, `custom_prefix`, `line_numbers`, `highlight`, the embeds `youtube`, `codepen`, `twitter`, and `instagram`, `slideshow` with `slides` and `action`, `image-compare` with `image-left`, `image-right`, `control`, and `control-arrow`, and the click-to-load hooks `mw-embed`, `mw-embed-preview`, `mw-embed-provider`, `mw-embed-load`, `mw-embed-link`, and `mw-embed-live`, the buttons `mw-button` and `mw-button-primary`, the grids `mw-grid`, `mw-grid-cards`, `mw-grid-cols-1` through `mw-grid-cols-6`, and `mw-card`, the icon `mw-icon`, the annotations `mw-annotations` and `mw-annotation`, the diagram `pre.mermaid`, and the lightbox `mw-lightbox`; a `mw-tabs` set takes the content tab styling.
- Both themes style the extension output that has no template: admonitions and `details` by type with `.admonition-icon`, content tabs (up to ten tabs in a set), task lists, Critic Markup, math blocks, aligned images and captioned figures, Pygments tokens, `th.sortable`, `.tooltip`, and the search classes.
- Click-to-load is markup in markwright and behavior in Bartleby: `base` ships `click_to_load.js` and `click_to_load.css`, and `base.html` includes them only on a page whose body, listing intro, or printed excerpts hold `data-mw-load="click"`.
  The script follows markwright's preview contract version 1, leaves an unknown `data-mw-version` alone, swaps the preview for the live markup on click, injects each provider script once per page, and uses no Alpine.
  Embeds load eagerly by default; a site opts in with `load: click` per embed in the `markwright:` section.
- `content.code.copy` adds a Copy button to each `pre > code` through each theme's `partials/code_copy.html`; no button appears where the async clipboard API is missing.
- `nav.back-to-top` renders each theme's `partials/back_to_top.html`, which `base.html` includes as the last element inside `main`, so the link sits in the main landmark: a real link to `#` that appears after 400px of scroll and scrolls without animation under `prefers-reduced-motion`.
- `theme.logo` and `theme.favicon` render in all three themes; the `logo.height` token defaults to `1.75rem` in `material` and `2rem` in `scrivener`.
- Tests that need `material` name it through `tests/theme_helpers.py::material_theme()`, since the default is `scrivener`.

### Reference Features

- Every feature on the mkdocs-material reference renders in both bundled themes: admonitions, annotations, buttons, code blocks, content tabs, data tables, diagrams, footnotes, formatting, grids, icons and emoji, images, lists, math, and tooltips.
- The ownership split is fixed: markwright owns the authoring syntax and the HTML contract for each feature, and Bartleby owns the CSS, the scripts, and the bundled assets.
  Bartleby never changes markwright or reimplements its syntax, and it stays on markwright's option defaults apart from `warn` and the icon pack directories.
- Bartleby requires `markwright>=0.5.0` and `markdown>=3.11.1` and loads markwright's fifteen extensions (`fence`, `highlight`, `youtube`, `codepen`, `twitter`, `instagram`, `slideshow`, `image_compare`, `button`, `lightbox`, `mermaid`, `icons`, `grid`, `annotate`, `tabs`), with the HTML hooks of the seven added at 0.5.0 pinned in `tests/test_markwright_contracts.py`.
- Rendered from stock markup in both themes: admonitions, code blocks with labels, environments, prefixes, and `hl_lines`, content tabs (`pymdownx.tabbed`, alternate style), data tables, footnotes, formatting (mark, caret, tilde, keys, Critic Markup, smart symbols), lists (task lists, definition lists), emoji as characters (twemoji index, `to_alt`), math, and tooltips.
- No page fetches a bundled asset from a CDN: every script, stylesheet, and font Bartleby adds is vendored in `base`, credited in `ACKNOWLEDGMENTS.md` with its license, and served from the site's own static path.
  Embeds an author writes (YouTube, CodePen, Twitter, Instagram) are the only off-site requests: each loads from its provider, eagerly by default, the scaffold tour's embeds included, and `load: click` holds one back until the reader clicks.
- Assets load per page through usage flags: the build sets `page.asset_usage` from each page's rendered body HTML, and `base.html` includes a bundled asset only when the matching flag is true.
  The flags are `uses_math` (an opening `<span class="arithmatex">` or `<div class="arithmatex">` tag), `uses_tables` (a `<table` that is not a numbered code block's `<table class="highlighttable">`), `uses_tooltips` (`<abbr `, an `<a>` tag with `class="footnote-ref"`, or an `<a>` tag with its own `title`; a `data-title` does not count), `uses_code_lines` (a `<span>` tag with `data-linenos=`, which only a numbered code block carries), `uses_tabs` (a `<div>` tag whose class starts with `tabbed-set`), `uses_annotations` (an `<ol>` tag with `class="mw-annotations"`), `uses_mermaid` (`<pre class="mermaid">`), and `uses_lightbox` (an `<a>` tag with `class="mw-lightbox"`).
  A flag matches the element's opening tag, never the bare class or attribute name, so prose or a code span that names the markup loads nothing.
  One flag-to-predicate map is the single extension point; a new feature adds a flag there, never a second HTML scan.
  Every vendored file is copied to every site's output; only the tags are per page.
- Math: `base` bundles KaTeX 0.16.11 (`css/katex.min.css`, `js/katex.min.js`, `js/katex-auto-render.min.js`, `js/math.js`, and 20 woff2 fonts in `css/fonts/`), which typesets each `.arithmatex` element with the delimiters `\(...\)` and `\[...\]` that `pymdownx.arithmatex` emits in `generic` mode.
  A math block is centered and scrolls sideways when wider than the column.
- Data tables: `base` bundles tablesort (`js/tablesort.min.js`, the build whose header reads v5.2.1, as shipped in the npm `tablesort@5.3.0` package) and `js/tables.js`, which attaches it to each table that has a `thead` and is not `.highlighttable`, gives each sortable header the class `sortable`, `tabindex="0"`, Enter and Space operation, and a seeded and restored `aria-sort="none"`, and skips a header with `data-sort-method="none"`.
  The file header and the package number differ upstream, `ACKNOWLEDGMENTS.md` records both, and that is not a gap. [D-0015]
  Both themes show the sort state with a shape glyph and `aria-sort`, never color alone.
- Tooltips: `base` bundles `js/tooltips.js`, which appends one shared `role="tooltip"` element (id `bartleby-tooltip`, class `tooltip`) inside `main#main-content`, places it with the shared positioner `js/floating.js` (`window.bartlebyPositionFloating`, loaded before `tooltips.js` and `annotations.js` on a page that uses either), and shows it for an `abbr` with a title, a link with a title (except `a.footnote-backref`), or a footnote reference, on hover and on focus.
  Escape dismisses it, the pointer can rest on it, the trigger's `title` is parked in the script-owned `data-bartleby-title` while shown and restored on hide along with `aria-describedby`, and an author's own `data-title` is never touched.
  With JavaScript off the native title and the footnote link still work.
- Buttons and card grids: markwright's `[button ...]` contract (`a.mw-button`, `mw-button-primary`) and its grid and card contract (`mw-grid`, `mw-grid-cards`, `mw-grid-cols-1` through `mw-grid-cols-6`, `mw-card`) are styled in both themes, with no colored left rule on cards.
  One `[button ...]` directive goes on a line: two on one line render as a single button whose text holds the second directive.
  The class names an author attaches through an attribute list (`.md-button`, `.md-button--primary`, and `.grid.cards`) are styled in both themes and stay a supported authoring path beside the markwright contracts. [D-0011]
- Code line selection: a numbered code block renders with no layout table, and each line number is a link named "Line N".
  `base` bundles `js/code_lines.js`, loaded through the `uses_code_lines` flag: a click selects a line, shift-click extends to a range, the selection is written to the URL hash as `#__codelineno-B-N` or `#__codelineno-B-N:M`, and a page opened with such a hash selects the lines and scrolls the first into view.
  A selected line carries `is-selected` and `aria-current`, and both themes mark it with a tint, a bold number, and a gutter glyph.
  With JavaScript off the line links still jump to the line.
  The line anchors of an unnumbered block have no `href`, so they add no Tab stops.
- Linked content tabs: `base` bundles `js/linked_tabs.js`, loaded through the `uses_tabs` flag; picking a tab picks the tab with the same label text in every other set on the page, selecting by class and label text, with no storage.
  markwright's `[tab NAME]` sets take the `.tabbed-set` styling and link with `pymdownx.tabbed` sets by label.
- Images: an image with `align=left` or `align=right` floats at up to half the column and drops the float below 40rem, and a captioned `figure` centers with a muted `figcaption`.
- Annotations: markwright's `[annotate]` output (`mw-annotated`, `ol.mw-annotations`, `a.mw-annotation`) opens in a popover from `base`'s `js/annotations.js`, loaded through the `uses_annotations` flag and placed by `floating.js`.
  A click, a tap, or Enter on a marker opens its note; there is no hover or focus preview; Escape closes the top note and returns focus to its marker; a nested annotation opens above its parent.
  With JavaScript off and in print the markers stay plain in-page links to the numbered list, and the Copy button leaves the markers out of copied code.
- Diagrams: a `mermaid` fence at column 0 or indented under a list item renders as `pre.mermaid`, drawn by the Mermaid 13.0.0 build vendored in `base` (`js/mermaid.min.js`) with `js/mermaid_init.js`, both loaded through the `uses_mermaid` flag.
  The diagram follows the color mode and is drawn again when the reader switches it; a diagram block carries no environment tab.
  A `mermaid` fence inside a block quote stays a highlighted code block.
- Lightbox: `[lightbox URL ALT]` renders the image inside `a.mw-lightbox`, and `js/lightbox.js`, loaded through the `uses_lightbox` flag, opens the image in the `<dialog>` from `base`'s `partials/lightbox.html`, which `base.html` includes inside `main` only on such a page.
  A modified click keeps the link's own behavior, and without the script the link opens the image file.
- Inline icon shortcodes (`:octicons-NAME-SIZE:`, `:lucide-NAME:`) render as an `aria-hidden` `span.mw-icon` around the inline SVG, and both themes style the size classes `lg`, `xl`, `xxl`, and `middle`, which an author attaches with an attribute list.
- The feature tour shows all fifteen features with source beside a visible result, and the docs have one reference page per feature.
  Acceptance tests build the plain scaffold, the `--blog` scaffold, and the docs in both themes and hold three things: the build logs no warning, no built page or stylesheet requests another host apart from an author's embed, and each bundle loads exactly on the pages whose content uses it.
- Known gap: usage flags read only a page's own body, so a listing or taxonomy term page that prints an excerpt holding math, a data table, an abbreviation, or a titled link does not load KaTeX, tablesort, or the tooltip script, and the math shows as raw TeX there.
- `docs/content/reference/pages/template-context.md` documents all eight usage flags, and a test pins the page against the flag table. [D-0013]

### Icons

- Icon files live in a theme's `icons/` directory, one subdirectory per pack, and only `base` ships any.
- Five packs ship: two full sets, `octicons` (788 files in `icons/octicons/`) and `lucide` (2,537 files in `icons/lucide/`), and three small subsets, `material` (10 files in `icons/material/`), `fontawesome` (5 files in `icons/fontawesome-brands/`), and `simple` (4 files in `icons/simple/`).
- The sun in the color mode switch is a separate Lucide-derived drawing, inline in `base`'s `partials/color_mode_toggle.html`.
- An icon name is the pack prefix plus the file stem: `material-account`, `octicons-alert-16`, `lucide-sun`, `simple-python`, and `fontawesome-github` or `fontawesome-brands-github`.
  Octicon file names carry the size.
- Resolution walks the theme chain's `icons/` directories leaf-first, so a theme overrides one glyph by shipping a file of the same name, such as `icons/octicons/alert-16.svg`, without replacing the pack.
- `theme.icon_packs` maps a pack key to a flag; every pack is on by default and the config merges over that default.
  A pack set to `false` does not resolve.
  The key is an open mapping: an unknown pack name is accepted and has no effect.
- The Markdown pipeline's accessibility pass inlines an Octicon in each admonition title and `details` summary from the active theme chain, falling back to the bundled set for a chain that does not extend `base`.
- Theme templates draw their own icons as inline SVG; no bundled template references an icon file.
- Tree-shaking: the build scans the rendered HTML and every theme and project template for `icon-<name>` references and copies only the icons they name to `icons/<pack-directory>/<file>.svg` in the output; an unreferenced pack contributes no files.
- Every bundled icon pack and every template with an inline drawn path is credited in `ACKNOWLEDGMENTS.md`, and a test fails when one is missing.
- Shortcodes: `:octicons-NAME-SIZE:` and `:lucide-NAME:` render as inline SVG in `span.mw-icon`, through the `packs` option Bartleby supplies to `markwright.icons`; `octicons` and `lucide` are the only packs with a shortcode prefix.
  Each of the two packs resolves to the root-most directory in the theme chain that holds it, so a child theme that ships one glyph keeps the full set for shortcodes.
- A site adds its own shortcode packs under `markwright.icons.packs`, merged over the two defaults with the site's key winning, and a relative directory resolves against the directory that holds `bartleby.yml`; `theme.icon_packs.<pack>: false` drops a pack from the shortcode defaults.
- Rejected for now: shortcode prefixes and full bundled sets for Material Design Icons, FontAwesome, and Simple Icons.
  The few files already under `icons/material/`, `icons/fontawesome-brands/`, and `icons/simple/` stay as they are.
- Known gap: the icon shortcodes inline their SVG, and no authoring syntax, template helper, or theme CSS references an icon file through an `icon-<name>` class, so the tree-shaker copies nothing for the scaffold or the docs site and a built site has no `icons/` directory.
- Known gap: `theme.icon_packs.octicons: false` does not remove the admonition icons, because the accessibility pass resolves against the default pack flags and not the site's.

### Search

- Search is client-side with lunr.js, on when the `search` feature is enabled; there is no `search:` config section and no option beyond the two features `search` and `search.highlight`.
- The build writes `search/search_index.json` with a `config` block (`lang: ["en"]`, `separator`, `pipeline: ["stemmer"]`) and a `docs` list.
  Each published page contributes one doc for the whole page and one doc per heading section, each with `location` (the page URL, plus `#anchor` for a section), `title`, `text` (the HTML stripped to plain text), and `tags` (the page's `tags` taxonomy values).
  Drafts are left out.
- The engine is `base`'s `static/js/search.js`, loaded by `base.html` when `search` is on.
  It registers the Alpine component `bartlebySearch` with state `open`, `query`, `results` (`title`, `snippet`, `href`), `failed`, and `loading`, methods `show(detail)`, `close()`, `search()`, `go()`, `status()`, and `mark(element, text)`, and refs `trigger` (optional) and `input`.
- The index loads on first open.
  The lunr index has fields `title` (boost 10), `tags` (boost 5), and `text`; every query term is required and matches as a prefix; at most ten results show, each with a snippet around the first match.
- The dialog is each theme's `partials/search.html`, markup only (`role="dialog"`, `aria-modal="true"`, a status live region, a Close button), and `base.html` includes it on every page when `search` is on, so a theme that overrides its header partial cannot drop it.
  Event handling belongs in `search.js`, never in a theme partial.
- The trigger is a text field in the header in both themes: `partials/search_trigger.html`, an `input type="search"` with class `search-trigger`, bound to a second component `bartlebySearchTrigger`.
  It dispatches a `bartleby:search-open` window event with the typed text in `detail.query` on click, on typing (an IME composition fires on `compositionend`), on Enter, and on ArrowDown.
- Bare Tab focus on the header field never opens the dialog (WCAG 2.2 SC 3.2.1, On Focus). [D-0010]
  Opening on focus is rejected.
- `show(detail)` seeds the query from `detail.query`, runs the search once the index loads, and leaves the caret at the end; an open with no query keeps the last query; a repeat event while the dialog is open is ignored.
- Shortcuts: `/` (when focus is not in an input, textarea, select, or editable element) and Ctrl+K or Cmd+K open the dialog, and both call `preventDefault`.
  They keep working when a theme override drops the header field.
- While open, Tab and Shift+Tab cycle inside the dialog, Escape and a click outside close it, Enter follows the first result, and `close()` returns focus to the `trigger` ref or to the element that had focus before the open, which is the header field in both bundled themes.
- `search.highlight`: `base.html` passes the flag as `data-highlight` on the script tag, result links carry the terms in `?h=`, and the opened page wraps matches in `<mark class="search-hit">` inside the element marked `data-search-highlight-root` (fallback `main article`, then `main`).
  Marks are built from DOM text nodes, never from HTML strings.
- A failed index fetch shows "Search is unavailable. Reload the page to try again." in the status region.
- The theme owns every class name and all presentation; the contract a theme depends on is the two component names, the `bartleby:search-open` event with `detail.query`, the two refs, and the `data-search-highlight-root` attribute.
- Known gap: `base` ships no `partials/search.html` and no search trigger, so a theme that extends `base` and supplies neither loads the engine and its shortcuts with no dialog to open.
- Known gap: the search index is written and `lunr.min.js` loads on every page whether or not `search` is enabled.
- Known gap: the index declares English only and ignores `site.language`.

### Feeds, Sitemap, and SEO

- Per-type feeds are set by `content_types.<name>.feeds`, a list drawn from `rss` and `atom`, default `[]` (no feed). The blog shape that `bartleby enable blog <name>` and `new site --blog` write carries `feeds: [rss, atom]`.
- A type with `rss` writes `<output>/<name>/feed.xml` (RSS 2.0); with `atom` it writes `<output>/<name>/atom.xml` (Atom 1.0). The directory is the content type name, not its `path` or `url_base`.
- A per-type feed is titled `<site.title> - <Name>`, links to `/<name>/`, and lists every published page of the type, newest first, undated pages last, with no item limit. A type with `feeds` set and no published pages still writes a valid feed with zero entries. A disabled type (`enabled: false`) writes none.
- The combined site feed is set by `site.feed`:
  - `enabled` (default `true`): `false` drops only the site feed; per-type feeds stay.
  - `formats` (default `[rss, atom]`): writes `<output>/feed.xml` and `<output>/atom.xml`.
  - `include` (default `[]`): empty means every enabled type that has its own `feeds`; a non-empty list restricts the feed to those types. A name that is not a defined content type, or a type with no `feeds`, is a config error with a fix hint.
  - `limit` (default `50`): the newest N entries across the included types.
  - `title` (default none): falls back to `site.title`.
- Each site-feed entry carries its content type name as a category (`<category>` in RSS, `<category term>` in Atom). Per-type entries carry none.
- A feed entry holds the page title, the absolute page URL, and a description that is the page excerpt, else its description, else empty. Dates are the page `date` at midnight UTC. The Atom feed-level `updated` is the newest entry date, or 1970-01-01 when no entry has a date; no feed carries the build time.
- Every HTML page head carries `<link rel="alternate">` feed links with root-relative `href`: a page in a content type gets that type's feeds first and then the site feed; every other page gets the site feed only. Templates read them from the `feed_links` context value (`href`, `type`, `title`).
- `sitemap.xml` and `sitemap.xml.gz` are written on every build and have no toggle. They list every published content page and every generated listing and taxonomy page, with an absolute `loc` and a `lastmod` equal to the page `date` when it has one. `404.html` is not listed.
- `robots.txt` is generated on every build unless the project has `static/robots.txt`, which then ships unchanged. The generated file opens with `User-agent: *` and `Allow: /`, adds one `Allow: /` group per crawler in `ai.robots.allow`, one `Disallow: /` group per crawler in `ai.robots.disallow`, and ends with a `Sitemap:` line holding the absolute sitemap URL.
- `ai.robots` defaults to `{}` and is an open mapping of directive name to a list of crawler names. Only `allow` and `disallow` are read; any other key is accepted and ignored. Publishing the agent files and allowing crawlers are separate settings by decision.
- Every HTML page head carries a meta description (page `description`, else `site.description`), a canonical link (`site.url` joined with the page URL), Open Graph tags, and Twitter Card tags, printed by `partials/seo_meta.html` in the `base` theme from the `seo` context value (`og`, `twitter`, `canonical`).
  - Open Graph: `og:title`, `og:description`, `og:url`, `og:type` (`article` for a page in a content type, else `website`), `og:image` when an image resolves, and `article:published_time` for a dated article.
  - Twitter Card: `twitter:card` is always `summary_large_image`, plus `twitter:title`, `twitter:description`, `twitter:image` when an image resolves, and `twitter:site` from `site.twitter` (default none).
  - The image is the page front matter `image`, else `site.default_image` (default none). A relative path is made absolute against `site.url`; an `http(s)` URL is kept.
- `site.url` is required and must be an `http` or `https` URL with a host. `--base-url URL` on `build` and `serve` overrides it for one run. Every absolute URL in feeds, the sitemap, `robots.txt`, and SEO tags comes from the one builder `urls.absolute_url`.
- Drafts never enter a feed or the sitemap, including under `--include-drafts`.
- `schema.json` advertises each feed under `resources.feeds` with the same paths the build writes.
- A content type written by hand without `feeds` publishes no feed; only the blog shape adds the key.
- The combined site feed and its head links exist only when at least one enabled type has `feeds` (see Content Types). [D-0023]

### Agent Surface

- Four toggles under `ai` control the published files, each default `true`: `ai.markdown_variants` (per-page Markdown), `ai.llms_txt`, `ai.llms_full_txt`, and `ai.agent_surface` (`schema.json` and `content-index.json` together). JSON-LD has no toggle.
- Markdown variant: every published page from `content/` gets `<url>/index.md` holding its Markdown body without front matter. Its HTML head carries `<link rel="alternate" type="text/markdown">` only when the variant exists (template value `markdown_url`). Listing pages, taxonomy pages, and `404.html` have no variant and no link.
- `llms.txt` (site root, UTF-8, ends with one newline): `# <site.title>`, the site description, a `## Machine-readable` section with absolute links to `schema.json` and `content-index.json` when `ai.agent_surface` is on, then one `## <Type>` section per content type with published pages in `content_types` order, then `## Pages` for pages with no type. Each entry is one line, `- [<title>](<absolute .md URL>): <summary>`; the summary is the description, else the excerpt, else the title, with whitespace collapsed.
- `llms-full.txt`: the same header, then one block per published page: `---`, `# <title>`, `URL: <absolute page URL>`, `Date: <ISO date>` when dated, a blank line, and the raw Markdown body.
- JSON-LD: every HTML page, `404.html` included, carries exactly one `<script type="application/ld+json">` block printed by `partials/jsonld.html` in `base`. Keys: `@context` (`https://schema.org`), `@type`, `name`, `headline` (both the title), `description` (page, else site, else empty), `url` (absolute), and `datePublished` for a dated `Article`. `@type` is `Article` for a page in a content type, `CollectionPage` for a generated listing or taxonomy page, `WebPage` otherwise. `<`, `>`, and `&` are written as `\u003c`, `\u003e`, `\u0026`.
- `schema.json` (site root) has six keys:
  - `site`: `title`, `description`, `url`, `language` (`site.language`, default `en`).
  - `content_types`: one object per enabled type in config order, in the shape of `bartleby schema <type>`.
  - `taxonomies`: each taxonomy an enabled type uses, with `name`, `slug_format`, and `terms` as `{term, count}` over published pages.
  - `authors`: public author fields only (`id`, `name`, and `url`, `image`, `bio` when set).
  - `theme`: `name` (the selected theme), `chain` (theme names, selected first, `base` last), and `features` with three sorted lists: `enabled` (what `theme.features` asks for), `implemented` (union across the chain's manifests), and `active` (the intersection, the list an agent relies on).
  - `resources`: absolute URLs `sitemap`, `llms_txt`, `content_index`, and `feeds`, a list of `{content_type, format, url}` with `content_type: null` for the site feed.
- `content-index.json` (site root) is `{"count": N, "content": [...]}` with one entry per published page: `title`, `type` (`null` for a page with no type), absolute `url` and `md_url`, then `description`, `date`, `authors`, one key per taxonomy, and one key per custom metadata field when the page sets them. Fields that configure the build (`template`, `draft`, URL overrides) are left out by decision.
- Both JSON files use sorted keys and two-space indentation. All four agent files list published pages only, in source-path order, carry no timestamp, and are byte-identical across builds of the same input; a test pins this. Drafts never enter them, including under `--include-drafts`.
- A published page whose output path is `schema.json` or `content-index.json` stops the build with an `AgentSurfaceError` (code `agent_surface_error`, exit 1) that names the page and the fix.
- `bartleby schema TARGET`: `TARGET` is a content type name, `authors`, or `taxonomies`. A content type returns `content_type`, `path`, `enabled`, `url_base`, `url_format`, `required_fields` and `optional_fields` (lists of `{name, type, choices?}` from the type's `metadata` schema), and `features` (`pagination`, `per_page`, `feeds`, `readtime`, and `excerpt_separator` when set). It uses the same derivation as `schema.json`. An unknown type exits 2.
- `bartleby content list [--type TYPE] [--sort {date,title,path}] [--limit N]`: published pages only, `--sort` default `date` newest first, no default limit. JSON is `{count, content}` with `path`, `title`, `date`, `type`, root-relative `url`, and `draft` per entry.
- `bartleby content get PATH`: `PATH` is the source path, with or without a leading `content/`. Returns `path`, `url`, `content_type`, `metadata` (title, date, description, authors, taxonomy terms, `draft`), `content` (raw body), and `word_count`. It returns drafts too. A missing page exits 2.
- Planned (decided fixes): `content list` and `content get` carry `hidden` beside `draft` and include hidden pages, and `export` leaves hidden pages out, as `content-index.json` does. [D-0043]
  Today neither command has the field.
- `bartleby render PATH [--format {html,markdown,metadata}]` (default `html`): renders one page and never writes output. `markdown` is the source after shortcodes; `metadata` is the parsed front matter. JSON always carries `path`, `url`, `metadata`, `word_count`, `read_time_minutes`, and `warnings` (broken cross-references, code `broken-crossref`), plus `html` or `markdown`. A missing page exits 2; a shortcode error, like any page error in the shared render phase, is a `build_error` that exits 1.
  Planned (decided fixes): the `metadata` that `render` prints holds every front matter key: the standard fields (`draft` and `hidden` included), the taxonomy terms, and the custom keys. [D-0047]
  Today it holds `title`, plus `date`, `description`, and `authors` when set.
- `bartleby export [--format {jsonl,json,csv}] [--type TYPE] [--include-content] [--include-html] [--file FILE]` (default `jsonl`): one record per published page with `path`, root-relative `url`, `type`, `title`, `date`, `word_count`, plus `description`, `authors`, and one key per taxonomy when present. `--include-content` adds `content`; `--include-html` adds `html` from the build's own render phase, so plugin hooks run. CSV columns are fixed: `path,url,type,title,date,authors,tags,word_count`, lists joined with commas. `--file` writes the payload and prints `wrote FILE`. An unknown `--type` exits 2. The payload format comes from `--format`; `--output json` does not wrap it.
- All commands above take the global flags. The static files use absolute URLs; the CLI commands return root-relative URLs.
- `export --include-html` prints markwright's render diagnostics on stderr as the same labeled warnings the build prints.
- With `ai.markdown_variants: false`, each `llms.txt` entry links to the page's absolute HTML URL and every `md_url` in `content-index.json` is `null` with the key kept; with `ai.llms_txt: false`, `schema.json` leaves `llms_txt` out of `resources`. [D-0022]
- `bartleby render` prints the body the build's own render phase produces, with plugin hooks, the `build` shortcode value, and theme icon overrides applied (see Build Pipeline). [D-0020]
- `content list --type <unknown>` is a usage error (exit 2) whose hint lists the defined types, and the errors for `schema <unknown>`, `content get <missing>`, and `render <missing>` each carry a fix hint. [D-0023]

### Skill Generation

- `bartleby generate-skill [--force]` writes three Markdown files from the site's shape: `bartleby-write.md`, `bartleby-review.md`, and `bartleby-ops.md`. `--force` is accepted and changes nothing, because every run rewrites all three.
- Files go to `<project>/<ai.skills.output_dir>/`, created when missing. Each file opens with YAML front matter holding `name` (`bartleby-write`, `bartleby-review`, `bartleby-ops`) and a one-line `description` that names the site.
- Config keys:
  - `ai.skills.output_dir` (default `.claude/skills`), relative to the project.
  - `ai.skills.style_guide` (default none): a Markdown file, relative to the project, included verbatim in the write and review skills. A missing file is a usage error (exit 2).
  - `ai.skills.regenerate_on_build` (default `false`): when `true`, `bartleby build` rewrites the skills after a real build. A `--dry-run` build and the dev server do not.
  - `ai.agent_context.voice`, `ai.agent_context.audience` (default none) and `ai.agent_context.constraints` (default `[]`): copied verbatim into a "Voice and constraints" section of the write and review skills when any is set.
- `ai.skills.analyze_content` and `ai.skills.include_examples` are rejected with a config error and a fix hint. The skills describe the site's schema, never its prose; no content analysis, language model, or network call runs.
- `bartleby-write`: the built-in front matter fields, each enabled content type with its source directory and required and optional fields (with choices), the authors by id, the taxonomy terms in use, every shortcode template the project and theme provide, and one `bartleby new post "Title" --type <type> --output json` line per enabled type.
- `bartleby-review`: each enabled type's metadata schema, the taxonomy terms in use, `bartleby validate --output json` and `bartleby lint --output json`, and a "Lint rules" section listing every rule with its severity, description, and fix from the lint rule table.
- `bartleby-ops`: the build, validate, serve, content, schema, and export commands with real values from the site (each enabled type, the first page path), a "Theme" section (active theme, chain, active features, enabled but not implemented, implemented but not enabled, and the `theme inspect`, `eject`, and `compile` commands), and how to regenerate the skills.
- Fidelity rules: content types, fields, choices, authors, and terms come from the derivation behind `schema.json`; the theme facts come from the `theme` block of `schema.json`; only published pages and enabled content types count; every `bartleby` command in a skill parses against the CLI, and a test pins it.
- Determinism: the same site yields byte-identical files. Lists are sorted (fields keep `bartleby.yml` order), nothing reads the clock, environment, or network, and discovery order does not matter. Output carries no placeholder text and no em or en dash; a section with nothing to say prints `none`.
- Result: text prints `Generated 3 skills into <output_dir>` and each path; `--output json` returns `{skills_generated: [{type, path}], output_dir}` with `type` one of `write`, `review`, `ops`. `--quiet` hides the text confirmation.
- Generation runs only when asked: the command itself, or a build with `ai.skills.regenerate_on_build: true`.
- The `bartleby-ops` skill says `--strict` fails the build on unresolved cross-references. [D-0023]
- Known gap: the layout is flat files, `<output_dir>/bartleby-<kind>.md`, under a Claude-specific default directory. It is not a general agent layout, and it is not the one-directory-per-skill layout (`<name>/SKILL.md`) either. The Deferred item `skill generation rework` is the fix. [D-0009]
- Known gap: the "Generated Skills" table in agent-surface.md lists only `bartleby validate` for the review skill; the code also writes the `bartleby lint` command and the full lint rule table.

### Lint

- `bartleby lint [--check-external] [--rules IDS] [--skip IDS] [--list-rules]` renders every published page through the build's own render phase, writes no output, and runs the rule table over the result. Drafts are not linted. Plugin hooks run during the render.
- Content rules (4):
  - `broken-crossref` (error): a `.md` link resolves to no page.
  - `missing-description` (warning): a page has no `description`.
  - `orphaned-page` (warning): a page is not in the navigation, no other page links to it, and its content type listing `/<name>/` is neither in the navigation nor linked. A link from a page to itself does not count.
    Planned (decided fixes): a hidden page is never an `orphaned-page` finding, since it is off the lists on purpose. [D-0044]
    Today no `hidden` key exists.
  - `broken-external` (error): an external link is unreachable; runs only with `--check-external`.
- Accessibility rules (12), run by default over each page's rendered body:
  - Errors: `image-missing-alt`, `heading-empty`, `link-empty`, `duplicate-id`, `iframe-missing-title`, `language-invalid`.
  - Warnings: `image-alt-is-filename`, `heading-level-skip`, `link-generic-text`, `link-raw-url-text`, `table-missing-header`, `emphasis-as-heading`.
- Rule decisions: `alt=""` marks a decorative image and passes; `heading-level-skip` counts from the page title as the h1, so a body starts at `##`; `link-raw-url-text` fires on a URL longer than 40 characters; `language-invalid` checks `site.language` against BCP 47 once per run and reports it against `bartleby.yml`. The rules check what an author writes; theme markup is covered by the axe-core audit and the contrast tests, not by lint.
- Severities are `error` and `warning`. The summary also counts `info`, which no rule emits.
- Text output: one line per finding, `<severity> [<rule>] <file>:<line>: <message> (fix: <hint>)`, then `N error(s), N warning(s), N info`. With no findings it prints `lint: no issues`. Accessibility findings carry a line counted in the Markdown source file; content-rule findings carry none and the `:<line>` part drops.
- `--output json` returns `{issues: [...], summary: {errors, warnings, info}}`; each issue has `severity`, `rule`, `file`, `line` (`0` when unknown), `message`, `hint`, and `fixable`.
- Every finding carries a fix hint. Rule ids are stable kebab-case names.
- Exit codes: `0` when no finding is an error (warnings print and exit 0), `1` when any finding is an error, `2` for a usage error (an unknown rule id, no `bartleby.yml`).
- `--rules IDS` runs only the comma-separated ids; `--skip IDS` leaves ids out; both check ids against the rule table.
- `--check-external` sends one HEAD request per distinct external URL with a 5 second timeout; a 2xx or 3xx answer passes. It is off by default, so a plain `lint` never touches the network.
- `--list-rules` prints every rule as `id  severity  description (fix: hint)`, or `{rules: [{id, severity, description, hint}]}` as JSON, and needs no `bartleby.yml`.
- One rule table is the source for `--list-rules`, the rule table in cli.md (pinned by a test), and the "Lint rules" section of the generated review skill. A new rule needs a row in the table, a test, and a row in cli.md.
- Tests hold the docs site at zero findings and both scaffold shapes (plain and `--blog`) at zero accessibility findings.
- `lint` prints markwright's render diagnostics on stderr as the same labeled warnings the build prints; they are log lines, not findings.
- The end-to-end smoke test scaffolds a site, checks the built tour for every reference feature's markup, and holds `bartleby lint` at zero findings.
- Known gap: there is no `--fix` flag; `fixable` is `false` on every finding.

### Accessibility

- The bar: the bundled themes and the HTML the Markdown pipeline renders pass an axe-core audit with zero violations on every page type, in both color modes, at desktop and phone width; the remaining findings are inside third-party embed iframes.
- The audit runs with axe-core through Playwright from a scratch script, outside `just check`; the repo has no Playwright or axe-core dependency, and a visual change is audited before it lands.
- Nothing conveys meaning by color alone: admonition and environment types carry an icon or hidden text as well as a tint, sort state carries a glyph and `aria-sort`, and prose links are underlined.
- The accessibility pass is the last extension the Markdown renderer registers, so every theme, a user's included, gets the same cues.
  - Each admonition title and `details` summary starts with an inline Octicon (`class="admonition-icon"`, `aria-hidden`) and, when the title is not the type word itself, a `<span class="visually-hidden">Type: </span>`.
  - The icon per type: `note` and `info` use `info`, `abstract` and `example` use `book`, `tip` uses `light-bulb`, `success` uses `check-circle`, `question` uses `question`, `warning` uses `alert`, `failure` uses `x-circle`, `danger` uses `stop`, `bug` uses `bug`, `quote` uses `quote`, and any other type uses `info`.
  - Each `pre.environment-<name>` starts with a visually hidden "Environment NAME." before the code.
  - Each task-list checkbox takes its item text as `aria-label`.
  - Each table takes `tabindex="0"` so a wide one scrolls from the keyboard, and each `abbr` with a `title` takes `tabindex="0"` so its tooltip shows on focus.
  - markwright's embeds get what they ship without: a `title` on the YouTube iframe, an `aria-label` on the image-compare slider, and `tabindex="0"` on the slideshow's scroll container.
- `base.html` guarantees for every theme that extends it: `lang` on `<html>` from `site.language` (default `en`), a "Skip to content" link as the first focusable element pointing at `main#main-content`, exactly one `main`, and the inline `.visually-hidden` and `.skip-link` rules.
- Both bundled themes keep a global `prefers-reduced-motion` rule, a visible `:focus-visible` outline, focusable tab radio inputs, labeled and unique nav landmarks, an accessible name on every button, a color mode switch with `role="switch"` and state, and a search dialog that is a modal dialog with a focus trap.
- Contrast is pinned by `tests/test_theme_contrast.py`, which reads the hexes out of each theme's `tailwind.css`, so a palette edit must update the pins in the same change.
  Pinned at WCAG AA (4.5:1): body text, links, accent text, header text on the primary color, muted text on every surface and environment tint, the header search field, and tooltip text, in both modes.
  Pinned at the 3:1 non-text floor: focus rings, material's faint text, the idle sortable glyph, the tooltip border, and the `abbr` dotted underline.
  Muted text is a 68% mix in material (faint 50%) and 72% light, 68% dark in scrivener.
- `bartleby lint` catches what an author can still get wrong with twelve accessibility rules that run by default: `image-missing-alt`, `image-alt-is-filename`, `heading-level-skip`, `heading-empty`, `link-empty`, `link-generic-text`, `link-raw-url-text`, `duplicate-id`, `table-missing-header`, `iframe-missing-title`, `emphasis-as-heading`, and `language-invalid`.
  Every finding prints a fix, and the rules list through `--list-rules` and the generated review skill.
- The plain scaffold, the `--blog` scaffold, and the docs site hold at zero lint findings, pinned by `tests/test_linting_a11y.py`; `tests/test_accessibility.py` builds the scaffold in both themes and pins the structural guarantees above.
- Every addition to a theme or to the pipeline's HTML holds this bar: the axe-core audit, the contrast pins, and zero lint findings on the tour and the docs.
- Each line-number link in a numbered code block takes `aria-label="Line N"`, a selected line carries `aria-current`, a bold number, and a gutter glyph beside its tint, and the contrast pins cover buttons, the annotation popover, line numbers, and the selected line in both modes.
- Known gap: no automated test runs axe-core, so the zero-violation bar holds only as of the last manual audit; what the gate automates is the structural guarantees (`tests/test_accessibility.py`), the per-page asset gating and the off-site request check (`tests/test_asset_loading.py`), zero lint findings, and the contrast pins.
- Known gap: the Pygments token colors are pinned at AA on the selected-line wash only, in both themes and both modes; no pin covers them on the plain code surface, and none covers the admonition type colors.

### Plugins and Hooks

- One extension model: a module-level function named `on_<event>`. The 16 event names, their signatures, and `event_priority` from `bartleby.plugins` are the public hook API. `BasePlugin` is internal.
- Project hooks: every `hooks/*.py` file in the project, loaded in alphabetical order on each build and each dev-server rebuild. A file whose name starts with `_` is skipped and can be imported by a hook file at its top level as a shared helper.
- Installed plugins: a package declares an entry point in the `bartleby.plugins` group that names a module; its `on_<event>` functions register the same way. Entry points load in alphabetical order by name.
- `plugins` in `bartleby.yml` (default `[]`): a mapping `<entry point name>: false` disables an installed plugin. The list form is accepted and has no effect. `hooks/*.py` discovery does not depend on the key.
- Order within one event: highest `@event_priority(n)` first (default `0`); at equal priority, installed plugins run before project hooks.
- Three event kinds: a threaded event passes a value through every handler, and a return other than `None` replaces it; a notification event ignores returns; a query event stops at the first handler that returns a value.
- The events, in firing order:
  - `on_startup(command)`: notification, before config hooks; `command` is `build`, `export`, `lint`, `render`, or `validate`.
  - `on_config(config)`: threaded, once after the config loads; may return a replacement config.
  - `on_pre_build(config)`: notification, before authors and content load.
  - `on_files(files, config)`: threaded, after discovery and draft filtering; may replace the list of content pages (generated pages are not in it).
  - `on_nav(nav, config)`: threaded, after navigation is built and previous and next pages are linked.
  - `on_env(env, config)`: threaded, after the Jinja2 environment is created; the place to add filters and globals.
  - `on_pre_page(page, config)`: notification, before each page is processed.
  - `on_page_read_source(page, config)`: query, before shortcodes; a returned string replaces the page source.
  - `on_page_markdown(markdown, page, config)`: threaded, after shortcodes and before Markdown renders.
  - `on_page_content(html, page, config)`: threaded, after Markdown renders and before cross-references resolve and templates run.
  - `on_page_context(context, page, config)`: threaded, after the template context is built.
  - `on_post_page(output, page, config)`: threaded, after the template renders and before the file is written.
  - `on_post_build(config)`: notification, after the new output replaces the old; also at the end of a `--dry-run` build.
  - `on_build_error(error)`: notification, when any exception ends the run after the hooks load (a `BuildError`, a `PluginError`, a config error, an internal error); receives that exception, which for a `BuildError` holds every collected page error.
  - `on_shutdown()`: notification, once at the end of every run that fired `on_startup`, after `on_post_build` or after `on_build_error`.
  - `on_serve(server, config)`: notification, once when the dev server starts; the only event `build` does not fire.
- The per-page events fire for every content page and every generated listing and taxonomy page. `on_page_context` and `on_post_page` do not fire for `404.html`.
- `bartleby build` fires every event except `on_serve`. `export --include-html`, `lint`, `render`, and `validate` fire the eleven events through `on_page_content` plus `on_shutdown`, and never `on_page_context`, `on_post_page`, or `on_post_build`. `schema`, `content`, `generate-skill`, and `export` without `--include-html` fire none. Each dev-server rebuild is a full build and fires the build events.
- A handler runs in the build process with no sandbox and may have side effects.
- Not offered, by decision: no plugin marketplace or registry; plugins stay local `hooks/*.py` files and plain entry-point packages.
- When a hook's `on_page_read_source` replaces a page's source, or an `on_page_markdown` hook changes the page's line count, a markwright render diagnostic for that page names the file without a line number.
- An exception raised inside a hook is a `plugin_error` (exit 1) whose message names the hook file, the event (`import` for a hook file or plugin that fails to load), and the exception type and message; the CLI prints that line and then the full traceback on stderr, prints the JSON error object on stdout under `--output json`, and `on_build_error` and `on_shutdown` still fire, except for a failure inside one of those two events. [D-0025]
- `render` and `validate` fire the same events as `lint` (the eleven through `on_page_content`, plus `on_shutdown`), and `on_startup` receives `render` or `validate` as its command. [D-0020]
- Planned (decided fixes): while a hook runs or a hook file is imported, what it writes to Python's `sys.stdout` goes to stderr, in every output mode, so stdout holds only the command's result and `--output json` prints one object. [D-0031] [D-0042]
  The redirect covers Python-level writes; a child process a hook starts writes where it likes.
  Today a `print()` inside a hook lands on stdout ahead of the JSON object.

### Build Pipeline

- `bartleby build [--include-drafts] [--strict] [--dry-run] [--set KEY.PATH=VALUE] [--base-url URL]` runs the whole pipeline in one process, synchronously; parallel and incremental builds do not exist.
- Phases, in order:
  - Load inputs: load config with overrides, discover installed plugins and `hooks/*.py`, fire `on_startup`, `on_config`, `on_pre_build`, load authors, resolve the theme chain, warn about enabled features no theme layer declares and about ignored markwright files, discover content under `content/`.
  - Prepare pages: drop drafts (unless included) with the assets only they use, fire `on_files`, validate metadata (any error fails the build), generate URLs, build taxonomies and their pages, create the Markdown renderer, generate listing pages, build navigation (`on_nav`), create the Jinja environment (`on_env`), load `data/`.
  - Render bodies: per page `on_pre_page`, `on_page_read_source`, shortcodes, `on_page_markdown`, Markdown, `on_page_content`, then reading time and excerpt; then resolve cross-references across all pages.
  - Render templates: per page pick the template, build the context (`on_page_context`), render (`on_post_page`), write `<url>/index.html`; then render `404.html`.
  - Write outputs: theme static files, project `static/`, compiled theme CSS when `.bartleby/theme.css` is current, co-located assets, tree-shaken icons, search index, feeds, Markdown variants, `llms.txt`, `llms-full.txt`, sitemap, `schema.json` and `content-index.json`, `robots.txt` (unless `static/robots.txt` exists).
  - Finish: swap the output into place, fire `on_post_build` and `on_shutdown`.
- Output goes to `output_dir` (default `site/`) beside `bartleby.yml`.
  The build renders into a `.bartleby-build-*` staging directory inside the project and replaces the output only when every phase succeeds; a failed build leaves the previous output untouched and removes the staging directory.
- Output swap rules:
  - The old output moves into a sibling `.bartleby-old-*` holding directory, the new tree moves in, then the old one is deleted; a failed move puts the old output back.
  - A symlinked output directory keeps the link and replaces its target.
  - An output directory that holds `bartleby.yml` or `content/` is refused.
  - The new output directory gets the mode a plain `mkdir` would under the current umask.
  - An unwritable project or output location is a `build_error` with a fix hint.
- `output_dir` validation happens at config load (see Configuration); the build reports the directory relative to the project when it sits under it and absolute otherwise.
- Drafts: a page with `draft: true` and the assets only it uses are left out unless `--include-drafts` is given; `serve` always includes them.
  Feeds, Markdown variants, `llms.txt`, `llms-full.txt`, and the agent files carry only published pages even when drafts are included.
- `--strict` turns an unresolved cross-reference into a `build_error`; without it each one is a warning and the build succeeds.
  Metadata errors, shortcode errors, template errors, and a missing `content/` directory fail the build in every mode.
- `--dry-run` runs the full pipeline, compares the staged tree with the current output byte by byte, and prints `dry run: A added, M modified, U unchanged, D deleted` plus one line per changed path; the output directory is not changed, and skills are not regenerated.
  JSON: `status` (`dry_run`), `added`, `modified`, `unchanged` (a count), `deleted`.
- A successful build prints `Built N pages (S static files) into <output_dir>/`.
  JSON: `status`, `pages`, `static_files`, `duration_ms`, `errors`, `warnings`, `output_dir`.
  `static_files` counts theme static files, project static files, and co-located assets, not generated files.
- With `ai.skills.regenerate_on_build: true`, a real `build` rewrites the agent skills afterwards; a dry run and `serve` do not.
- Per-page asset usage flags: after a page body is rendered, the build sets `page.asset_usage`, a map of flag name to boolean computed from the body HTML, and `base.html` includes a bundled asset only when its flag is true.
  - `uses_math`: the body holds the opening tag of an arithmatex element (`<span class="arithmatex">` or `<div class="arithmatex">`).
  - `uses_tables`: the body holds a table that is not a numbered code block's `highlighttable`.
  - `uses_tooltips`: the body holds `<abbr `, an `<a>` tag with `class="footnote-ref"`, or an `<a>` tag with its own `title` (a `data-title` does not count).
  - `uses_code_lines`: the body holds a `<span>` tag with `data-linenos=`, which only a numbered code block carries.
  - `uses_tabs`: the body holds a `<div>` tag whose class starts with `tabbed-set`.
  - `uses_annotations`: the body holds an `<ol>` tag with `class="mw-annotations"`.
  - `uses_mermaid`: the body holds `<pre class="mermaid">`.
  - `uses_lightbox`: the body holds an `<a>` tag with `class="mw-lightbox"`.
  - Each flag gates one bundle in `base` and matches the element's opening tag, so prose or a code span that names the markup loads nothing.
  - One flag-to-predicate table is the single extension point; a new bundled asset adds one flag there, not a second scan.
- markwright render diagnostics (fence, grid, tabs, annotation, and marker problems): when `markwright.warn` is not false, each diagnostic on a page body is one labeled warning, `<source path>:<file line>: <message> (fix: <hint>)`, in `build`, `lint`, and `export --include-html` alike.
  A disallowed `[environment NAME]` is one warning per directive, and the directive stays in the code block.
  The file line is dropped when a plugin hook or a shortcode changed the page's lines, and a diagnostic stays a warning under `--strict`.
- Acceptance tests hold that no built page or stylesheet of the scaffold, the `--blog` scaffold, or the docs requests an external host, apart from an embed the author wrote.
- `lint` and `export --include-html` reuse the build's load, prepare, and body-render phases (plugin hooks and theme icons included), stop before templates, write no output, and fire `on_shutdown` but never `on_post_build`.
- `bartleby render PATH [--format {html,markdown,metadata}]` renders one page without a build and never touches the output directory.
  `html` (the default) prints the page body with cross-references resolved, not the templated page; `markdown` prints the source after shortcodes; `metadata` prints `<title> (<path>)`.
  JSON for every format: `path`, `url`, `metadata`, `word_count`, `read_time_minutes`, `warnings` (broken cross-references), plus `html` or `markdown`.
  It renders drafts, and takes no `--set` or `--base-url`.
- `render` and `validate` reuse the build's load, prepare, and body-render phases through the one function `lint` and `export --include-html` call, and no command builds a Markdown renderer of its own; `render PATH` renders every page body and prints the one asked for. [D-0020]
- The `--strict` help text says it fails the build on unresolved cross-references. [D-0023]

### Dev Server

- `bartleby serve [--host HOST] [--port PORT] [--events] [--set KEY.PATH=VALUE] [--base-url URL]` builds the site, serves the output directory, and rebuilds on change.
- `--host` defaults to `dev_server.host` (`127.0.0.1`) and `--port` to `dev_server.port` (`8000`).
  `--port` must be 0 to 65535, and 0 picks a free port.
  An IPv6 host such as `::1` binds an IPv6 socket and prints in brackets; a host with both families binds IPv4.
- The socket is bound before the first build, so a busy port, a port this user may not bind, or a host that does not resolve or cannot be bound, is a usage error (exit 2), whose hint is to pass `--port` for the port and `--host` for the host; the printed URL carries the port actually bound.
- The built site and the live-reload WebSocket (`/__bartleby_reload`) are served by one Starlette app on uvicorn, in process, on one port.
  The reload script is injected into every `.html` response at serve time and never appears in `bartleby build` output.
  Directory `index.html` files and the theme's `404.html` are served the way the built site expects.
- The server always includes drafts, never runs in strict mode, and applies `--set` and `--base-url` to the first build and every rebuild.
- Watched paths: `content/`, `templates/`, `overrides/`, `static/`, `hooks/`, `data/`, `shortcodes/`, `partials/`, the `authors_file`, `bartleby.yml`, and the directories of every non-bundled layer of the selected theme, inside or outside the project.
  File create, modify, move, and delete count, as do a directory delete or move; any other path is ignored.
- Every watched change runs a full rebuild.
  Changes that arrive within 100 ms of each other are one rebuild and one reload.
  Config and `hooks/*.py` are reloaded on every rebuild.
- A successful rebuild prints `Rebuilt N pages in X ms` and sends one reload to every connected browser.
- A failed rebuild keeps serving the last good output, sends no reload, and prints `error: <path>: <message>` on stderr for each error.
  Any exception is reported this way, including ones outside the labeled error types (as `<Type>: <message>`), so the server keeps running and the next good edit rebuilds.
- A failure in the first build stops the command before serving, with the normal error output and exit 1.
- Changing `output_dir` in `bartleby.yml` while serving moves the build and the serving to the new directory and prints `Output directory changed to <dir>`; changing the theme starts watching the new theme's directories.
- Startup text, printed once the server is listening: the build summary line, `Serving at <url>`, `Press Ctrl+C to stop`.
  Ctrl+C stops the server with exit 0.
- `--events` replaces all text with one JSON object per line on stdout, flushed per line:
  - `ready`: `url`, `pages`, `static_files`, `output_dir`, `stop_hint`.
  - `change`: `path` (project-relative, or absolute for a theme directory outside the project), one per changed path in a burst.
  - `rebuild`: `status` (always `ok`), `output_dir`.
  - `error`: `errors` (a list of `<path>: <message>` strings).
  - Each burst of `change` objects is followed by exactly one `rebuild` or one `error`.
- The `on_serve` hook fires once at startup with the uvicorn server object and the config.
- Uvicorn's own logging is off.
- The server never compiles theme CSS; a token or theme style change needs `bartleby theme compile`, and the next rebuild picks up `.bartleby/theme.css`.
- The watch list follows `authors_file`, so a site that sets another path gets a rebuild when that file changes, and a rebuild records the config on disk before it builds, so a newly named file is watched even when that rebuild fails. [D-0024]
- Known gap: a change to `dev_server.host` or `dev_server.port` in `bartleby.yml` while serving has no effect until restart, and nothing says so.
- Under `--output json`, `serve` prints the same JSON lines as `--events`, and `--quiet` drops the startup lines and the `Rebuilt` lines in text mode while errors still print. [D-0018]
- `serve` watches every directory named under the site's `markwright.icons.packs`, inside or outside the project, the way it watches a non-bundled theme layer; a path inside the output directory, or a directory that holds the project or the output, is not watched, since a build writes there. [D-0012]
- A request that lands during the output swap gets a 404; the server keeps that window by decision, and holds no request back. [D-0032]
  Planned (decided fixes): the rebuild tests poll through that 404, so none fails on it. [D-0032]
  Today the path-theme rebuild test reads the first response and fails at random.

### CLI and Errors

- One executable, `bartleby`, built on argparse; commands act on the project that holds `bartleby.yml` and take no site directory argument.
- Global flags, accepted before or after the subcommand name (a flag after the name wins):
  - `--output {text,json}`, default `text`.
  - `--config PATH`, default `./bartleby.yml`.
  - `--quiet` and `--verbose`, mutually exclusive, both off by default.
- Commands:
  - `new site`: scaffold a project directory.
  - `new post`: write a draft post under a content type.
  - `new page`: write a page under `content/` and link it from `nav`.
  - `build`: render the site into the output directory.
  - `validate`: check config, metadata, author references, URLs, `template:` overrides, and cross-references without writing output.
  - `serve`: build, serve, and rebuild on change.
  - `render`: print one page's body as HTML, processed Markdown, or metadata.
  - `lint`: run the content and accessibility rules over the rendered pages.
  - `schema`: print a content type, `authors`, or `taxonomies` schema.
  - `content list` and `content get`: query pages and their metadata.
  - `export`: write published content as JSONL, JSON, or CSV.
  - `generate-skill`: write the agent skills.
  - `theme compile`, `theme eject`, `theme inspect`: compile theme CSS, copy the theme chain, list theme files by layer.
  - `config show`, `config get`, `config set`, `config schema`: inspect and edit `bartleby.yml`.
  - `enable` and `disable`: add or switch off a content type.
- `new site`, `config schema`, and `lint --list-rules` need no `bartleby.yml`; every other command fails with a usage error when none exists at the resolved path.
- Exit codes: `0` success; `1` the command ran and found a problem (a labeled error, a failed `validate`, a `lint` error finding; `lint` warnings exit 0); `2` usage error (no `bartleby.yml`, unknown content type, missing page, existing target, invalid argument, a port that cannot be bound).
  `bartleby` with no command, or `new`, `content`, `theme`, or `config` with no action, prints the top-level help and exits 1.
- Error codes are a stable contract: `usage_error`, `build_error`, `config_error`, `author_error`, `content_error`, `theme_error`, `theme_compile_error`, `agent_surface_error`, `plugin_error`, `internal_error`.
- Text mode prints `error [code] message` on stderr; JSON mode prints one object on stdout with `error` and `code`, plus `file` when one applies.
  `plugin_error` and `internal_error` print the labeled line and then the traceback every time; no traceback is shown for the other eight unless `BARTLEBY_DEBUG` is set, which re-raises the exception and also turns on debug logging.
- Every error message has one shape, `<source>: <key path>: <message> (fix: <hint>)`, with absent parts dropped.
  Config, author, theme, shortcode, and agent-surface errors all render through it, and every user-facing error is expected to carry a concrete fix hint.
- A build collects every page error before it stops; text mode prints one `error [build_error] <file>: <message>` line per error.
- `--output json` is the machine contract: one JSON object with sorted keys per command result, always printed, including under `--quiet`.
  `export` prints its own payload unchanged in both modes.
- `--quiet` raises the log threshold to errors and drops the text confirmation of `new site`, `new post`, `new page`, `build`, and `generate-skill`; results that carry data still print.
  `--verbose` (or `BARTLEBY_DEBUG`) logs debug progress.
- Warnings (broken cross-references, ignored markwright files, unimplemented theme features, markwright render diagnostics, disabled-type `nav` entries) are log lines on stderr as `WARNING: <message>`; results go to stdout.
- `validate` prints `validation passed (N files checked)` or `validation failed (N files checked)` followed by `<file>:<line> [<code>] <field>: <message>` lines, with codes `E001` (metadata), `E002` (URL), `E003` (template override), `E004` (cross-reference), `E005` (a page body that fails to render); a render warning carries the code `W001`.
  JSON: `valid`, `errors`, `warnings`, `files_checked`, and `note` when a check did not run because an earlier one failed (text prints it as a last `note:` line).
- Under `--output json`, an argument error that argparse catches prints one JSON object on stdout with `error` and the code `usage_error`, prints no usage text, and exits 2; the format is read from the arguments before they are parsed. [D-0023]
  `bartleby`, `new`, `content`, `theme`, or `config` with no command after it prints, under `--output json`, an error object on stdout and the help on stderr, and exits 1.
- A command-line argument that is not valid UTF-8 text, a path such as `--config` included, is a usage error before the command runs. [D-0034]
- Planned (decided fixes): `validate` runs its metadata check after the hooks that can change a page's metadata and its `template:` check after the hooks that can add a template, so a field `on_files` supplies or a template `on_env` adds passes as it does in `build` and `render`; the codes `E001` and `E003`, their line numbers, and the `note` line stay as they are. [D-0033]
  Today both checks run before any hook, so such a field is `E001` and such a template is `E003`.
- Under `--output json` a failed build's error object carries `errors`, a list with `file` and `message` for every page error, beside `error` and `file` for the first. [D-0023]
- The `warnings` array in the `build` JSON result holds every warning the build logged, and `errors` stays an empty list on success. [D-0023]
  `validate` reports the real `line` of a finding where the source holds it (a front matter key, a link) and `null` otherwise, text mode drops `:<line>` when there is none, and `validate` puts markwright render diagnostics in `warnings`. [D-0023]
  `validate` reports a page whose body fails to render (an unknown shortcode, a shortcode error) under the code `E005`. [D-0027]
- An exception outside the labeled types is an `internal_error` (exit 1) printed as `<Type>: <message>` with a hint that this is a bug in Bartleby unless the user's own files, permissions, or network caused it, followed by the full traceback on stderr, with the JSON error object on stdout under `--output json`. [D-0025]
- The empty-title error, the strict cross-reference error (and the `validate` `E004` line), and the shared-asset-directory error each carry a fix hint, and a test fails when a labeled error the package raises has none. [D-0017]
- `new page TITLE [--dir DIR]` reports the page file and the `nav` change in text and JSON (see Scaffold).

### Docs Site

- The project's docs under `docs/` are a Bartleby site (`docs/bartleby.yml`, content in `docs/content/`) and are the primary dogfood for the tool.
- Build it with `(cd docs && uv run bartleby build)`; the output is `docs/site/`, which is gitignored.
- The site uses the `scrivener` theme with `search`, `search.highlight`, `nav.tabs`, `nav.sidebar`, `nav.section-index`, `nav.back-to-top`, `content.code.copy`, and `color-mode.toggle`; `nav.toc-fold` is off.
- `site.url` is `https://bartleby.dev`, and `llms.txt`, `llms-full.txt`, and Markdown variants are on.
- The structure follows the Diataxis types.
  - Tutorial: `installation.md` and `quickstart.md`, top-level pages.
  - Explanation: `concepts/`, nine plain pages plus an index, listed in the nav as a directory.
  - How-to: the `guides` content type at `guides/posts/` (twelve guides), with RSS and Atom feeds, read time, a `tags` taxonomy, the excerpt separator `<!-- more -->`, and an `audience` metadata field limited to `new-user`, `existing-user`, `plugin-author`, and `theme-author`.
  - Reference: the `reference` content type at `reference/pages/` (twenty-six pages: configuration, CLI, themes, front matter fields, template context, plugin hooks, shortcodes, Markdown extensions, agent surface, build pipeline, errors, and the fifteen Markdown feature pages), with a `tags` taxonomy and the excerpt separator `<!-- end-excerpt -->`.
- Guides and Reference list each page in `nav` by hand, because a content-type directory is one nav link and listing the pages is what gives them a section sidebar.
  A new guide or reference page needs a `nav` entry.
- The reference pages are pinned to the code by `tests/test_docs_reference.py`: each surface is a pair of sets (found in code, found in docs) that must be equal.
  The surfaces cover hook events and signatures, config keys and defaults, CLI commands, arguments, and global flags, lint rules, serve event types, theme features, manifest keys, directory layout, base blocks, bundled themes, token names, template context keys, page attributes, global functions, agent toggles and files, `content-index.json` keys, JSON-LD types, and generated skill files.
- The same test file pins prose that quotes a number: the module count in `README.md`, `CLAUDE.md`, and `spec.md` (the phrase "The implementation is N single-responsibility modules"), the README Architecture module list, and the `Ejected theme 'scrivener' (N files)` line in `themes.md` and the theme guide against a real eject.
  A change that adds a module or a theme file updates those lines in the same change.
- `bartleby lint` on the docs reports zero findings, content rules and accessibility rules alike, pinned by `tests/test_linting_a11y.py`.
- The docs build strictly with no broken cross-reference, each content type's RSS and Atom feeds and the combined site feed carry entries, every `content-index.json` URL resolves to a built file, and the four agent files are checked against the built docs.
- Docs prose follows the writing hard rules: no em or en dashes, one sentence per line, Title Case headings, no bold-lead bullets, and no `[Link](x): description` bullets.
- Anything the docs claim works, works, and each claim has a test.
- CI runs `just check` in `.github/workflows/ci.yml`, and `.github/workflows/publish.yml` runs it before a release. [D-0024]
- One reference page per mkdocs-material reference feature (fifteen pages) gives the syntax, the emitted markup, and the theme hooks.
  The pages sit in the nav as a nested "Markdown Features" section under Reference and are linked from the "Reference Features" table in `markdown-extensions.md`; a test fails when a feature has no page or the nav does not link it.
  Their example images are in `docs/static/images/` and are linked root-absolute.
- Known gap: no test fetches or audits the rendered docs pages in a browser, so "renders cleanly and looks good" rests on manual review.






## Non-goals

1. Competing on raw build speed.
   Bartleby will not chase cold-build throughput against Zensical or Hugo; performance is not the pitch.
   A parallel or incremental build is not built and is not planned.
   The async dev server is about serving, not build speed.
2. Dynamic or CMS features.
   Bartleby stays a static generator: no server-rendered pages, no admin UI, no runtime backend.
3. Hosting or deployment.
   Bartleby generates the site; where it gets hosted is the user's responsibility.
4. A plugin marketplace or registry.
   Plugins stay simple local `hooks/*.py` files and entry-point packages; there is no curated ecosystem to maintain.
   The same holds for themes: `theme.package` is a plain entry point, and there is no theme registry.

## Component boundaries

The implementation is 41 single-responsibility modules under `src/bartleby/`, grouped by build-pipeline phase.

Config layer:
- `config.py`: load and validate `bartleby.yml`.
- `config_model.py`: the typed dataclasses, constants, `ConfigError`, and dotted-path helpers; a leaf that `config_schema.py` reads for defaults, so the schema never imports the loader.
- `authors.py`: author definition loading, validation, and resolution.
- `errors.py`: the shared `file: key path: message (fix: hint)` formatter behind every structured error.
- `config_schema.py`: every `bartleby.yml` key as data (path, type, default, choices, description), the single source for `--full-config`, `config schema`, and the configuration reference.
- `config_edit.py`: the one comment-preserving writer behind `config set`, `enable`, and `new site --full-config`.
- `content_shapes.py`: the content-type shapes `bartleby enable` can add to `bartleby.yml`; blog is the only one.

Content layer:
- `content.py`: content discovery, front matter parsing, and page data objects.
- `metadata.py`: build-time metadata validation against content-type schemas.
- `urls.py`: URL generation from content-type config and front matter.

Rendering:
- `markdown_pipeline.py`: the Markdown rendering pipeline with all default extensions, the icon pack options for markwright, and the message and fix hint for each markwright diagnostic.
- `accessibility.py`: the pipeline's last pass; type icons and hidden type words on admonitions and details, hidden environment names on fences, labels on task-list checkboxes, keyboard focus on tables and embeds.
- `shortcodes.py`: `[% %]` shortcode preprocessing rendered as Jinja2 fragments.
- `templates.py`: the Jinja2 environment, template lookup cascade, and context building.
- `crossrefs.py`: cross-reference resolution, rewriting `.md` links to output URLs.

Structure:
- `navigation.py`: navigation from config or auto-generated from directory structure.
- `taxonomies.py`: term collection, page mapping, and taxonomy page generation.
- `listings.py`: content-type listing page generation.
- `pagination.py`: splitting listings into pages.

Output:
- `search.py`: client-side search index for lunr.js.
- `feeds.py`: RSS 2.0 and Atom 1.0 feeds, per content type and site-wide.
- `sitemap.py`: `sitemap.xml` and `robots.txt`.
- `seo.py`: Open Graph, Twitter Card, and canonical-URL meta tags.
- `assets.py`: static file copying and co-located asset handling.
- `icons.py`: icon pack management, resolution, the shortcode pack directories for markwright, and build-time tree-shaking.

Agent surface:
- `llm.py`: `llms.txt`, `llms-full.txt`, per-page Markdown variants, and JSON-LD.
- `agent_surface.py`: `schema.json` and `content-index.json` build artifacts.
- `schema_introspection.py`: derive content-type, author, and taxonomy schemas.
- `content_query.py`: list and get discovered pages with curated fields.
- `skills.py`: deterministic agent-skill generation (`bartleby-write` / `review` / `ops`).
- `export.py`: serialize published pages as JSONL, JSON, or CSV.

Theme:
- `theme_compile.py`: resolve the Tailwind standalone binary and compile the resolved theme's CSS, emitting `theme.tokens` as CSS custom properties.
- `theme_loader.py`: manifest parsing, name/path/package resolution, the `extends` chain, and the eject and inspect operations.
- The `themes/` package: the bundled `base`, `material`, and `scrivener` themes, each a complete theme directory.

Quality and plugins:
- `lint_rules.py`: the `Rule` and `Finding` shapes the two lint modules share, importing nothing from the package.
- `linting.py`: the lint rule table and runner; content quality checks (broken links, missing descriptions, orphans).
- `linting_a11y.py`: the accessibility rules `lint` runs over each page's rendered body (alt text, heading order, link names, ids, table headers, iframe titles, `site.language`).
- `plugins.py`: base classes, hook dispatch, and `hooks/` directory discovery.

Orchestration and surfaces:
- `build.py`: the build pipeline orchestrator wiring all components together.
- `output.py`: structured result dataclasses plus a text/JSON formatter.
- `cli.py`: the argparse CLI commands.
- `server.py`: the dev server: one Starlette app on uvicorn that serves the built site and the live-reload socket on one port, with file watching and a full rebuild on every change.

## Success criteria

A reader tells Bartleby works when all of the following hold.

- `just check` is green, and `bartleby-ssg` installs and runs from a clean environment.
- `bartleby new site` then `bartleby serve` gives a three-column docs site with a working feature tour from a small `bartleby.yml`; `--full-config` shows every accepted option; `bartleby enable blog <name>` adds a blog whose RSS and Atom feeds carry entries.
- A newcomer can install, scaffold a site, add content, build, serve, and see a good-looking result without hitting rough edges, and every error says what to fix.
- The theme system works end to end: `theme.name`, `theme.path`, and `theme.package` select a theme, `extends` composes, `eject` and `inspect` expose the whole resolved system, and the bundled themes resolve through the same loader as a path theme.
- Both `material` and `scrivener` render a professional-looking site out of the box across home, listing, post, docs page (sidebar and table of contents), taxonomy, and 404 pages, with no custom CSS, and switching between them from config changes the look and nothing else.
- The docs site, itself a Bartleby site, builds and renders cleanly and is fit to be the public face of the project.
- The agent surface is complete and consistent: every published page has a valid Markdown variant and JSON-LD; `llms.txt`, `schema.json`, and `content-index.json` are correct and documented; generated skills reflect the site's real shape.
- The public interfaces (plugin hooks, config schema, template context, agent output formats) are documented and stable enough to build on.
- The bundled themes pass axe-core with zero violations on every page type, in both color modes and at phone width; `bartleby lint` runs the accessibility rule set by default; text-on-color token pairs are pinned at WCAG AA.
- Every mkdocs-material reference feature has a tour section with a visible result and a docs page, renders in both themes with no request to an external host other than an embed the author writes, and each bundled script loads only where a page uses it.
- Mason is willing to send it to people and show it off. This is the governing bar.
