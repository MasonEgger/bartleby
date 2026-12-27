# Bartleby Plan: Gap Cleanup

**Upcoming item:** gap cleanup

This plan builds the `gap cleanup` item from spec.md's Roadmap: every sentence in `## Goals` that starts `Planned (gap cleanup):`.
That is 42 sentences across 18 feature entries plus two bullets under Rules Every Feature Follows.
Everything else in Goals is built and out of scope.

The work falls into six packages, run in the order a newcomer or an agent meets the problems.
First-Run Truth fixes what the first build shows.
Typos Are Loud turns silent misconfiguration into errors.
No Tracebacks turns a user's mistake into a named error and gives a hook failure and a bug their own codes.
One Render Path routes `render` and `validate` through the build's own phases.
JSON Contract Holds makes `--output json` true for every command.
No Silent Overwrites stops two things landing on one URL.
A last section widens the dev server's watch list and runs the final gate.

## Starting Point

Verified against the tree at commit `f5cc1bd` on branch `v0.1.2`.

1. **The CLI boundary catches two groups.**
   `main` in src/bartleby/cli.py catches `UsageError` and `LABELED_ERRORS`, the tuple built from the seven keys of `_ERROR_CODES`.
   Any other exception leaves `main` as a traceback, and `parser.parse_args` runs before the output format is read.
2. **A failed build reports one error in JSON.**
   `_report_error` in src/bartleby/cli.py prints `exc.errors[0]` under `--output json` and every page error in text mode.
3. **`render` and `validate` render on their own.**
   `_cmd_render` and `_validate_crossrefs` in src/bartleby/cli.py each call `create_markdown_renderer(config)` and `process_shortcodes(page.raw_content, {"page": page}, env)`.
   `lint` calls `render_content(config_path, command="lint")` from src/bartleby/build.py, which returns published pages only.
   `_validate_crossrefs` skips a page on `ShortcodeError`, and every `ValidationError` it and `_cmd_validate` build carries `line=0`.
4. **Hook dispatch has no error handling.**
   `PluginCollection.run_event`, `run_query`, and `run_lifecycle` in src/bartleby/plugins.py call each handler directly.
   `_pair_failure_hooks` in src/bartleby/build.py fires `on_build_error` and `on_shutdown` for a `BuildError` only.
5. **Three raw exceptions escape the build.**
   `_coerce_date` in src/bartleby/content.py calls `datetime.date.fromisoformat` on any string.
   `_format_date` and `_resolve_field` in src/bartleby/urls.py raise `ValueError` for a dateless `{date}` and an unknown placeholder.
   `_render_shortcode` in src/bartleby/shortcodes.py catches `TemplateNotFound` only, so a Jinja error from `template.render` escapes.
6. **Navigation trusts every target.**
   `_build_explicit_item` in src/bartleby/navigation.py turns a string target with no matching page into `NavItem(title=title, url=_target_to_url(target))`, whatever the string holds.
7. **Config validation stops at the top level.**
   `_reject_unknown_top_level_keys` in src/bartleby/config.py is the only unknown-key check on the file.
   `_parse_config` copies `markdown_extensions` entries without reading their shape.
8. **The combined feed follows one switch.**
   `generate_feeds` and `feed_links_for_page` in src/bartleby/feeds.py, and `_resource_locations` in src/bartleby/agent_surface.py, each test `feed.enabled` alone.
9. **The agent files ignore two switches.**
   `generate_llms_txt` in src/bartleby/llm.py and `build_content_index` in src/bartleby/agent_surface.py always build the Markdown variant URL, and `_resource_locations` always lists `llms_txt`.
10. **Slugs and terms come from the raw text.**
    `_slug_for` in src/bartleby/urls.py slugifies the filename stem, and `_add_term` in src/bartleby/taxonomies.py keys terms by the value as written.
    `_read_intro_content` in src/bartleby/listings.py reads `content/<type name>/index.md`, and nothing keeps that file out of the static pages.
11. **`new post` writes its title unescaped; `new page` does not.**
    `_cmd_new_post` builds `title: "{args.title}"` with an f-string, while `_cmd_new_page` writes `json.dumps(args.title, ensure_ascii=False)`, which is a valid YAML double-quoted scalar.
12. **The watch list is a constant.**
    `WATCHED_PATHS` and `_CONFIG_FILES` in src/bartleby/server.py name `.authors.yml` literally, and `DevServer.watch_theme` is the only place a config-derived directory joins the watch.
13. **CI runs less than the gate.**
    `.github/workflows/ci.yml` and `.github/workflows/publish.yml` run `uv run pytest`, ruff over `src/ tests/`, and `uv run mypy src/`; the Justfile's `check` recipe also runs `mypy` over `tests/` and the smoke test.

## Design Decisions Carried From the Spec

- **A user's mistake is a named error with a fix hint and no traceback,** raised `from` the original exception. [D-0025]
- **A hook failure is `plugin_error` and a bug is `internal_error`.**
  Both are caught only in `main`, print the labeled line and then the full traceback on stderr every time, print the JSON error object on stdout under `--output json`, and exit 1. [D-0025]
- **`render` and `validate` share the build's phases and fire hooks,** with `on_startup` receiving `render` or `validate`. [D-0020]
- **A missing `nav` target is a config error;** a target whose page is not in the build is dropped with a warning. [D-0019]
- **With the Markdown variants off, the agent files point at the HTML page,** and `md_url` is `null` with the key kept. [D-0022]
- **`serve --output json` prints the `--events` lines.** [D-0018]
- **`validate` reports a render failure as `E005`.** [D-0027]
- **Nothing is dropped or overwritten in silence.** [D-0026]

## Spec Fences Honored

- **Invariants (spec.md):** no step adds a dependency, a `pymdownx` import, a mkdocs-material alias key, or a second builder for a derived value.
  Section 4 removes two per-command render paths, which is the "one builder" rule applied.
- **Non-goals (spec.md):** no step touches build speed, parallel or incremental builds, dynamic features, hosting, or a registry.
- **Deferred (spec.md Roadmap):** no step fixes a `Known gap:` sentence that stays in the spec (those wait under `remaining gaps`), adds a `float` metadata schema type, widens `--strict`, bumps the version, edits the `[0.1.0]` CHANGELOG headings, or implements `migrate mkdocs`, a fourth theme, fountain-py, multi-site linking, environment-variable config, or the skill generation rework.
- **Version:** Bartleby stays on 0.1.x; no step bumps the version.

## Current Status

Legend: [ ] not started, [~] in progress, [x] complete.

- [ ] Section 1: First-Run Truth (6 steps)
- [ ] Section 2: Typos Are Loud (6 steps)
- [ ] Section 3: No Tracebacks (6 steps)
- [ ] Section 4: One Render Path (3 steps)
- [ ] Section 5: JSON Contract Holds (6 steps)
- [ ] Section 6: No Silent Overwrites (4 steps)
- [ ] Section 7: Watch List and Final Gate (2 steps)

## Section 1: First-Run Truth

**Tools:**
- Skills: python:python
- MCPs: none
- Linters: uv run ruff check src/ tests/, uv run mypy src/ tests/

**Batch:** first-run-a

### Step 1: `new post` writes a title that round-trips

**Batch:** first-run-a

**NOTE**: `_cmd_new_page` already writes its title with `json.dumps(args.title, ensure_ascii=False)`; `_cmd_new_post` should do the same.

```text
1. RED: Write the round-trip tests first:
   - Modify tests/test_cli.py (or the file that already holds the `new post` tests; find it with `grep -rn "new.*post" tests/*.py`):
     - Test that `bartleby new post 'She said "hi"' --type blog` in a --blog scaffold writes a file whose front matter parses with `bartleby.content.parse_front_matter` and whose `title` equals the argument exactly
     - Test the same for a title holding a backslash, a colon followed by a space, and a leading `#`
     - Test that `bartleby build` succeeds in that project after the post is written with `draft: true` removed

2. Document the behavior:
   - Update docs/content/reference/pages/cli.md, the `new post` entry: any title round-trips through the front matter

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/cli.py, `_cmd_new_post`: write the title as `json.dumps(args.title, ensure_ascii=False)`, the form `_cmd_new_page` uses, in place of the f-string double quotes

4. RED: Add integration tests:
   - Test that the existing `new post` output for a plain title is byte-identical to before (the title stays between double quotes)

5. GREEN: Wire up integration minimally (no further change expected)

6. REFACTOR: none unless the two commands now share an obvious expression; do not extract a helper for one line

7. Update documentation: add a line under Unreleased, Fixed, in CHANGELOG.md

8. Verify meaningful test coverage of the title writer and run `just check`
```

### Step 2: The combined feed needs a feed-bearing type

**Batch:** first-run-a

**NOTE**: Three places test `feed.enabled` alone: `generate_feeds` and `feed_links_for_page` in src/bartleby/feeds.py and `_resource_locations` in src/bartleby/agent_surface.py. `compute_aggregate_types(config)` in feeds.py already lists the types the site feed merges.

```text
1. RED: Write the feed gate tests first:
   - Modify tests/test_feeds.py:
     - Test that a site with no content types writes no `feed.xml` and no `atom.xml` at the output root
     - Test that a site whose only content type has `feeds: []` writes neither file
     - Test that a site with one enabled type carrying `feeds: [rss, atom]` still writes both, and that `site.feed.enabled: false` still removes them
     - Test that `feed_links_for_page` returns no site-feed link when no enabled type has `feeds`
   - Modify tests/test_agent_surface.py:
     - Test that `schema.json` `resources.feeds` holds no entry with `content_type: null` when no enabled type has `feeds`
   - Modify tests/test_scaffold.py:
     - Test that the built plain scaffold has no `feed.xml`, no `atom.xml`, and no `<link rel="alternate"` feed link in `index.html`

2. Document the behavior:
   - Update docs/content/reference/pages/configuration.md, the `site.feed.enabled` row: the site feed is written only when at least one enabled type has `feeds`

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/feeds.py: add one public function that answers whether the combined feed is written (`feed.enabled` and a non-empty `compute_aggregate_types(config)`), and call it from `generate_feeds` and `feed_links_for_page`
   - Modify src/bartleby/agent_surface.py, `_resource_locations`: call the same function for the site-feed entries

4. RED: Add integration tests:
   - Test in tests/test_scaffold.py that the --blog scaffold still writes the site feed with its entry and links it from the page head

5. GREEN: Wire up integration minimally; fix any existing test that built a typeless site and expected the empty feed

6. REFACTOR: the three call sites read one function; no second copy of the condition remains (`grep -n "feed.enabled" src/bartleby/*.py`)

7. Update documentation: CHANGELOG.md Unreleased, Fixed

8. Verify meaningful test coverage of the gate and run `just check`
```

### Step 3: The `--strict` help and the ops skill say what the flag does (task)

**Batch:** first-run-a

```text
1. Scope:
   - Artifact(s): src/bartleby/cli.py (the `--strict` argument help), src/bartleby/skills.py (the ops skill line), tests/test_cli.py, tests/test_skills.py
   - Desired end state: both texts say `--strict` fails the build on unresolved cross-references, and neither says "validation errors"

2. Tooling:
   - Skills: python:python
   - MCPs: none
   - External: none

3. Do the work:
   - Write the tests first: in tests/test_cli.py assert the `build --help` text holds "unresolved cross-references" and not "validation errors"; in tests/test_skills.py assert the generated `bartleby-ops.md` holds the same wording and not "validation errors"
   - In src/bartleby/cli.py change the help string `Fail on cross-reference and validation errors` to `Fail the build on unresolved cross-references`
   - In src/bartleby/skills.py change the sentence that holds "fails the build on cross-reference and validation errors" to say `--strict` fails the build on unresolved cross-references
   - Run `grep -rn "validation errors" src/ docs/content README.md` and fix any other sentence that makes the same claim about `--strict`

4. Verify:
   - `just check`

5. Document:
   - CHANGELOG.md Unreleased, Fixed: one line
```

### Step 4: template-context.md documents every usage flag

**Batch:** first-run-b

**NOTE**: `_ASSET_USAGE_DETECTORS` in src/bartleby/build.py is the flag table. docs/content/reference/pages/template-context.md names `uses_math` only, in the `asset_usage` row.

```text
1. RED: Write the pin first:
   - Modify tests/test_docs_reference.py: add a surface in the file's existing found-in-code against found-in-docs style, where the code set is the keys of `bartleby.build._ASSET_USAGE_DETECTORS` (if the name is private to the test's import rules, read the keys through `asset_usage_flags("")`) and the docs set is every `uses_*` name in template-context.md
     - Test that the two sets are equal

2. Document the flags:
   - Update docs/content/reference/pages/template-context.md: under the `asset_usage` row add a table with one row per flag (`uses_math`, `uses_tables`, `uses_tooltips`, `uses_code_lines`, `uses_tabs`, `uses_annotations`, `uses_mermaid`, `uses_lightbox`), each with the markup that sets it and the bundled asset it gates, taken from the Build Pipeline entry in spec.md

3. GREEN: the docs edit in sub-step 2 is the change; no source change

4. RED: Add integration tests:
   - Test that `bartleby lint` on the docs still reports zero findings (tests/test_linting_a11y.py already holds this; run it)

5. GREEN: fix any lint finding the new table raises

6. REFACTOR: none

7. Update documentation: CHANGELOG.md Unreleased, Fixed

8. Verify the pin fails when a flag is removed from the docs table (remove one row, see red, restore it) and run `just check`
```

### Step 5: Both scaffold shapes are linted under `material`

**Batch:** first-run-b

**NOTE**: tests/test_linting_a11y.py lints both scaffold shapes in the default theme. tests/theme_helpers.py has `material_theme()` and tests/config_helpers.py has `replace_top_level_keys` for editing a scaffold's `theme` block.

```text
1. RED: Write the tests first:
   - Modify tests/test_linting_a11y.py: find the tests that scaffold a site and assert zero accessibility findings, and parametrize them over the theme (`scrivener`, `material`) so each scaffold shape (plain, `--blog`) is linted under both; set the theme by rewriting the scaffold's `theme` key with `replace_top_level_keys`
     - Test that the plain scaffold under `material` has zero accessibility findings
     - Test that the `--blog` scaffold under `material` has zero accessibility findings

2. Document: none (a test-only step)

3. GREEN: if a finding appears under `material`, fix the theme template or the scaffold content that causes it, never the rule

4. RED: Add integration tests: none beyond the two above

5. GREEN: none

6. REFACTOR: the theme list is one parametrize argument, not two copies of each test

7. Update documentation: none

8. Verify the four cases run (`uv run pytest tests/test_linting_a11y.py -k scaffold -v`) and run `just check`
```

### Step 6: CI runs the gate (task)

**Batch:** first-run-b

```text
1. Scope:
   - Artifact(s): .github/workflows/ci.yml, .github/workflows/publish.yml
   - Desired end state: both workflows run `just check` (ruff lint and format check, mypy over `src/` and `tests/`, pytest, the smoke test) in place of their partial lists, and publish.yml runs it before the build job

2. Tooling:
   - Skills: none
   - MCPs: none
   - External: `just` on the runner (install it with the `extractions/setup-just` action, pinned to a full version tag, or with `uv tool install rust-just`; pick the one that needs no new secret)

3. Do the work:
   - Read both workflow files in full first
   - In ci.yml, keep the Python matrix job and make its test step `just check`; remove the separate lint job only if every command it ran is inside `just check`
   - In publish.yml, replace the ruff, mypy, and pytest steps with `just check`
   - Do not change triggers, permissions, or the publish steps

4. Verify:
   - `just check` passes locally, and `python3 -c "import yaml,sys; [yaml.safe_load(open(p)) for p in sys.argv[1:]]" .github/workflows/ci.yml .github/workflows/publish.yml` exits 0
   - The workflows cannot be run from here; say so in the step report and add an owner item to .ai-sessions/notes.md asking Mason to watch the first CI run

5. Document:
   - CHANGELOG.md Unreleased, Changed: CI and the release workflow run the full gate
```

## Section 2: Typos Are Loud

**Tools:**
- Skills: python:python
- MCPs: none
- Linters: uv run ruff check src/ tests/, uv run mypy src/ tests/

**Batch:** typos-a

### Step 1: An unknown config key at any depth is a config error

**Batch:** typos-a

**NOTE**: `config_schema.resolve_path` already refuses a path the schema lacks, with a closest-key hint, for `--set` and `config set`, and it knows the open mappings (`markwright`, `theme.tokens`, `theme.icon_packs`, `ai.robots`) and the user-chosen name segments under `content_types` and `taxonomies`. It does not know the mapping form of `plugins`: `_parse_plugins` in src/bartleby/config.py accepts `plugins: {<name>: false}`, while `resolve_path('plugins.search')` refuses it because the schema lists `plugins` as a whole value. `_reject_unknown_top_level_keys` in src/bartleby/config.py is the only check the file gets.

```text
0. Check first: `resolve_path` in src/bartleby/config_schema.py treats a path as open only under a schema entry whose type is `mapping`, and `plugins` is typed `list`. Verify this against the code before any edit. If it is false, build against what the code does and record a deviation in .ai-sessions/notes.md.

1. RED: Write the validation tests first:
   - Modify tests/test_config.py:
     - Test that `site: {title: T, url: https://example.com, bogus: 1}` raises `ConfigError` with key path `site.bogus` and a hint
     - Test that `dev_server: {prot: 8001}` raises `ConfigError` whose hint names `dev_server.port`
     - Test that an unknown key inside a content type block (`content_types.blog.pathh`) and inside `content_types.blog.pagination` is refused
     - Test that keys under `markwright`, `theme.tokens`, `theme.icon_packs`, and `ai.robots` are still accepted, and that any content type name, taxonomy name, and metadata field name is still accepted
     - Test that `plugins: {search: false}` (the name-to-boolean form) and `plugins: [search]` (the list form) still load
     - Test that the scaffold's starter config, the `--full-config` output, and docs/bartleby.yml all still load
   - Modify tests/test_config_commands.py:
     - Test that `config set site.feed '{nope: 2}'` is refused and leaves the file unchanged
     - Test that `config set site.feed '{enabled: false}'` still works
     - Test that `--set plugins=[search]` and `--set plugins.search=false` are both accepted

2. Document the rule:
   - Update docs/content/reference/pages/configuration.md: an unknown key at any depth is an error with a closest-key hint; name the open mappings, `plugins` included
   - Update docs/content/reference/pages/errors.md if it lists config errors

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/config.py: replace `_reject_unknown_top_level_keys` with one check that walks the parsed mapping and asks the schema about every key path, using the public lookups in src/bartleby/config_schema.py (`resolve_path` and what it is built on); raise the same `ConfigError` shape the top-level check raises today
   - Modify src/bartleby/config_schema.py: keep `plugins` typed `list` (its `_fits` case accepts a list or a dict, which is what lets `--set plugins=[search]` work) and teach `resolve_path` that a key under `plugins` is open, so the file walk and `--set plugins.<name>=false` agree. Do not retype `plugins` to `mapping`
   - The check runs on the parsed file after overrides are applied, in the place `_reject_unknown_top_level_keys` runs now, so `validate_config_text` (which `config set` calls) gets it too

4. RED: Add integration tests:
   - Test in tests/test_cli.py that `bartleby validate` on a project with `site.bogus` exits 1 with code `config_error` under `--output json`

5. GREEN: Wire up integration minimally

6. REFACTOR: one walk, no second list of accepted keys; `grep -n "_TOP_LEVEL\|top_level" src/bartleby/config.py` shows no leftover parallel table unless tests pin it

7. Update documentation: CHANGELOG.md Unreleased, Changed (this can break a config that carried a stray key)

8. Verify meaningful test coverage of the walk and run `just check`
```

### Step 2: `markdown_extensions` entries are checked at load

**Batch:** typos-a

**NOTE**: `_parse_config` in src/bartleby/config.py copies the `markdown_extensions` list as is. The spec's native shape is a bare name or a mapping with `name` and `config`. The bundled extension names are in src/bartleby/markdown_pipeline.py. Never import `pymdownx` directly; resolve names with `importlib`.

```text
1. RED: Write the config tests first:
   - Modify tests/test_config.py:
     - Test that `markdown_extensions: [{toc: {permalink: true}}]` raises `ConfigError` at `markdown_extensions` whose hint shows `name: toc` with `config: {permalink: true}`
     - Test that an entry that is a mapping with `name` and `config` loads, and a bare string loads
     - Test that an entry with `name` plus an unknown third key is refused
     - Test that `markdown_extensions: [no_such_extension_xyz]` raises `ConfigError` at `markdown_extensions.no_such_extension_xyz` with a hint, and no `ImportError` escapes
     - Test that a bundled name (`toc`, `pymdownx.highlight`) and a short Python-Markdown name (`sane_lists`) load

2. Document the rule:
   - Update docs/content/concepts/markdown-pipeline.md and docs/content/reference/pages/markdown-extensions.md: the accepted shapes, and that the mkdocs shape is refused with the native shape in the hint

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/config.py: add a `_parse_markdown_extensions` helper beside the other per-section parse helpers, call it from `_parse_config`, and have it check each entry's shape and that the name resolves
   - Resolve a name the way Python-Markdown does (an entry point in the `markdown.extensions` group, else an importable module); read how `create_markdown_renderer` passes names to `markdown.Markdown` before choosing, and raise `ConfigError(..., key_path=f"markdown_extensions.{name}", hint=...) from exc`

4. RED: Add integration tests:
   - Test in tests/test_markdown_pipeline.py that a site override of a bundled extension's `config` still merges as before

5. GREEN: Wire up integration minimally

6. REFACTOR: none beyond naming

7. Update documentation: CHANGELOG.md Unreleased, Fixed

8. Verify meaningful test coverage and run `just check`
```

### Step 3: An unknown `url_format` placeholder is a config error

**Batch:** typos-a

**NOTE**: `_resolve_field` in src/bartleby/urls.py raises `ValueError` for a placeholder outside `slug`, `title`, `categories`, and `date`. The check is static, so it belongs at config load. The dateless `{date}` case is a page error and is Section 3 Step 2.

```text
1. RED: Write the tests first:
   - Modify tests/test_config.py:
     - Test that `content_types.blog.url_format: "{year}/{slug}"` raises `ConfigError` at `content_types.blog.url_format` whose hint lists the accepted placeholders
     - Test that `{slug}`, `{title}`, `{date}`, `{date:%Y/%m}`, and `{categories}` load
   - Modify tests/test_urls.py:
     - Test that the placeholder names config accepts and the names `urls.py` resolves are the same set

2. Document the rule:
   - Update docs/content/concepts/urls.md: an unknown placeholder is a config error; keep the "clear error" sentence and make it true

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/urls.py: expose the accepted placeholder names as one public constant, and have `_resolve_field` and `_format_url` read it
   - Modify src/bartleby/config.py, `_parse_content_type`: parse the format string's field names with `string.Formatter().parse` (read how `_format_url` parses it and use the same call) and raise `ConfigError` for a name outside the constant
   - If importing `bartleby.urls` from `bartleby.config` creates an import cycle, put the constant in src/bartleby/config_model.py and import it from both

4. RED: Add integration tests:
   - Test in tests/test_cli.py that `bartleby build` with the bad format exits 1 with code `config_error` and no traceback on stderr

5. GREEN: Wire up integration minimally

6. REFACTOR: `_resolve_field` keeps no unreachable `raise ValueError` for a name config already refused; if a branch is now dead, delete it

7. Update documentation: CHANGELOG.md Unreleased, Fixed

8. Verify meaningful test coverage and run `just check`
```

### Step 4: A `nav` target that does not exist is a config error

**Batch:** typos-b

**NOTE**: `_build_explicit_item` in src/bartleby/navigation.py receives `pages_by_source` (pages in the build) and falls through to `_target_to_url` for any string with no page. `build_navigation(config, pages)` has no view of the files on disk; the build's content directory is `config.config_dir / "content"`. A draft or excluded page's file exists on disk but is not in `pages`.

```text
1. RED: Write the navigation tests first:
   - Modify tests/test_navigation.py:
     - Test that `nav: [{Guide: guide/instal.md}]`, with `content/guide/install.md` on disk, raises `ConfigError` with key path `nav`, the entry named in the message, and a hint that says `guide/install.md`
     - Test that a missing `.md` target nested inside a section list raises the same error
     - Test that a target whose file exists but whose page is a draft (a normal build) produces no NavItem for that entry and logs one warning naming the entry
     - Test that a target excluded by `exclude_patterns` behaves the same as the draft case
     - Test that an existing page target, a directory target, and a content-type listing target behave as before

2. Document the rule:
   - Update docs/content/reference/pages/configuration.md, the `nav` section: a `.md` target must exist under `content/`; a target not in the build is dropped with a warning

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/navigation.py: in the branch where a string target ends in `.md` and has no page, check `(content_dir / target).is_file()`; raise `ConfigError` with a `difflib.get_close_matches` hint over the `.md` files under `content/` when it is absent, and log the warning and return no item when it is present
   - Pass the content directory into `build_navigation`'s helpers from `config.config_dir`; do not add a parameter callers must supply
   - A dropped entry is left out of the list: make `_build_explicit_item` return `NavItem | None` and filter in both callers

4. RED: Add integration tests:
   - Test in tests/test_cli.py that `bartleby build` and `bartleby validate` with the typo exit 1 with code `config_error`
   - Test in tests/test_server.py that a rebuild after the typo is introduced reports one error and keeps serving the last good output
   - Test in tests/test_new_page.py that `new page` still appends a `nav` entry that the build accepts

5. GREEN: Wire up integration minimally; `ConfigError` raised from navigation must reach the CLI as `config_error` (it is already in `LABELED_ERRORS`)

6. REFACTOR: `_target_to_url` no longer needs its `.md` branch if no caller reaches it; delete a dead branch

7. Update documentation: CHANGELOG.md Unreleased, Changed

8. Verify meaningful test coverage and run `just check`
```

### Step 5: An external URL in `nav` is an external link

**Batch:** typos-b

**NOTE**: `NavItem` in src/bartleby/navigation.py has `title`, `url`, `children`, `page`, `is_section`, and `index_url`. The nav partials are in src/bartleby/themes/base/templates/partials/nav_macros.html and in each bundled theme's templates. tests/test_docs_reference.py pins documented surfaces.

```text
1. RED: Write the tests first:
   - Modify tests/test_navigation.py:
     - Test that `nav: [{Source: "https://example.org/x"}]` yields a NavItem whose `url` is exactly `https://example.org/x` and whose `external` is `True`
     - Test that `mailto:me@example.org` passes through the same way
     - Test that an internal target has `external` `False`
     - Test that an external item is not in the previous and next page chain
   - Modify tests/test_theme_full.py (or the test file that renders nav in both themes):
     - Test that both `scrivener` and `material` render the external entry as `<a href="https://example.org/x"` in the header or sidebar nav, with no leading `/`

2. Document the field:
   - Update docs/content/reference/pages/configuration.md (`nav`: a target with a URL scheme is an external link) and docs/content/reference/pages/template-context.md (`NavItem.external`)

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/navigation.py: add `external: bool = False` to `NavItem`; in `_build_explicit_item`, treat a string target that `urllib.parse.urlsplit` gives a scheme as external and return `NavItem(title=title, url=target, external=True)` before any page lookup
   - Read the nav partials in base, scrivener, and material; if any of them prefixes or rewrites `item.url`, make it print an external URL as written. Add no icon, no `target="_blank"`, and no new CSS

4. RED: Add integration tests:
   - Test that a built site with an external nav entry passes `bartleby lint` with zero accessibility findings
   - Run tests/test_docs_reference.py; if it pins NavItem attributes, the docs edit in sub-step 2 satisfies it

5. GREEN: Wire up integration minimally

6. REFACTOR: none

7. Update documentation: CHANGELOG.md Unreleased, Added

8. Verify meaningful test coverage and run `just check`
```

### Step 6: Custom metadata keeps floats and mappings

**Batch:** typos-b

**NOTE**: `_coerce_custom_metadata` in src/bartleby/content.py returns `None` for a float, a mapping, and null, and `_split_metadata` then drops the key; that function is the only place the values are lost. The alias `PageMetadataValue` already ends in `| object`, so it admits them. `_check_type` in src/bartleby/metadata.py already refuses a float in an `integer` field ("expected integer for 'x', got float"), with no hint; today the check never sees a float because the value is dropped first. `curate_page_fields` in src/bartleby/agent_surface.py (through `_jsonable`) is the only reader of `page.custom_metadata` outside templates, so `content-index.json` is the one JSON output that carries custom fields; `content get` and `export` print none, and this step does not add them.

```text
0. Check first: `curate_page_fields` in src/bartleby/agent_surface.py is the only non-template reader of `page.custom_metadata`. Verify this against the code before any edit. If it is false, build against what the code does and record a deviation in .ai-sessions/notes.md.

1. RED: Write the tests first:
   - Modify tests/test_content.py:
     - Test that front matter `version: 1.2` gives `page.custom_metadata["version"] == 1.2`
     - Test that `links: {repo: "https://x", docs: "https://y"}` is kept as a mapping with string keys
     - Test that `subtitle: null` (and a bare `subtitle:`) leaves `subtitle` out of `custom_metadata`
   - Modify tests/test_metadata.py:
     - Test that a `required` field holding a float is not reported as missing
     - Test that a float in an `integer` field is a metadata error whose message names the value and whose hint says to use a whole number
     - Test that a `required` field set to null is reported as missing
   - Modify tests/test_agent_surface.py:
     - Test that a float and a mapping custom field appear in `content-index.json` with their JSON types, and that the file is still byte-identical across two builds

2. Document the rule:
   - Update docs/content/concepts/front-matter.md and docs/content/reference/pages/front-matter-fields.md: the kept types, and that null means absent

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/content.py, `_coerce_custom_metadata`: keep a float and a mapping (keys coerced to strings); null stays the one value that is not kept. Leave the `PageMetadataValue` alias alone
   - Modify src/bartleby/metadata.py, `_check_type`: the integer error for a float names the value and carries the hint

4. RED: Add integration tests:
   - Test that a template can print a float custom field (`{{ page.custom_metadata.version }}`) in a built page
   - Test that `_jsonable` in src/bartleby/agent_surface.py writes a nested mapping with sorted keys, so `content-index.json` stays deterministic

5. GREEN: Wire up integration minimally; fix `_jsonable` if a test shows it mishandling a float or a mapping, without `Any` or `cast`

6. REFACTOR: none

7. Update documentation: CHANGELOG.md Unreleased, Fixed

8. Verify meaningful test coverage and run `just check`
```

## Section 3: No Tracebacks

**Tools:**
- Skills: python:python
- MCPs: none
- Linters: uv run ruff check src/ tests/, uv run mypy src/ tests/

**Batch:** tracebacks-a

### Step 1: A bad `date` or `draft` is a metadata error

**Batch:** tracebacks-a

**NOTE**: `_coerce_date` in src/bartleby/content.py calls `datetime.date.fromisoformat` during discovery, before `validate_all_metadata` runs, and `_build_page` reads `draft` by truthiness. Metadata validation collects one error per problem across all pages; the fix must report through that list, not raise from discovery.

```text
1. RED: Write the tests first:
   - Modify tests/test_metadata.py:
     - Test that `date: 12/24/2026` is one metadata error on that page with a hint that says `use YYYY-MM-DD`, and that discovery raises nothing
     - Test that two pages with bad dates give two errors in one report
     - Test that `draft: "false"` (a quoted string) is a metadata error with the hint `use true or false without quotes`
     - Test that `draft: true`, `draft: false`, and an absent `draft` are accepted, and that `draft: yes` (a YAML boolean) is accepted
   - Modify tests/test_content.py:
     - Test that a YAML date, a YAML datetime, and an ISO string still give the same `page.date` as before

2. Document the rule:
   - Update docs/content/reference/pages/front-matter-fields.md (`date`, `draft`) and docs/content/reference/pages/errors.md

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/content.py: when the `date` string is not ISO, or `draft` is present and not a boolean, keep the raw value on the page in a form validation can see (read `Page` and choose the smallest change: a field for unparsed front matter problems is acceptable, a silent default is not) and leave `page.date` as `None` and `page.draft` as `False`
   - Modify src/bartleby/metadata.py, `validate_page_metadata`: report each recorded problem as a metadata error with the hint
   - Draft filtering runs before validation: make sure a page with a bad `draft` value still reaches validation in a normal build (read `_filter_and_validate` in src/bartleby/build.py)

4. RED: Add integration tests:
   - Test in tests/test_cli.py that `bartleby build` and `bartleby validate` with `date: 12/24/2026` exit 1, print one `build_error` (or the `E001` line for validate) and no `Traceback` on stderr

5. GREEN: Wire up integration minimally

6. REFACTOR: none

7. Update documentation: CHANGELOG.md Unreleased, Fixed

8. Verify meaningful test coverage and run `just check`
```

### Step 2: `{date}` on a dateless page is a page error

**Batch:** tracebacks-a

**NOTE**: `_format_date` in src/bartleby/urls.py raises `ValueError` when `page.date` is `None`. `generate_all_urls(pages, config)` runs in the build after metadata validation, and `_validate_urls` in src/bartleby/cli.py catches the `ValueError` and reports `E002` with no file.

```text
1. RED: Write the tests first:
   - Modify tests/test_urls.py:
     - Test that a content type with `url_format: "{date}/{slug}"` and one dateless page fails the build with one page error naming that page's source path, with a hint to add a `date` or remove `{date}` from `content_types.<name>.url_format`
     - Test that three dateless pages give three page errors in one `BuildError`
     - Test that a page with front matter `url` set is not reported, since the format is not used for it
   - Modify tests/test_cli.py:
     - Test that `bartleby validate` reports the same problem as an `E002` line that names the file

2. Document the rule:
   - Update docs/content/concepts/urls.md: the sentence that promises "a clear error" now describes this message

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/urls.py: raise a named error that carries the page's source path and the hint (a `ContentError` with `source_path`, or a small error type of the module's own if `ContentError` cannot carry a hint through `format_error`), `from` nothing since there is no original exception; `generate_all_urls` collects one per page and raises them together
   - Modify src/bartleby/build.py: the URL phase turns the collected problems into `PageError`s inside a `BuildError`, the way metadata errors are raised
   - Modify src/bartleby/cli.py, `_validate_urls`: report each collected problem with its file

4. RED: Add integration tests:
   - Test that `bartleby build --output json` for this case prints an error object with code `build_error` and no `Traceback` on stderr

5. GREEN: Wire up integration minimally

6. REFACTOR: `urls.py` raises no bare `ValueError` (`grep -n "ValueError" src/bartleby/urls.py` prints nothing)

7. Update documentation: CHANGELOG.md Unreleased, Fixed

8. Verify meaningful test coverage and run `just check`
```

### Step 3: A Jinja error inside a shortcode is a labeled page error

**Batch:** tracebacks-a

**NOTE**: `_render_shortcode` in src/bartleby/shortcodes.py catches `jinja2.TemplateNotFound` only; `template.render` can raise `jinja2.UndefinedError`, `jinja2.TemplateSyntaxError` (raised by `get_template`), and other `jinja2.TemplateError` subclasses. `ShortcodeError` is a bare `Exception` subclass with no fields: `_render_shortcode` passes it one string built by `format_error(message, hint=...)`. Keep that route. The build collects one `ShortcodeError` per page into its page errors.

```text
1. RED: Write the tests first:
   - Modify tests/test_shortcodes.py:
     - Test that a fragment `{{ missing.attr }}` raises `ShortcodeError` whose message names the shortcode and holds Jinja's message, with a hint that names `shortcodes/<name>.html`
     - Test that a fragment with a syntax error (`{% if %}`) raises `ShortcodeError` the same way, and the hint includes the line number Jinja reports
     - Test that the original Jinja exception is the `__cause__`
   - Modify tests/test_build.py:
     - Test that two pages that each call a broken shortcode fail the build with two page errors in one report and no traceback

2. Document the rule:
   - Update docs/content/reference/pages/shortcodes.md: what a fragment error looks like

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/shortcodes.py, `_render_shortcode`: catch `jinja2.TemplateError` around `get_template` and `render` (keep the `TemplateNotFound` branch first, since it has its own message) and raise `ShortcodeError(format_error(...)) from exc`
   - Catch `jinja2.TemplateError` only. A non-Jinja exception from a fragment is a bug and belongs to `internal_error`

4. RED: Add integration tests:
   - Test in tests/test_cli.py that the failed build prints `error [build_error] <page>: ...` lines and no `Traceback`

5. GREEN: Wire up integration minimally

6. REFACTOR: none

7. Update documentation: CHANGELOG.md Unreleased, Fixed

8. Verify meaningful test coverage and run `just check`
```

### Step 4: A hook exception is a `plugin_error`

**Batch:** tracebacks-b

**NOTE**: `PluginCollection.run_event`, `run_query`, and `run_lifecycle` in src/bartleby/plugins.py call handlers directly, and `register(name, handler)` keeps no record of where a handler came from. `_pair_failure_hooks` in src/bartleby/build.py handles `BuildError` only. `_ERROR_CODES` in src/bartleby/cli.py maps error types to codes, and `LABELED_ERRORS` is built from it; src/bartleby/server.py reads `LABELED_ERRORS` for rebuild errors. New error types carry `hint` and `source` and build `__str__` through `errors.format_error`. Of the seven labeled types only `ConfigError`, `AuthorError`, and `ThemeError` have a `hint` attribute, so an attribute test cannot tell a labeled error from a bug. src/bartleby/build.py imports plugins.py, so plugins.py cannot import `BuildError`.

```text
1. RED: Write the tests first:
   - Modify tests/test_plugins.py:
     - Test that a `hooks/seo.py` whose `on_page_content` raises `KeyError("x")` makes the dispatch raise `PluginError` whose text names `hooks/seo.py`, `on_page_content`, and `KeyError: 'x'`, with a hint, and whose `__cause__` is the `KeyError`
     - Test the same for a threaded event, the query event (`on_page_read_source`), and a lifecycle event
     - Test that a hook raising a labeled error on purpose (a `BuildError` or `ConfigError`) passes through unchanged
     - Test that after a hook failure in `on_page_content`, `on_build_error` receives the `PluginError` and `on_shutdown` fires once
     - Test that a failure inside `on_build_error` or `on_shutdown` itself raises `PluginError` and does not fire those two again

2. Document the behavior:
   - Update docs/content/reference/pages/plugin-hooks.md and docs/content/concepts/plugins-and-hooks.md: what a failing hook prints, and which events still fire
   - Update docs/content/reference/pages/errors.md: the `plugin_error` code

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/plugins.py: add `PluginError` in the module's error style; wrap each handler call in the three dispatch methods with one shared guard that catches `Exception`, lets the labeled Bartleby error types through, and raises `PluginError(...) from exc`. Name the hook from `handler.__module__` and `inspect.getsourcefile(handler)`, made relative to the project when it sits under it
   - The guard lets the labeled types through by class. `PluginCollection` gains a `passthrough: tuple[type[Exception], ...]` attribute, empty by default, and `_load_inputs` in src/bartleby/build.py sets it on the merged collection to the labeled types. `plugins.py` imports neither `build.py` nor `cli.py`
   - The labeled-type tuple must have one definition that both `build.py` and `cli.py` read. `LABELED_ERRORS` lives in cli.py today, which build.py cannot import; read the import graph and move the tuple to the lowest module that can import every labeled type without a cycle (build.py is the likely home, with cli.py building `_ERROR_CODES` beside it), and keep `from bartleby.cli import LABELED_ERRORS` working for src/bartleby/server.py
   - Modify src/bartleby/build.py, `_pair_failure_hooks`: handle `PluginError` beside `BuildError`, and skip re-firing an event that is itself the one that failed
   - Modify src/bartleby/cli.py: add `PluginError: "plugin_error"` to `_ERROR_CODES`

4. RED: Add integration tests:
   - Modify tests/test_cli.py:
     - Test that `bartleby build` with the failing hook exits 1, prints `error [plugin_error] hooks/seo.py: on_page_content: KeyError: 'x' (fix: ...)` on stderr, then a `Traceback (most recent call last):` block that shows the hook's own line
     - Test that `--output json` prints one JSON object with code `plugin_error` on stdout, and the traceback still goes to stderr
     - Test that the staging directory is removed and the previous output is untouched
   - Modify tests/test_server.py:
     - Test that a hook failure during a rebuild is reported as an error line and the server keeps serving

5. GREEN: Modify src/bartleby/cli.py, `_report_error`: for a `PluginError`, print the labeled line, then `traceback.print_exception` of the error on stderr, in both formats

6. REFACTOR: the three dispatch methods share the guard; no handler call is left unguarded (`grep -n "handler(" src/bartleby/plugins.py`)

7. Update documentation: CHANGELOG.md Unreleased, Fixed; if tests/test_docs_reference.py pins the error codes, update the page it names

8. Verify meaningful test coverage and run `just check`
```

### Step 5: Anything else is an `internal_error`

**Batch:** tracebacks-b

**NOTE**: `main` in src/bartleby/cli.py catches `UsageError` and `LABELED_ERRORS`. `BARTLEBY_DEBUG` makes `_report_error` re-raise. Two `except Exception` sites exist already and stay: the cleanup-then-re-raise in `_cmd_new_site` (cli.py) and the rebuild guard in `DevServer.rebuild` (server.py). The new handler is the one that reports an error, and it sits at the outermost boundary only. pyproject.toml has no `[project.urls]` table; the repository is `https://github.com/MasonEgger/bartleby` (CHANGELOG.md's link references).

```text
1. RED: Write the tests first:
   - Modify tests/test_cli.py:
     - Test that a command whose handler raises `RuntimeError("boom")` (patch one handler with monkeypatch) exits 1 and prints `error [internal_error] RuntimeError: boom (fix: ...)` on stderr, followed by a full `Traceback (most recent call last):` block
     - Test that the hint says this is a bug in Bartleby and names `https://github.com/MasonEgger/bartleby/issues`
     - Test that under `--output json` stdout holds exactly one JSON object with `code: internal_error` and `error`, and stderr holds the traceback
     - Test that `SystemExit` and `KeyboardInterrupt` are not caught
     - Test that with `BARTLEBY_DEBUG=1` the exception propagates as before
     - Test that an unreadable content file (chmod 000, skipped when running as root) in `bartleby content list` reports through this path and no bare traceback is the only output

2. Document the behavior:
   - Update docs/content/reference/pages/errors.md: the `internal_error` code, and that `plugin_error` and `internal_error` always print the traceback
   - Update docs/content/reference/pages/cli.md: the error code list

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/cli.py, `main`: add a final `except Exception as exc` after the two existing handlers that prints the labeled line and the traceback and exits 1; build the message with `format_error`
   - `internal_error` is not a key of `_ERROR_CODES`, since it has no exception type; keep the code string and the issues URL each in one constant in cli.py. Do not edit pyproject.toml

4. RED: Add integration tests:
   - Test that a `UsageError` and a labeled error still exit with their own codes and print no traceback

5. GREEN: Wire up integration minimally

6. REFACTOR: `_report_error` and the new handler share the "labeled line, then traceback" printing with Step 4; one function, two callers

7. Update documentation: CHANGELOG.md Unreleased, Fixed

8. Verify meaningful test coverage and run `just check`
```

### Step 6: Every labeled error carries a fix hint

**Batch:** tracebacks-b

**NOTE**: Three errors print no `(fix: ...)` part: the empty-title error in src/bartleby/metadata.py, the strict cross-reference error in src/bartleby/build.py (and the `E004` line `validate` prints), and the shared-asset-directory error in src/bartleby/build.py, whose advice sits after a semicolon in the message. The Agent Surface usage errors for `schema`, `content get`, and `render` are Section 5 Step 4.

```text
1. RED: Write the tests first:
   - Modify tests/test_metadata.py:
     - Test that a page with `title: ""` gives an error that ends with a `(fix: ...)` part telling the author to set a non-empty `title`
   - Modify tests/test_crossrefs.py:
     - Test that the strict-mode error for a link to `nope.md` ends with a hint that names the two fixes (correct the path, or create the page)
   - Modify tests/test_assets.py:
     - Test that the shared-asset-directory error carries its advice in the hint part, and that the message no longer holds the text after the semicolon
   - Modify tests/test_errors.py:
     - Add one test that builds a table of failing inputs, one row per labeled error site this plan has touched or named (config, author, content, theme, shortcode, agent surface, plugin, each page-error kind: metadata, URL, shortcode, template, strict cross-reference, shared asset), runs each, and asserts the printed line matches `\(fix: .+\)$`

2. Document: update docs/content/reference/pages/errors.md where it quotes any of the three messages

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/metadata.py, src/bartleby/build.py: build the three messages through `format_error(..., hint=...)`; read how `PageError` and `format_page_error` carry a hint today and use that route
   - Modify src/bartleby/cli.py: the `E004` line `validate` prints carries the same hint

4. RED: Add integration tests:
   - `grep -rn "raise \(BuildError\|ConfigError\|AuthorError\|ThemeError\|ShortcodeError\|ContentError\|AgentSurfaceError\|ThemeCompileError\|UsageError\)" src/bartleby | wc -l` and read each site that has no `hint=`; add a row to the table test for any site that can reach a user, and give it a hint

5. GREEN: Wire up integration minimally

6. REFACTOR: none

7. Update documentation: CHANGELOG.md Unreleased, Fixed

8. Verify meaningful test coverage and run `just check`
```

## Section 4: One Render Path

**Tools:**
- Skills: python:python
- MCPs: none
- Linters: uv run ruff check src/ tests/, uv run mypy src/ tests/

**Batch:** render-path

### Step 1: `render` prints the build's own body

**NOTE**: `render_content(config_path, *, command="export")` in src/bartleby/build.py runs `_load_inputs`, `_filter_and_validate(state, include_drafts=False)`, and `_render_page_bodies(state, strict=False)`, and returns the published pages. `_cmd_render` in src/bartleby/cli.py renders one page on its own path and returns drafts too. `render` takes no `--set` or `--base-url`.

```text
1. RED: Write the tests first:
   - Modify tests/test_cli.py (or the file holding the `render` tests):
     - Test that `bartleby render PATH` prints the same HTML as the body embedded in the built page for a page that calls a shortcode reading `{{ build.bartleby_version }}`
     - Test that a `hooks/x.py` `on_page_content` that appends a marker shows in `render` output
     - Test that a project theme overriding an Octicon (`icons/octicons/info-16.svg`) changes the admonition icon in `render` output
     - Test that `render` still renders a draft page
     - Test that `--format markdown` prints the source after shortcodes and `--format metadata` prints the same fields as before
     - Test that a missing page still exits 2, and now carries a fix hint
     - Test that `render` writes nothing under the output directory and leaves no `.bartleby-build-*` directory
   - Modify tests/test_plugins.py:
     - Test that `render` fires `on_startup("render")`, the events through `on_page_content`, and `on_shutdown`, and never `on_page_context`, `on_post_page`, or `on_post_build`

2. Document the behavior:
   - Update docs/content/reference/pages/cli.md (`render`), docs/content/reference/pages/plugin-hooks.md (the commands that fire hooks and the `on_startup` values), and docs/content/reference/pages/agent-surface.md

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/build.py, `render_content`: add a keyword-only `include_drafts: bool = False` passed to `_filter_and_validate`, and return every content page that was rendered when it is true (read `_BuildState` for the right list; `RenderedContent.pages` must hold the page `render` asks for, drafts included)
   - `RenderedContent` must also give the caller each page's Markdown after shortcodes (for `--format markdown`) and the unresolved cross-references per page (for the `warnings` array); read what `_render_page_bodies` already keeps on the page or the state and expose that, adding a field only when nothing holds it
   - Modify src/bartleby/cli.py, `_cmd_render`: call `render_content(config_path, command="render", include_drafts=True)`, find the page, and build `RenderOutput` from it; delete the function's own `create_jinja_env`, `process_shortcodes`, `create_markdown_renderer`, `render_markdown`, and `resolve_page_crossrefs` calls

4. RED: Add integration tests:
   - Test that `bartleby render PATH --output json` is byte-identical across two runs

5. GREEN: Wire up integration minimally

6. REFACTOR: remove imports `_cmd_render` no longer needs

7. Update documentation: CHANGELOG.md Unreleased, Changed (render now runs plugin hooks and renders every page body)

8. Verify meaningful test coverage and run `just check`
```

### Step 2: `validate` checks the build's own bodies

**NOTE**: `_cmd_validate` in src/bartleby/cli.py runs metadata, URL, template-override, and cross-reference checks over `discover_content` output, drafts included, and `_validate_crossrefs` builds its own renderer and skips a page on `ShortcodeError`. `render_content` raises `BuildError` when metadata validation or a page render fails. `validate` takes `--set` and `--base-url`; `render_content` takes no overrides today.

```text
1. RED: Write the tests first:
   - Modify tests/test_cli.py (or the file holding the `validate` tests):
     - Test that a page calling an unknown shortcode makes `validate` exit 1 with one `E005` error naming the page and the shortcode
     - Test that a shortcode fragment reading `{{ build.date }}` validates cleanly
     - Test that a broken cross-reference that an `on_page_markdown` hook introduces is reported as `E004`
     - Test that a page with a metadata error and another with a broken link report `E001` only, with a note in the output that cross-references are checked once metadata and URLs are valid; and that fixing the metadata error then reports the `E004`
     - Test that `validate --set site.title=X` and `--base-url` still apply
     - Test that drafts are still checked, and `files_checked` counts them
   - Modify tests/test_plugins.py:
     - Test that `validate` fires `on_startup("validate")`, the events through `on_page_content`, and `on_shutdown`

2. Document the behavior:
   - Update docs/content/reference/pages/cli.md (`validate`: the `E005` code and the order of checks) and docs/content/reference/pages/plugin-hooks.md

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/build.py, `render_content`: accept the config overrides `_load_inputs` already takes and pass them through
   - Modify src/bartleby/cli.py, `_cmd_validate`: keep the metadata, URL, and template-override checks as they are; when they find no `E001` or `E002` error, call `render_content(config_path, command="validate", include_drafts=True, ...)`, turn each unresolved cross-reference it reports into an `E004` error, and catch `BuildError` to turn each of its page errors into an `E005` error
   - Delete `_validate_crossrefs` and its imports

4. RED: Add integration tests:
   - `grep -n "create_markdown_renderer(" src/bartleby/cli.py` prints nothing; add this as a test in tests/test_import_health.py only if that file already holds source greps of this kind, else check it by hand and say so in the report

5. GREEN: Wire up integration minimally

6. REFACTOR: `cli.py` no longer imports `process_shortcodes`, `render_markdown`, `create_markdown_renderer`, or `resolve_page_crossrefs` unless another command uses them

7. Update documentation: CHANGELOG.md Unreleased, Changed; update the CLAUDE.md sentence that names which commands render through `build.render_content`

8. Verify meaningful test coverage and run `just check`
```

### Step 3: `validate` reports real lines and fills `warnings`

**NOTE**: Every `ValidationError` in src/bartleby/cli.py is built with `line=0`, and `ValidateOutput.warnings` in src/bartleby/output.py is never filled. The one line finder is the method `_Source.line_of(*needles)` on a private class in src/bartleby/linting_a11y.py: it searches `page.raw_content` for the first needle found, adds `content.front_matter_lines(page)`, and returns 0 when nothing matches. src/bartleby/linting.py has no finder, and its own findings carry no line. Reuse that search; do not write a second one. `render_content` logs markwright diagnostics through `_log_diagnostics`.

```text
1. RED: Write the tests first:
   - Modify tests/test_cli.py:
     - Test that an `E001` error for a bad `tier` field reports the 1-based line of `tier:` in the file
     - Test that an `E004` error reports the line of the link in the file, front matter counted
     - Test that an error with no findable line reports `line: null` in JSON and prints `<file> [<code>] ...` with no `:<line>` in text
     - Test that a page with an unclosed markwright directive puts one entry in `warnings` with the diagnostic's message, hint, and line, and that `valid` stays true
     - Test that `markwright.warn: false` leaves `warnings` empty
   - Modify tests/test_output.py:
     - Test `ValidateOutput.to_text` and `to_dict` for an error with and without a line

2. Document the behavior:
   - Update docs/content/reference/pages/cli.md: the `validate` JSON shape (`line` may be null; what `warnings` holds)

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/output.py: `ValidationError.line` becomes `int | None`, and `to_text` drops `:<line>` when it is `None`
   - Modify src/bartleby/cli.py: fill `line` for `E001` (search for the field name as a front matter key), `E003` (the `template:` key), and `E004` (the link target), through the search `_Source.line_of` does
   - Modify src/bartleby/linting_a11y.py and src/bartleby/content.py: move the search into one public function beside `front_matter_lines` in content.py (a page and needles in, the file line or `None` out), and have `_Source.line_of` call it and keep returning 0 for a miss, so lint output does not change
   - Modify src/bartleby/build.py: `RenderedContent` gives the caller the markwright diagnostics per page (add a field if Step 1 did not), and `_cmd_validate` turns them into `warnings`

4. RED: Add integration tests:
   - Test that `bartleby validate --output json` on the docs site (`docs/`) is valid with `errors: []`

5. GREEN: Wire up integration minimally

6. REFACTOR: no `line=0` literal remains in src/bartleby/cli.py

7. Update documentation: CHANGELOG.md Unreleased, Fixed

8. Verify meaningful test coverage and run `just check`
```

## Section 5: JSON Contract Holds

**Tools:**
- Skills: python:python
- MCPs: none
- Linters: uv run ruff check src/ tests/, uv run mypy src/ tests/

**Batch:** json-a

### Step 1: An argparse error is a JSON object under `--output json`

**Batch:** json-a

**NOTE**: `main` in src/bartleby/cli.py calls `parser.parse_args(argv)` before it reads the format, and argparse prints usage text and exits 2 on an error. Subparsers are created by `_build_parser`; argparse builds each subparser with the parent's class.

```text
1. RED: Write the tests first:
   - Modify tests/test_cli.py:
     - Test that `bartleby --output json build --bogus` prints exactly one JSON object on stdout with `code: usage_error` and an `error` that holds argparse's message, prints nothing on stderr, and exits 2
     - Test the same with the flag after the subcommand (`bartleby build --bogus --output json`) and with `--output=json`
     - Test an invalid choice (`render x --format pdf`), a port out of range (`serve --port 99999`), an unknown lint rule id, and a malformed content type name for `enable`
     - Test that without `--output json` the usage text and exit 2 are unchanged
     - Test that `--help` under `--output json` still prints help and exits 0

2. Document the behavior:
   - Update docs/content/reference/pages/cli.md: argument errors honor `--output json`

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/cli.py: add an `argparse.ArgumentParser` subclass whose `error(message)` raises `UsageError(message)`; use it for the top-level parser and every subparser (`add_subparsers(parser_class=...)` where needed)
   - In `main`, read the format from `argv` before parsing with one small scan for `--output json` and `--output=json`, wrap `parse_args` so a `UsageError` goes through `_emit_error` in that format, and in text mode print argparse's usual usage block and message so the text output is unchanged

4. RED: Add integration tests:
   - Test that every subcommand in the parser reports an unknown flag as JSON (walk the subparser tree the way tests/test_docs_reference.py walks commands)

5. GREEN: Wire up integration minimally

6. REFACTOR: none

7. Update documentation: CHANGELOG.md Unreleased, Fixed

8. Verify meaningful test coverage and run `just check`
```

### Step 2: A failed build lists every page error in JSON

**Batch:** json-a

**NOTE**: `_report_error` in src/bartleby/cli.py prints `ErrorOutput(message=first.message, code=code, file=first.file_path)` for a `BuildError` under JSON. `ErrorOutput` is in src/bartleby/output.py.

```text
1. RED: Write the tests first:
   - Modify tests/test_cli.py:
     - Test that a build with two bad pages under `--output json` prints one object with `code`, `error` and `file` for the first error, and `errors`, a list of two objects each with `file` and `message`, in the order text mode prints them
     - Test that a non-build error (a config error) has no `errors` key
   - Modify tests/test_output.py:
     - Test `ErrorOutput.to_dict` with and without the list

2. Document the behavior:
   - Update docs/content/reference/pages/cli.md and docs/content/reference/pages/errors.md: the failed-build JSON shape

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/output.py: `ErrorOutput` gains an optional list of page errors that `to_dict` prints as `errors` when present
   - Modify src/bartleby/cli.py, `_report_error`: pass every `exc.errors` entry

4. RED: Add integration tests:
   - Test that the JSON is byte-identical across two runs of the same failing build

5. GREEN: Wire up integration minimally

6. REFACTOR: none

7. Update documentation: CHANGELOG.md Unreleased, Fixed

8. Verify meaningful test coverage and run `just check`
```

### Step 3: The `build` JSON carries the warnings the build logged

**Batch:** json-a

**NOTE**: `BuildOutput` in src/bartleby/output.py has `warnings: list[Warning]` and prints `errors` and `warnings`; both are always empty. Build warnings are `_LOGGER.warning` calls on loggers under `bartleby`: four sites in src/bartleby/build.py, and one each in src/bartleby/navigation.py (the disabled-type `nav` entry, plus the dropped entry Section 2 Step 4 adds), src/bartleby/markdown_pipeline.py, and src/bartleby/templates.py, which have no access to `_BuildState`. `_configure_logging` in src/bartleby/cli.py sets the `bartleby` logger's own level to `ERROR` under `--quiet`, which stops a warning record before any handler sees it. `Warning` in src/bartleby/output.py has three required fields, `file`, `message`, and `code`, and two users: `BuildOutput` (`warnings` and `errors`, printed in text as `warning [code] file: message`) and `RenderOutput.warnings`, built in `_cmd_render`. `ValidateOutput.warnings` holds `ValidationError` objects and belongs to Section 4 Step 3. `BuildResult` in src/bartleby/build.py is what `BuildOutput.from_result` reads.

```text
0. Check first: `Warning` in src/bartleby/output.py is used only by `BuildOutput` and `RenderOutput`. Verify this against the code before any edit. If it is false, build against what the code does and record a deviation in .ai-sessions/notes.md.

1. RED: Write the tests first:
   - Modify tests/test_cli.py:
     - Test that a build with one unresolved cross-reference (no `--strict`) prints `warnings` with one object that holds the message, and that the same message is still on stderr as `WARNING: ...`
     - Test that a markwright diagnostic and an unimplemented theme feature each appear in `warnings`
     - Test that a clean build prints `warnings: []` and `errors: []`
     - Test that `--quiet --output json` still fills `warnings`
     - Test that two builds of the same site print byte-identical `warnings`
   - Modify tests/test_build.py:
     - Test that `BuildResult` carries the warnings in the order they were logged

2. Document the behavior:
   - Update docs/content/reference/pages/cli.md: the `build` JSON `warnings` field and that `errors` is empty on success

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/build.py: for the length of one `build` call, attach a `logging.Handler` to the `bartleby` logger that keeps each `WARNING` record's formatted message in order, remove it in a `finally`, and put the messages on `BuildResult`. This is the one collector for every site, in build.py and outside it; no warning call site changes
   - Modify src/bartleby/cli.py, `_configure_logging`: keep the `bartleby` logger's level at `WARNING` or lower and put the `--quiet` threshold on the stderr handler, so `--quiet` still hides warnings from stderr while the collector sees them
   - Modify src/bartleby/output.py: `BuildOutput.from_result` maps each message to a `Warning`; make `file` and `code` optional on `Warning` and leave an absent one out of `to_dict` and `to_text`, keeping what `render` prints for a warning that has both unchanged

4. RED: Add integration tests:
   - Test in tests/test_server.py that a rebuild still prints its text lines as before

5. GREEN: Wire up integration minimally

6. REFACTOR: the handler is added and removed in one context manager in build.py, and a test proves no handler is left on the `bartleby` logger after a failed build

7. Update documentation: CHANGELOG.md Unreleased, Fixed

8. Verify meaningful test coverage and run `just check`
```

### Step 4: The agent commands refuse an unknown type and give hints

**Batch:** json-b

**NOTE**: `_cmd_content_list` in src/bartleby/cli.py passes `args.type` to `list_content` with no check. `_unknown_content_type(name, config)` in cli.py already builds the usage error `new post` and `export` raise. `_cmd_render` raises `UsageError(f"no content page at {args.path!r}")` with no hint; `schema` and `content get` errors come from src/bartleby/schema_introspection.py and src/bartleby/content_query.py.

```text
1. RED: Write the tests first:
   - Modify tests/test_content_query.py and tests/test_cli.py:
     - Test that `bartleby content list --type nope` exits 2 with code `usage_error` and a hint that lists the defined content types
     - Test that `content list --type blog` and `content list` with no `--type` are unchanged
     - Test that `content get missing.md` exits 2 with a hint that names `bartleby content list` and, when a close path exists, the closest match
     - Test that `render missing.md` carries the same kind of hint
   - Modify tests/test_schema_introspection.py:
     - Test that `schema nope` exits 2 with a hint that lists the defined types plus `authors` and `taxonomies`

2. Document the behavior:
   - Update docs/content/reference/pages/cli.md and docs/content/reference/pages/agent-surface.md

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/cli.py: `_cmd_content_list` raises `_unknown_content_type` for a type the config does not define; the `schema`, `content get`, and `render` errors are built with `format_error(..., hint=...)`
   - Read `_unknown_content_type` first; if `schema`'s hint can reuse it with the two extra targets, extend it by one keyword argument and do not write a second function

4. RED: Add integration tests:
   - Test that each of the four errors prints one JSON object under `--output json`

5. GREEN: Wire up integration minimally

6. REFACTOR: none

7. Update documentation: CHANGELOG.md Unreleased, Fixed; add the four to the table test in tests/test_errors.py from Section 3 Step 6

8. Verify meaningful test coverage and run `just check`
```

### Step 5: The agent files honor the `ai` switches

**Batch:** json-b

**NOTE**: `generate_llms_txt` in src/bartleby/llm.py and `build_content_index` in src/bartleby/agent_surface.py always build `absolute_url(config.site.url, markdown_variant_url(page.output_url))`. `_resource_locations` in agent_surface.py always lists `llms_txt`. The four agent files are byte-identical across builds, and a test pins it.

```text
1. RED: Write the tests first:
   - Modify tests/test_llm.py:
     - Test that with `ai.markdown_variants: false` each `llms.txt` entry links to the page's absolute HTML URL (ending in `/`), not to `index.md`
     - Test that with the variants on, the links are unchanged
   - Modify tests/test_agent_surface.py:
     - Test that with `ai.markdown_variants: false` every `md_url` in `content-index.json` is JSON `null` and the key is present
     - Test that with `ai.llms_txt: false`, `schema.json` `resources` has no `llms_txt` key, and with it on the key is unchanged
     - Test that with the variants off, every URL in `llms.txt` and `content-index.json` resolves to a file the build wrote (reuse the resolver the docs-site test uses for `content-index.json` URLs)
     - Test that all four files are still byte-identical across two builds in each switch setting

2. Document the behavior:
   - Update docs/content/reference/pages/agent-surface.md: what each file says when a switch is off

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/llm.py and src/bartleby/agent_surface.py: read `config.ai.markdown_variants` and `config.ai.llms_txt` at the three sites
   - If the two files would each grow the same "variant URL or HTML URL" expression, put it in one function in src/bartleby/llm.py beside `markdown_variant_url` and call it from both

4. RED: Add integration tests:
   - Run tests/test_docs_reference.py; if it pins the `content-index.json` keys or the agent toggles, update the docs page it names

5. GREEN: Wire up integration minimally

6. REFACTOR: none

7. Update documentation: CHANGELOG.md Unreleased, Fixed

8. Verify meaningful test coverage and run `just check`
```

### Step 6: `serve` honors `--output json` and `--quiet`

**Batch:** json-b

**NOTE**: `_cmd_serve` in src/bartleby/cli.py passes `events=args.events` to `DevServer`, which prints one JSON object per line when it is true and text otherwise. `DevServer` takes no quiet flag today. tests/server_helpers.py holds the server test helpers.

```text
1. RED: Write the tests first:
   - Modify tests/test_server.py:
     - Test that `serve --output json` prints the same `ready`, `change`, `rebuild`, and `error` lines `--events` prints, and no text line
     - Test that `--events` with `--output text` is unchanged
     - Test that `serve --quiet` in text mode prints no build summary, no `Serving at`, no `Press Ctrl+C to stop`, and no `Rebuilt` line
     - Test that `serve --quiet` still prints `error: <path>: <message>` on stderr for a failed rebuild
     - Test that `--quiet --output json` still prints every JSON line
   - Modify tests/test_cli.py:
     - Test that `_cmd_serve` turns `--output json` into the server's events mode

2. Document the behavior:
   - Update docs/content/reference/pages/cli.md, the `serve` entry

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/cli.py, `_cmd_serve`: `events` is true when `args.events` is set or the output format is `json`; pass `quiet`
   - Modify src/bartleby/server.py, `DevServer`: accept a keyword-only `quiet: bool = False` and skip the startup and `Rebuilt` text lines when it is set

4. RED: Add integration tests:
   - Test that the first-build failure path still exits 1 with the normal error output under both flags

5. GREEN: Wire up integration minimally

6. REFACTOR: none

7. Update documentation: CHANGELOG.md Unreleased, Fixed

8. Verify meaningful test coverage and run `just check`
```

## Section 6: No Silent Overwrites

**Tools:**
- Skills: python:python
- MCPs: none
- Linters: uv run ruff check src/ tests/, uv run mypy src/ tests/

**Batch:** overwrites

### Step 1: A page bundle's `index.md` takes its directory name as slug

**NOTE**: `_slug_for` in src/bartleby/urls.py returns `slugify(page.abs_source_path.stem)` unless the page sets `slug`. The path-based default already maps `index.md` to its directory.

```text
1. RED: Write the tests first:
   - Modify tests/test_urls.py:
     - Test that `content/blog/posts/my-trip/index.md` in a type with `url_base: blog` gets `/blog/my-trip/`
     - Test the same page with `url_format: "{date:%Y}/{slug}"` gets `/2026/my-trip/` for a 2026 date
     - Test that two bundles in one type get two different URLs
     - Test that a front matter `slug` still wins, and that a non-index file's slug is unchanged
     - Test that an `index.md` directly in the type's `path` (no bundle directory below it) keeps today's result; read the code to see what that is and pin it

2. Document the behavior:
   - Update docs/content/concepts/urls.md and docs/content/concepts/content-organization.md: a bundle's slug

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/urls.py, `_slug_for`: when the stem is `index`, use the parent directory's name

4. RED: Add integration tests:
   - Test in tests/test_assets.py that a bundle's co-located asset lands beside the page at the new URL

5. GREEN: Wire up integration minimally

6. REFACTOR: none

7. Update documentation: CHANGELOG.md Unreleased, Fixed

8. Verify meaningful test coverage and run `just check`
```

### Step 2: The listing intro file is never also a static page

**NOTE**: `_read_intro_content` in src/bartleby/listings.py reads `content/<type name>/index.md`. With the blog shape's `path: <name>/posts`, that file is outside the type's `path`, so `discover_content` in src/bartleby/content.py also returns it as a static page at `/<name>/`.

```text
1. RED: Write the tests first:
   - Modify tests/test_listings.py:
     - Test that in a `--blog`-shaped site with `content/blog/index.md`, the build's page list holds exactly one page at `/blog/` (the generated listing) and its intro is the file's rendered body
     - Test that `sitemap.xml` lists `/blog/` once, that the search index and `llms.txt` do not list it, and that no `blog/index.md` Markdown variant is written
     - Test that with the type disabled, `content/blog/index.md` is an ordinary static page again
     - Test that `content/blog/index.md` in a site with no content type named `blog` is an ordinary static page
   - Modify tests/test_navigation.py:
     - Test that a `nav` entry targeting `blog/` still links the listing, and that a `nav` entry targeting `blog/index.md` is the "not in the build" case from Section 2 Step 4 (dropped with a warning)

2. Document the behavior:
   - Update docs/content/concepts/content-organization.md and docs/content/concepts/taxonomies.md if either describes the intro file

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/content.py, `discover_content`: skip `<name>/index.md` for each enabled content type `<name>` so it is not a page; it must not become a co-located asset either
   - Keep the path rule in one place: expose the intro path from src/bartleby/listings.py (or a function both modules import) and have `_read_intro_content` and discovery read it

4. RED: Add integration tests:
   - Test that the `--blog` scaffold and the docs site still build with no warning and lint at zero findings

5. GREEN: Wire up integration minimally

6. REFACTOR: none

7. Update documentation: CHANGELOG.md Unreleased, Fixed

8. Verify meaningful test coverage and run `just check`
```

### Step 3: Terms that share a slug are one term

**NOTE**: `_add_term` in src/bartleby/taxonomies.py keys `taxonomy_data.terms` by the value as written, so `Python` and `python` are two `TaxonomyTerm`s with one slug. `taxonomy_links_for` and `_link_for` look a page's value up in the same mapping. Pages arrive in sorted source-path order.

```text
1. RED: Write the tests first:
   - Modify tests/test_taxonomies.py:
     - Test that pages tagged `Python` (in `a.md`) and `python` (in `b.md`) produce one term named `Python` with both pages and `count == 2`
     - Test that the term page is generated once and lists both pages
     - Test that `page.taxonomy_links` on the `b.md` page links to that one term page, and the link's `term` reads `Python`
     - Test that the same merge holds in the scoped (per content type) data
     - Test that `schema.json` `taxonomies` reports one term with count 2
     - Test that two values with different slugs stay separate

2. Document the behavior:
   - Update docs/content/concepts/taxonomies.md: values that slugify alike are one term, named by the first spelling in source-path order

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/taxonomies.py: key terms by slug, keep the first spelling as `name`, and make the lookups that read `terms` by value go through the slug
   - Read every reader of `TaxonomyData.terms` (`grep -rn "\.terms" src/bartleby`) and keep each working; templates iterate `terms` values, so the mapping's values must stay `TaxonomyTerm` objects

4. RED: Add integration tests:
   - Test that the docs site and the `--blog` scaffold build with the same term pages as before

5. GREEN: Wire up integration minimally

6. REFACTOR: none

7. Update documentation: CHANGELOG.md Unreleased, Fixed; update docs/content/reference/pages/template-context.md if it says what `taxonomies` is keyed by

8. Verify meaningful test coverage and run `just check`
```

### Step 4: Two pages on one URL fail the build

**NOTE**: Nothing compares `output_url` values. Content pages get URLs in `generate_all_urls`; taxonomy and listing pages are generated afterward in `_filter_and_validate` in src/bartleby/build.py. Steps 1 to 3 of this section removed the collisions Bartleby itself caused, so what this check finds is the author's.

```text
1. RED: Write the tests first:
   - Modify tests/test_build.py:
     - Test that two pages with front matter `url: /same/` fail the build with one page error that names both source paths and hints at setting `slug` or `url` on one of them
     - Test that three pages on one URL give one error naming all three
     - Test that a static page at `content/tags/index.md` colliding with the generated `/tags/` taxonomy index is reported, with the generated page named as generated
     - Test that paginated listing pages, scoped and global term pages, and `404.html` raise no false collision on the `--blog` scaffold and the docs site
     - Test that a draft that collides is ignored in a normal build and reported under `--include-drafts`
   - Modify tests/test_cli.py:
     - Test that `bartleby validate` reports the collision as an `E002` error naming both files

2. Document the behavior:
   - Update docs/content/concepts/urls.md and docs/content/reference/pages/errors.md

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/build.py: after every page (content and generated) has its URL and before any body renders, group pages by `output_url` and raise a `BuildError` with one `PageError` per shared URL
   - Modify src/bartleby/cli.py: `validate` reports the same collisions; share the grouping function, do not copy it

4. RED: Add integration tests:
   - Test that the previous output directory is untouched after the failed build

5. GREEN: Wire up integration minimally

6. REFACTOR: none

7. Update documentation: CHANGELOG.md Unreleased, Fixed; add the error to the table test in tests/test_errors.py

8. Verify meaningful test coverage and run `just check`
```

## Section 7: Watch List and Final Gate

**Tools:**
- Skills: python:python
- MCPs: none
- Linters: uv run ruff check src/ tests/, uv run mypy src/ tests/

**Batch:** closeout

### Step 1: `serve` watches `authors_file` and the site's icon pack directories

**NOTE**: `WATCHED_PATHS` and `_CONFIG_FILES` in src/bartleby/server.py name `.authors.yml` literally. `DevServer.watch_theme(config)` records in-project theme directories as prefixes and schedules an extra watch for one outside the project; `is_watched` and `classify_change` take those prefixes. `config._parse_markwright` rewrites a relative `markwright.icons.packs` directory to an absolute path.

```text
1. RED: Write the tests first:
   - Modify tests/test_server.py:
     - Test that with `authors_file: people.yml`, a change to `people.yml` is watched and classified as a config change, and a change to `.authors.yml` is not watched
     - Test that with the default, `.authors.yml` is still watched
     - Test that a site `markwright.icons.packs` directory inside the project is watched: an SVG change under it triggers one rebuild
     - Test that a pack directory outside the project gets its own scheduled watch and a change there triggers a rebuild, with the `change` event carrying the absolute path
     - Test that changing `authors_file` or the pack directory in `bartleby.yml` while serving moves the watch on the next rebuild
     - Test that the bundled pack directories are not watched

2. Document the behavior:
   - Update docs/content/reference/pages/cli.md, the `serve` watched-paths list

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/server.py: generalize `watch_theme` into one method that records every config-derived watch (theme layers, the authors file, the site's icon pack directories) and is called where `watch_theme` is called now; a file entry and a directory entry both fit the prefix form `is_watched` already reads
   - Remove `.authors.yml` from the constants once the config-derived entry covers it, and keep `classify_change` returning the same class for the authors file

4. RED: Add integration tests:
   - Run tests/test_docs_reference.py; if it pins the watched paths, update the docs it names

5. GREEN: Wire up integration minimally

6. REFACTOR: rename `watch_theme` only if its job changed enough that the name is false; update every caller in the same step

7. Update documentation: CHANGELOG.md Unreleased, Fixed; update the Dev Server paragraph in CLAUDE.md

8. Verify meaningful test coverage and run `just check`
```

### Step 2: Final gate for gap cleanup (task)

```text
1. Scope:
   - Artifact(s): the whole tree; docs/content/reference/pages/errors.md, docs/content/reference/pages/cli.md, CHANGELOG.md, CLAUDE.md, README.md
   - Desired end state: every `Planned (gap cleanup):` sentence in spec.md is true of the code, the gate is green, and the docs describe what was built

2. Tooling:
   - Skills: python:python
   - MCPs: none
   - External: `just check`, `bartleby lint`

3. Do the work:
   - Read every `Planned (gap cleanup):` sentence in spec.md (`grep -n "Planned (gap cleanup):" spec.md`) and, for each, name the test that proves it; write a missing test, and record any sentence the code does not meet as a deviation in .ai-sessions/notes.md
   - Run `grep -rn "Traceback" tests/ | wc -l` and confirm a test asserts the absence of a traceback for each user-mistake path in Section 3 Steps 1 to 3
   - Build the docs: `(cd docs && uv run bartleby build --strict)`, then `(cd docs && uv run bartleby lint)`, and fix any finding
   - Scaffold a plain site and a `--blog` site in the scratchpad, build each, and confirm: no `feed.xml` in the plain one, no warning in either, zero lint findings in both themes
   - Read CHANGELOG.md Unreleased and make the entries for this plan one coherent group, each under Added, Changed, or Fixed
   - Update CLAUDE.md where a paragraph describes behavior this plan changed (the CLI error boundary, the render path, navigation targets, the dev server watch list); keep it to how the code is built
   - Do not edit spec.md

4. Verify:
   - `just check` exits 0
   - `git status --short` shows no file outside the ones the steps name

5. Document:
   - .ai-sessions/notes.md: owner items for anything Mason must do by hand (watch the first CI run on the changed workflows)
```

## Implementation Guidelines

- **The spec is the contract.**
  Each step builds one or more `Planned (gap cleanup):` sentences; where a step and the sentence differ, the sentence wins and the executor records the difference as a deviation in `.ai-sessions/notes.md`.
- **Named errors, raised `from` the original.**
  A user's mistake becomes `ConfigError`, a page error, `ShortcodeError`, or `UsageError` with a hint built by `errors.format_error`.
  Never `raise X(str(e))` and never a bare `except`. `except Exception` is allowed in four places only: the new handler in `cli.main`, the hook dispatch guard in plugins.py, and the two that exist today (the cleanup-then-re-raise in `_cmd_new_site` and the rebuild guard in `DevServer.rebuild`).
- **The traceback is never hidden for a bug or a hook failure.**
  `plugin_error` and `internal_error` print the labeled line and then the full traceback on stderr in every mode.
- **Stdout stays parseable.**
  Under `--output json`, stdout holds exactly one JSON object per result (one per line for `serve`); everything else goes to stderr.
- **One builder per derived value.**
  No step adds a second render path, a second line finder, a second copy of a feed or URL condition, or a second list of accepted config keys.
  When two call sites need the same answer, they call one function.
- **No helper for one caller.**
  Extract a function only when a second caller exists or the step names it.
- **Read before you edit.**
  Each NOTE names the functions as they stood at `f5cc1bd`; read the function in full before changing it, and build against what the code does when it differs from the NOTE, recording a deviation.
- **Determinism holds.**
  Any new JSON field is sorted and carries no timestamp, and the four agent files stay byte-identical across builds.
- **Docs move with the code.**
  Each step updates the docs page it names and adds one CHANGELOG.md line under Unreleased; tests/test_docs_reference.py pins the reference pages to the code, so run it after a docs edit.
- **Prose that quotes a number is pinned.**
  A step that adds a module under `src/bartleby/` updates the module count in README.md, CLAUDE.md, and spec.md's quoted phrase through the test that pins it; prefer not adding a module.
- **Accessibility holds.**
  A template change keeps `bartleby lint` at zero findings on the docs and both scaffold shapes in both themes.
- **Run the gate in the foreground.**
  Run `just check` in the foreground and wait for it; start no background process and leave none running.
- **Fix rounds stay small.**
  A fix round changes what the finding names and adds no behavior nobody asked for.
- **TDD for Feature steps:** failing test first, minimal code, refactor; test Bartleby's logic, never argparse, Jinja, PyYAML, or markwright internals.
- **Task steps** carry literal Scope/Tooling/Do/Verify/Document instructions, and a Task step that touches Python writes its test first inside "Do the work".
- **The gate is `just check`** (ruff, mypy strict over src/ and tests/, pytest, e2e smoke).
  Hold every diff to it.
- **spec.md is fenced.**
  No step edits spec.md; the plan's archive fold-in removes the `Planned (gap cleanup):` prefixes after the plan converges.
- **Code style (CLAUDE.md):** ABOUTME headers, strict typing (`Any` only at the YAML boundary), single responsibility, validate at boundaries only, no impossible-scenario handling, evergreen names, preserve comments.
  Load the `python` skill before writing Python.
- **Writing hard rules** apply to docs, comments, commit messages, CHANGELOG, and error text: no em or en dashes, no banned words, straight quotes, one sentence per line in committed Markdown, Title Case headings.
- **Scope discipline.**
  No `Known gap:` fix outside this item, no `float` metadata type, no wider `--strict`, no version bump, no new dependency, and none of the Deferred items.
- **Git workflow (CLAUDE.md):** never commit to main; work on `v0.1.2`.
  Commit only when Mason asks or inside the `/goal` run he starts, with `git commit -S -F commit-msg.md` and no attribution trailer.
  `commit-msg.md` stays gitignored, never staged.

## Success Metrics

The plan is done when every `Planned (gap cleanup):` sentence in spec.md is true of the code:

1. The plain scaffold ships no empty feed, `new post` accepts any title, the `--strict` text is true, every usage flag is documented under a pin, both scaffold shapes lint clean under both themes, and CI runs `just check` (Section 1).
2. An unknown config key at any depth, a mkdocs-shape or unimportable extension, an unknown `url_format` placeholder, and a missing `nav` target are config errors with hints; an external `nav` URL is a link; float and mapping metadata are kept (Section 2).
3. No user mistake prints a traceback; a hook failure is `plugin_error` and a bug is `internal_error`, each with its labeled line, its full traceback on stderr, and a JSON object under `--output json`; every labeled error carries a fix hint under a test (Section 3).
4. `render` and `validate` produce and check the body the build embeds, fire the same hooks as `lint`, and `cli.py` builds no Markdown renderer; `validate` reports real lines, `E005` for a render failure, and markwright diagnostics as warnings (Section 4).
5. Under `--output json`, an argparse error, a failed build, a successful build's warnings, the agent commands' errors, and `serve` all print JSON; the agent files honor the `ai` switches (Section 5).
6. A bundle's `index.md` has its own URL, the listing intro is built once, terms that share a slug merge, and two pages on one URL fail the build (Section 6).
7. `serve` watches `authors_file` and the site's icon pack directories, `just check` is green, the docs build strictly and lint at zero findings, and CHANGELOG.md and CLAUDE.md describe the result (Section 7).
