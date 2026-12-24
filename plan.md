# Bartleby Plan: Reference Features

**Upcoming item:** reference features

This plan builds the `reference features` item from spec.md's Roadmap: every sentence in `## Goals` that starts `Planned (reference features):`.
That is the rest of the mkdocs-material reference set in both bundled themes, the `bartleby new page` command with a scaffold that leads with it, and the move to markwright 0.5.0.
Everything else in Goals is built and out of scope.

markwright owns the authoring syntax and the HTML contract for each feature; Bartleby owns the CSS, the scripts, and the bundled assets.
Sections 1 and 2 need nothing from the newer markwright and run first.
Section 3 bumps to markwright 0.5.0 and wires its contracts; the release is on PyPI, so nothing waits on another repo.
Section 4 builds the tour and the per-feature docs over the finished set and runs the acceptance gate.

## Starting Point

Verified against the tree at commit `c4c4ed2`.

1. **The per-page asset mechanism exists.**
   `_ASSET_USAGE_DETECTORS` in src/bartleby/build.py maps a flag name to a predicate over a page's rendered body, and `themes/base/templates/base.html` gates each bundled asset on its flag.
   Four flags are built: `uses_math` (KaTeX), `uses_tables` (tablesort), `uses_tooltips` (tooltips.js), and `uses_code_lines` (code_lines.js).
   A step that bundles a script adds one flag there and never a second HTML scan.
2. **Tooltips and code line selection are built.**
   `themes/base/static/js/tooltips.js` owns a shared `role="tooltip"` element and its positioning code.
   A numbered code block is a plain `pre > code` with one line link per line, and `code_lines.js` selects lines from the URL hash.
3. **Search is a header text field, and scrivener's accent is forest green** with environment names as edge tabs; both are built.
4. **No `bartleby new page`.**
   `cli.py` has `new site` and `new post --type` only.
5. **The attribute-list tour example is invisible.**
   The tour's `attr_list` demo renders `<p class="tour-note" id="tour-note">` with no visible styling.
6. **Tabs do not link, and images have no alignment or figure styling.**
   `pymdownx.tabbed` (alternate style) renders tab sets; nothing syncs two sets that share a label.
7. **Fifteen Octicons ship; no Lucide pack ships.**
   `themes/base/icons/` also holds small `material`, `fontawesome-brands`, and `simple` subsets, which stay as they are.
   `_PACK_PREFIXES` has no `lucide` entry, and there is no inline icon shortcode and no `.mw-icon` styling.
8. **Bartleby locks markwright 0.3.0 and loads eight extensions.**
   The pyproject.toml floors are `markwright>=0.3.0` and `markdown>=3.4`.
   markwright 0.5.0 needs `markdown>=3.11.1` and selects fifteen extensions.
9. **Bartleby walks fences itself to report a disallowed environment,** through the private `markwright._fences.find_fenced_blocks`.
   markwright 0.5.0 reports that problem and six others on `md.markwright_diagnostics` and as `RenderWarning`.
10. **Buttons and card grids are styled only through the class names `md-button` and `grid cards`.**
    Those class names stay supported beside the markwright contracts (spec.md, decision D-0011); no step removes them.

## Design Decisions Carried From the Spec

- **The split is fixed:** markwright owns syntax and the HTML contract; Bartleby owns CSS, scripts, and bundled assets.
  No step changes markwright or reimplements its syntax.
- **No request to an external host, ever.**
  Mermaid joins KaTeX and tablesort as a vendored asset in `base`, credited in ACKNOWLEDGMENTS.md, loaded only on a page that uses it.
  A test proves no page references an external host.
- **Icon shortcode packs are Octicons and Lucide only.**
  Full sets and shortcode prefixes for Material Design Icons, FontAwesome, and Simple Icons are Deferred.
- **Both shortcode packs ship whole.**
  `base` vendors the full Octicons and Lucide sets, about 3,300 small SVG files (788 Octicons and 2,537 Lucide at the versions checked on 2026-12-24) in the wheel and in an ejected theme; Section 3 Step 3 records the size change for Mason.
- **The accessibility bar holds throughout.**
  Every addition passes the axe-core audit, the contrast pins, and `bartleby lint` at zero findings on the tour and the docs.
- **markwright is consumed, not changed.**
  Bartleby stays on markwright's option defaults except `warn`, which it already defaults on, and `icons.packs`, the one option a host has to supply.
- **markwright's diagnostics are the one report.**
  Section 3 Step 2 turns each `Diagnostic` into a labeled build warning with a file, a line, and a fix, and deletes Bartleby's own fence walk with its private markwright import.
- **`[tab NAME]` sets are styled with the rest.**
  They emit the `pymdownx.tabbed` classes, so the existing tab rules and the linked-tabs script should cover them, and Section 3 Step 4 confirms it.

## Spec Fences Honored

- **Invariants (spec.md):** no step adds a CDN request, a Node requirement for users, a mkdocs-material alias key, a `pymdownx` import, a colored left rule, or a change to a markwright default.
  Section 3 Step 1 raises the `markwright` and `markdown` floors; that dependency change is the item's stated scope.
- **Non-goals (spec.md):** no step touches build speed, parallel or incremental builds, dynamic or CMS features, hosting, or a plugin or theme registry.
- **Deferred (spec.md Roadmap):** no step fixes a `Known gap:` that this item's Planned sentences do not cover (those wait under `gap cleanup`), bundles a full Material Design Icons, FontAwesome, or Simple Icons set, or implements `migrate mkdocs`, a fourth theme, fountain-py, multi-site linking, environment-variable config, or the skill generation rework.
- **Version:** Bartleby stays on 0.1.x; no step bumps the version.

## Current Status

Legend: [ ] not started, [~] in progress, [x] complete.

- [ ] Section 1: Linked content tabs and image alignment (1 step)
- [ ] Section 2: The new-page command and the CLI-first scaffold (2 steps)
- [ ] Section 3: Consume markwright 0.5.0 (5 steps)
- [ ] Section 4: The feature tour, the per-feature docs, and the acceptance gate (4 steps)

---

## Section 1: Linked content tabs and image alignment

**Tools:**
- Skills: frontend-design:frontend-design, python:python
- MCPs: none
- Linters: uv run ruff check --output-format=json src/ tests/, uv run mypy src/ tests/

**Batch:** single

These features ride on markup the stock extensions already emit (tabbed blocks, images with attribute lists), so the work is theme JS and CSS.
Verification is build-and-grep plus a browser, since the gate has no JS unit runner; the Python change (one usage flag) carries a test written first.

### Step 1: Linked content tabs and image alignment and figures (task)

**NOTE**: Two stock-markup features.
Linked content tabs: mkdocs-material keeps same-labeled tabs in sync across a page.
`pymdownx.tabbed` (alternate style) emits `div.tabbed-set` with radio inputs and `label[for]` elements, and both themes already style it, so `base` ships the small script that links sets by label text.
The script selects by class and label text and never by an id prefix, so it also covers the `[tab NAME]` sets markwright emits with the same classes once Section 3 Step 1 turns `markwright.tabs` on; Section 3 Step 4 confirms it.
Image alignment and figures: `![shot](a.png){ align=left }` renders `<img align="left">` through `attr_list`, and `md_in_html` with `pymdownx.blocks.caption` gives a `figure` with a `figcaption`, so that half is CSS in both themes.

```text
1. Scope:
   - Artifact(s): src/bartleby/themes/base/static/js/linked_tabs.js and its conditional include in src/bartleby/themes/base/templates/base.html; a `uses_tabs` flag on the per-page usage-flag helper (`_ASSET_USAGE_DETECTORS` in src/bartleby/build.py) with tests in tests/test_asset_loading.py; image-alignment and `figure`/`figcaption` rules in both themes' tailwind.css; regenerated main.css; tests/test_theme_contrast.py (the caption text pin, if the caption color is not already pinned).
   - Desired end state: same-labeled content tabs switch together across a page and the choice holds until the reader leaves the page; an image with an alignment attribute floats and a captioned figure renders with its caption, in both themes and both color modes; tabs and figures stay accessible.

2. Tooling:
   - Skills: frontend-design:frontend-design (tab linking behavior and image and figure layout, both modes, phone width), python:python (the flag and its tests)
   - MCPs: none
   - External: `just theme-css`; `uv run bartleby build` on a scratch page with two tab sets that share a label, a left-aligned image, and a captioned figure; a browser and axe-core through Playwright.

3. Do the work:
   - Write the flag tests first in tests/test_asset_loading.py: `uses_tabs` is True for a page with a tabbed block and False for a page without one; base.html includes linked_tabs.js from the theme's own static path only when the flag is set.
   - Add `uses_tabs` to the per-page usage-flag helper (`_ASSET_USAGE_DETECTORS`) (true when the rendered HTML has `tabbed-set`) and the conditional include in base.html.
   - Add src/bartleby/themes/base/static/js/linked_tabs.js (ABOUTME header). On `change` of a radio input inside any `.tabbed-set`, read the text of its `label[for]` and check the input with the same label text in every other `.tabbed-set` on the page. Select by class and label text only. Keep the set the reader clicked where it is in the viewport when a set above it changes height. Use no storage; the choice holds within the page.
   - In both themes' tailwind.css: `img[align="left"]` and `img[align="right"]` float with a margin on the text side; the next heading clears the float; at phone width the float drops and the image is a centered block; `figure` centers its content and `figcaption` is muted text at AA. Run `just theme-css`.

4. Verify:
   - Build the scratch page in each theme; confirm linked tabs switch together by click and by arrow key, a set that lacks the label is left alone, the aligned image floats and drops the float at phone width, and the figure shows its caption, in both color modes; axe-core reports zero violations; `just check` passes.

5. Document:
   - CHANGELOG.md Unreleased: linked content tabs and image alignment and figures in both themes.
   - CLAUDE.md: name linked_tabs.js and `uses_tabs` beside the existing "Per-page asset loading" note.
```

---

## Section 2: The new-page command and the CLI-first scaffold

**Tools:**
- Skills: python:python, content-design:tutorial-writing, content-design:style-linting, frontend-design:frontend-design
- MCPs: none
- Linters: uv run ruff check --output-format=json src/ tests/, uv run mypy src/ tests/

**Batch:** single

The command is real logic (front matter, the `nav` append through the shared config writer), so Step 1 is a Feature step.
Step 2 is scaffold prose and content, a Task.

### Step 1: `bartleby new page <title> [--dir DIR]`

**NOTE**: Add a `new page` command that writes one Markdown page with front matter (at least `title`, from the argument) under `content/` (or `content/<DIR>/` when `--dir` is given) and appends its `nav` entry to `bartleby.yml` through the same comment-preserving writer `enable` uses (`config_edit`).
It is safe to run twice: a second run with the same title does not duplicate the `nav` entry and does not overwrite an edited page without saying so.
The slug comes from the title; the command reports the created file and the nav change through `output.py` so `--output json` stays stable.

```text
1. RED: Write new-page tests first:
   - In tests/test_cli.py (or a new tests/test_new_page.py):
     - Test that `new page "My Page"` on a tmp_path site writes content/my-page.md with front matter whose `title` is "My Page", and appends a `nav` entry pointing at its URL through config_edit, preserving a comment placed above `nav:`.
     - Test that `--dir guides` writes content/guides/my-page.md and the nav entry under the right path.
     - Test that running the same command twice does not duplicate the nav entry and does not clobber a page the user has since edited (it reports the page exists and leaves it alone, or errors without writing, per the chosen contract) and exits consistently.
     - Test that `--output json` carries the created path and the nav change as structured fields.
     - Test that a title that slugifies to an existing different page's slug is reported, not silently merged.

2. Document:
   - Handler docstring and one-sentence argparse help for `new page` and `--dir`; note the nav append and the idempotency contract.

3. GREEN: Write MINIMAL code to make tests pass:
   - cli.py: a `new page` subcommand that slugifies the title, writes the page via a template, and appends the nav entry via config_edit; output.py: a result dataclass with `to_text`/`to_dict` listing the created file and the nav change.

4. RED: Add integration test:
   - `new page` then `build`; assert the new page appears in the built nav and renders.

5. GREEN: Wire minimally.

6. REFACTOR: Reuse the `enable`/`config set` writer path; do not add a second YAML writer or a second nav-merge helper.

7. Update documentation: none here (Section 4 Step 2 documents `new page` in the CLI reference).

8. Verify the idempotency and the nav append both ways, and run `just check`.
```

### Step 2: The CLI-first scaffold home, quickstart, and a visible attribute-list example (task)

**NOTE**: The scaffold home page and the README quickstart should lead with `bartleby new page` as the way to add a page, since the current "Add a page" guidance does not show the CLI.
Edit `src/bartleby/scaffold/` (not `cli.py`).
Also fix the invisible attribute-list tour example: change it to one a reader can see (for example an attribute-list-styled note or button that the theme visibly styles), so the tour proves `attr_list` works.
Honor the writing hard rules in all scaffold prose.

```text
1. Scope:
   - Artifact(s): src/bartleby/scaffold/content/index.md (home leads with `bartleby new page`), src/bartleby/scaffold/README.md (quickstart leads with the command), and the attribute-list example in src/bartleby/scaffold/content/tour/index.md (make it visibly styled); src/bartleby/themes/*/tailwind.css only if the visible attr_list example needs a styled class (then safelist + regenerate main.css).
   - Desired end state: the home page and the quickstart show adding a page with `bartleby new page` first; the tour's attribute-list example renders something a reader can see is styled; `new site` then `build` is clean and lints clean.

2. Tooling:
   - Skills: content-design:tutorial-writing + content-design:style-linting (home and quickstart prose), frontend-design:frontend-design (the visible attr_list example reads well), python:python only if a scaffold helper changes
   - MCPs: none
   - External: `uv run bartleby new site`, `build`, `lint`.

3. Do the work:
   - Rewrite the home and quickstart to lead with `bartleby new page`; replace the invisible `tour-note` attribute-list example with a visibly styled one; add any needed class to both themes and recompile.

4. Verify:
   - `new site` then `build` exits 0 with no warnings; the tour's attribute-list example is visibly styled in both themes; `lint` is clean (zero findings, the accessibility bar); `just check` passes.

5. Document:
   - The scaffold home and README are the deliverable; CHANGELOG.md Unreleased: scaffold leads with `bartleby new page` and the attribute-list example is visible.
```

---

## Section 3: Consume markwright 0.5.0

**Tools:**
- Skills: python:python, frontend-design:frontend-design
- MCPs: none
- Linters: uv run ruff check --output-format=json src/ tests/, uv run mypy src/ tests/

**Batch:** single

markwright 0.5.0 is on PyPI, so this section waits on nothing.
Bartleby moves from 0.3.0 straight to 0.5.0.
The bump turns on seven extensions at once (`button`, `lightbox`, `mermaid`, `icons`, `grid`, `annotate`, `tabs`), because Bartleby loads whatever `selected_extensions` returns, and 0.5.0 reports render problems in-process on `md.markwright_diagnostics`.
No step here changes markwright.
The hooks these steps name were read from markwright's docs at 0.5.0 (`docs/extensions/*.md`, `docs/config.md`, `docs/material-mapping.md`, and `CHANGELOG.md` in the local checkout at `~/Code/MasonEgger/markwright/`, which is read only).
Where a hook in this plan and the installed release disagree, the release wins and the executor records the difference as a deviation in `.ai-sessions/notes.md`.
Steps 2 and 3 add Python logic (diagnostic reporting, pack resolution), so they are Feature steps; Steps 1, 4, and 5 are Task steps.

### Step 1: Bump to markwright 0.5.0 and pin its HTML contracts (task)

**NOTE**: Raise `markwright` from `>=0.3.0` to `>=0.5.0` and `markdown` from `>=3.4` to `>=3.11.1`, which is markwright 0.5.0's floor (the lock holds markdown 3.10.2 today).
With no `enable` list, `selected_extensions` returns fifteen names at 0.5.0 and Bartleby loads all of them, so the bump changes rendered output before any theme work.
Seven extensions come on, and 0.5.0 changed some output the first eight already produced: an embed beside text becomes its own block (a tight list item may render loose), a fence with directives under a tight list item keeps the list, a fence inside a block quote is read as code, directives inside a raw HTML block render, and a fence with an unlisted `[environment NAME]` gains an `mw-fence` marker.
This step makes the bump, moves the pin that names eight extensions, pins each contract Bartleby will style or script, and leaves the gate green.
Two things are expected to stay rough until later steps: a `:pack-name:` shortcode stays text until Section 3 Step 3 supplies `packs`, and a disallowed environment is reported twice until Section 3 Step 2 lands.

```text
1. Scope:
   - Artifact(s): pyproject.toml (`markwright>=0.5.0`, `markdown>=3.11.1`) and uv.lock; tests/test_markdown_pipeline.py (`_MARKWRIGHT_EXTENSIONS` becomes the fifteen names); a new tests/test_markwright_contracts.py; docs/content/reference/pages/markdown-extensions.md and docs/content/guides/posts/configure-markwright.md (the default extension list); any file under src/bartleby/scaffold/ or docs/content/ whose rendering the 0.5.0 output changes broke.
   - Desired end state: the lock holds markwright 0.5.0 or later; Bartleby loads the fifteen default extensions; one test per contract pins the hook Bartleby styles, rendered through Bartleby's own pipeline; the plain scaffold, the `--blog` scaffold, and the docs build with no new warning and lint at zero findings; `just check` passes.

2. Tooling:
   - Skills: python:python (dependency management and the contract tests)
   - MCPs: none
   - External: the "HTML Contract" section of button.md, lightbox.md, mermaid.md, icons.md, grid.md, annotate.md, and tabs.md under ~/Code/MasonEgger/markwright/docs/extensions/, and the 0.4.0 and 0.5.0 entries of ~/Code/MasonEgger/markwright/CHANGELOG.md (read only; never edit that repo); `uv lock`; `uv run bartleby new site`, `build`, and `lint` in the scratchpad.

3. Do the work:
   - Before the bump, build the plain scaffold and the `--blog` scaffold in the scratchpad and the docs (`cd docs && uv run bartleby build`), and copy the three output trees aside for comparison.
   - Edit pyproject.toml to `markwright>=0.5.0` and `markdown>=3.11.1`; run `uv lock` and `uv sync`; confirm `uv run python -c "import importlib.metadata as m; print(m.version('markwright'), m.version('markdown'))"` prints 0.5.0 or later and 3.11.1 or later.
   - In tests/test_markdown_pipeline.py, extend `_MARKWRIGHT_EXTENSIONS` with `button`, `lightbox`, `mermaid`, `icons`, `grid`, `annotate`, and `tabs`.
   - Write tests/test_markwright_contracts.py (ABOUTME header). Each test renders a small source through `create_markdown_renderer(config)` and `render_markdown` and asserts only the hook Bartleby styles or scripts:
     - `[button primary /start/ Get started]` on its own line gives an `a` with the classes `mw-button mw-button-primary` and that href; without `primary` the class is `mw-button` alone.
     - `[lightbox shot.png A screenshot]` gives `a.mw-lightbox` whose href is the image URL, wrapping an `img` with that `src` and the alt text.
     - a column-0 fence whose info string is `mermaid`, with blank lines around it, gives `<pre class="mermaid">` with no `<code>` inside and the diagram text HTML-escaped (this also proves markwright.mermaid runs ahead of pymdownx.superfences in Bartleby's extension order).
     - `[grid cards]` before a list puts `mw-grid mw-grid-cards` on the list; a paired `[grid 3]` ... `[/grid]` holding a `[card]` ... `[/card]` gives a `div` with `mw-grid mw-grid-cols-3` that contains `div.mw-card`.
     - `[annotate]`, a paragraph containing `(1)`, and an ordered list give the paragraph `mw-annotated`, the list `class="mw-annotations"` with `data-mw-version="1"`, a list item whose id starts `mw-annotation-`, and an `a.mw-annotation` whose href is `#` plus that id.
     - `[annotate]` on a list wrapped in `<div markdown>` still annotates, which proves the bundled `md_in_html` path.
     - two consecutive `[tab NAME]` ... `[/tab]` blocks give one `div` with `tabbed-set tabbed-alternate mw-tabs`, radio inputs whose ids start `mw-tab-`, `div.tabbed-labels` with one `label[for]` per tab, and `div.tabbed-content` with one `div.tabbed-block` per tab.
     - a config whose `markwright` section is `{"icons": {"packs": {"demo": <a tmp_path directory holding check.svg>}}}` turns `:demo-check:` into `span.mw-icon` with `aria-hidden="true"` holding the file's `<svg>`.
   - Rebuild the three sites and diff the HTML against the pre-bump trees (`diff -r`). For each difference decide whether the 0.5.0 output is right (leave it) or the source relied on the old behavior (fix the source file under src/bartleby/scaffold/ or docs/content/). Record every difference whose disposition departs from this plan as a deviation in `.ai-sessions/notes.md`, and list the rest in the step report.
   - Update the default extension list in docs/content/reference/pages/markdown-extensions.md and docs/content/guides/posts/configure-markwright.md to the fifteen names, one line each on what the extension does (the per-feature pages come in Section 4 Step 2).
   - Write no new import from `markwright._fences` or any other private markwright module.

4. Verify:
   - `just check` passes; `uv run bartleby build` on the plain scaffold, the `--blog` scaffold, and docs/ exits 0 with no warning the pre-bump build did not print; `uv run bartleby lint` on each reports zero findings; `grep -A1 'name = "markwright"' uv.lock` shows 0.5.0 or later.

5. Document:
   - CHANGELOG.md Unreleased: markwright 0.5.0 and markdown 3.11.1 are the new floors; seven more markwright extensions are on by default (name them); each output change from the diff that a site author could notice.
   - CLAUDE.md: the default markwright extension set is fifteen at 0.5.0, and tests/test_markwright_contracts.py pins the hooks the themes style.
```

### Step 2: markwright render diagnostics as labeled build warnings

**NOTE**: At 0.5.0 the `fence`, `grid`, `tabs`, and `annotate` post stages append one frozen `Diagnostic` (`extension`, `line`, `directive`, `reason`, `message`) to `md.markwright_diagnostics` for each problem and emit one `RenderWarning`, a `UserWarning` subclass that carries `.diagnostic`.
Both names are exported from the `markwright` package root.
The list is empty at the start of each non-blank `convert()` and after `md.reset()`.
The reason vocabulary is `unclosed`, `stray-closer`, `card-outside-grid`, `disallowed-environment`, `malformed-marker`, `no-target`, and `unmatched-marker` (markwright `docs/config.md`, "Diagnostics").
Today Bartleby reports only the disallowed environment, through its own fence walk in `markdown_pipeline.disallowed_environments`, which imports the private `markwright._fences.find_fenced_blocks`.
After Section 3 Step 1 that problem is reported twice and every grid, tabs, and annotate problem surfaces as a raw Python warning.
This step makes markwright's diagnostics the one report: `render_markdown` returns them and silences `RenderWarning`, and `build._render_page_bodies` logs each as one `errors.format_error` line with the file, the line, and a fix.
Because `lint` and `export --include-html` render through `build.render_content`, they print the same lines with no second code path.
A diagnostic stays a warning in every mode, `--strict` included, which is what the environment warning does today.
`markwright.warn: false` silences all of them.

```text
1. RED: Write diagnostic-reporting tests first:
   - In tests/test_markdown_pipeline.py:
     - Test that `render_markdown` on a source with an unclosed `[tab One]` returns a `RenderedContent` whose `diagnostics` holds one entry with `extension == "tabs"` and `reason == "unclosed"`, and that no `RenderWarning` escapes (run it under `warnings.catch_warnings()` with `simplefilter("error")`).
     - Test that rendering a clean source with the same renderer straight after a failing one returns an empty `diagnostics` list, and so does rendering a blank source (the build reuses one renderer for every page).
     - Test that the diagnostic text table has a message and a fix hint for each of the seven documented reasons, and that an unlisted reason still produces a line that names the directive and points at the markwright docs.
     - Remove the tests of `fence_environment_limits` and `disallowed_environments`; this step deletes both functions.
   - In tests/test_build.py:
     - Test that a page with 4 lines of front matter and an unclosed `[tab One]` on body line 3 logs exactly one warning that starts with the page's source path and line 7, names `[tab]`, and ends with a `(fix: ...)` hint.
     - Test that a `[grid]` line with no list after it and no `[/grid]` (markwright reports reason `no-target` with `line` and `directive` both `None`) logs exactly one warning that starts with the page's source path, carries no line number, and ends with a `(fix: ...)` hint.
     - Test that a page with `[environment zed]` in a fence, built with `markwright: {fence: {allowed_environments: [a]}}`, logs exactly one warning (not two) that names `zed` and tells the author to add it to `markwright.fence.allowed_environments` or set `markwright.warn` to false.
     - Test that the same site with `markwright: {warn: false}` logs no diagnostic warning and still builds.
     - Test that when a plugin's `on_page_read_source` replaces the page source, or shortcode expansion changes the body's line count, the warning names the file without a line number.
     - Test that the build exits 0 with a diagnostic present, with and without `--strict`.
   - Do not test markwright's detection of each problem; test Bartleby's collection, labeling, line mapping, and the `warn` switch.

2. Document:
   - Docstrings: `RenderedContent.diagnostics`, the diagnostic text table, and the line-mapping rule (the diagnostic's line plus the front-matter offset, only when the rendered source has the same line count as `page.raw_content`).
   - docs/content/reference/pages/errors.md: one row or paragraph per reason with the warning as printed and its fix; say that `markwright.warn: false` silences them.

3. GREEN: Write MINIMAL code to make tests pass:
   - src/bartleby/markdown_pipeline.py: import `Diagnostic` and `RenderWarning` from `markwright`; add `diagnostics: list[Diagnostic]` to `RenderedContent`; in `render_markdown`, run `convert` inside `warnings.catch_warnings()` with `RenderWarning` ignored and copy the renderer's `markwright_diagnostics` into the result (an absent attribute, when every diagnostic-reporting extension is disabled, is an empty list; read it without letting `Any` leak under mypy strict).
   - src/bartleby/markdown_pipeline.py: add one table keyed by `Diagnostic.reason` that gives Bartleby's message and fix hint. Compose the message from `diagnostic.directive` and the reason, not from `diagnostic.message`, because markwright's message quotes a body-relative line. A `no-target` diagnostic carries `directive=None` and `line=None` as its normal shape (an unclosed `[grid]` or an `[annotate]` with no list after it reads as the list form), so the table composes a message and a source label without either when they are absent. Hints: `unclosed` says to add the matching closer on its own line; `stray-closer` says to remove it or add the opener; `card-outside-grid` says to put the `[card]` inside a `[grid]` ... `[/grid]` block; `disallowed-environment` says to add the name to `markwright.fence.allowed_environments` or set `markwright.warn` to false; `no-target` says to put the directive directly before the block it applies to; `unmatched-marker` and `malformed-marker` say to fix the `(N)` marker or the numbered list item it points at, in the words markwright's docs use for those two reasons.
   - src/bartleby/build.py `_render_page_bodies`: after `render_markdown`, when the resolved markwright config has `warn` on, log one `_LOGGER.warning(format_error(...))` per diagnostic with `source` set to the page's source path plus `:<line>` when the line maps, and the hint from the table.

4. RED: Add integration tests:
   - In tests/test_linting.py or tests/test_export.py: `bartleby lint` and `export --include-html` on a site with one unclosed `[tab]` each print the same single warning the build prints.
   - In tests/test_scaffold.py (or tests/test_first_run_output.py): building the plain scaffold and the `--blog` scaffold logs no markwright diagnostic.

5. GREEN: Wire into build.py minimally; remove the `fence_environment_limits` call and the per-page `disallowed_environments` loop from `_render_page_bodies`.

6. REFACTOR:
   - Delete `fence_environment_limits` and `disallowed_environments` from src/bartleby/markdown_pipeline.py with the imports only they used (`markwright._fences.find_fenced_blocks`, `ENVIRONMENT_RE`, `LABEL_RE`, `SECONDARY_LABEL_RE`, `read_options`); `grep -rn "markwright\._" src/ tests/` must print nothing.
   - The front-matter offset already exists as `_front_matter_lines` in src/bartleby/linting_a11y.py. Move it to src/bartleby/content.py as a public function and import it from both callers; do not write a second copy.

7. Update documentation: CHANGELOG.md Unreleased (grid, tabs, and annotation problems are reported as build warnings with a file, a line, and a fix; the environment warning now comes from markwright's diagnostics). Rewrite the "Fence environment warning" bullet in CLAUDE.md to describe the diagnostics path and that Bartleby imports only public markwright names.

8. Verify the report both ways (a problem page warns once, a clean page and `warn: false` are silent), confirm `grep -rn "markwright\._" src/ tests/` is empty, and run `just check`.
```

### Step 3: Icon shortcodes over the Octicons and Lucide packs

**NOTE**: `markwright.icons` turns `:PACK-NAME:` into `<span aria-hidden="true" class="mw-icon"><svg ...></svg></span>` and does nothing until its `packs` option maps a prefix to one directory of SVG files.
markwright ships no icons, so Bartleby, as the host, supplies `packs` for `octicons` and `lucide`.
One prefix maps to one directory, while Bartleby's `icons_dirs()` is a leaf-first chain, so the rule is: each pack resolves to the root-most chain directory that holds `icons/<pack>/`, which is the bundled `base` pack for every bundled theme.
A child theme's single-glyph override (`icons/octicons/alert-16.svg`) keeps working for template and admonition icons through `icons.get_icon_path` and does not shadow the whole pack for shortcodes.
A site that sets `markwright.icons.packs` itself keeps its entries, merged over the two defaults (the site's keys win), and a relative directory there resolves against the directory that holds `bartleby.yml`, not the working directory.
`theme.icon_packs.<pack>: false` drops that pack from the shortcode defaults, the same switch that already hides it from `get_icon_path`.
`base` holds 15 Octicons and no Lucide pack today; this step vendors the full Octicons set (MIT, GitHub) and the full Lucide set (ISC) so any name resolves.
Octicon file names carry the size, so the shortcodes are `:octicons-alert-16:` and `:lucide-check:`, the same spelling mkdocs-material uses.
`attr_list` already attaches classes to the span (`:lucide-check:{ .lg }` renders `class="mw-icon lg"`), and that is how the size classes are applied.
Octicons carry no `fill` attribute and Lucide draws with `stroke="currentColor"` and `fill="none"`, so the color rule must fill only an `svg` that has no `fill` attribute.
Do not add Material Design Icons, FontAwesome, or Simple Icons files or shortcode prefixes (Deferred); the few files already under `base/icons/material`, `fontawesome-brands`, and `simple` stay as they are.
Vendoring about 3,300 files into `base` changes the `Ejected theme 'scrivener' (N files)` line that tests/test_docs_reference.py pins.

```text
1. RED: Write pack-resolution and shortcode tests first:
   - In tests/test_icons.py:
     - Test that the shortcode pack helper returns `octicons` and `lucide`, each mapped to its directory under the bundled base theme, for the default theme chain.
     - Test that with a child theme directory holding only `icons/octicons/alert-16.svg` ahead of base in the chain, `octicons` still maps to the base directory, and `get_icon_path("octicons-alert-16", ...)` still returns the child's file.
     - Test that `{"lucide": False}` in the pack flags drops `lucide` from the mapping and keeps `octicons`.
     - Test that a chain with no `icons/lucide/` directory anywhere leaves `lucide` out of the mapping (markwright raises on a directory that does not exist).
     - Extend `test_each_pack_vendors_multiple_icons` to cover `lucide`.
   - In tests/test_markdown_pipeline.py:
     - Test that with no `markwright:` section, `:octicons-alert-16:` and `:lucide-check:` each render as `span.mw-icon` holding an `<svg>`, and `:lucide-no-such-icon:` stays text.
     - Test that `:smile:` on the same line still renders as the emoji character.
     - Test that `:lucide-check:{ .lg }` renders `class="mw-icon lg"`.
     - Test that a site section `{"icons": {"packs": {"brand": <tmp dir>}}}` adds `brand` and keeps both defaults, and that a site `lucide` entry replaces the default directory.
     - Test that `{"disable": ["icons"]}` leaves the shortcodes as text and renders without error.
   - In tests/test_markwright_config.py:
     - Test that a relative `markwright.icons.packs` directory resolves against the config file's directory when the process runs from another working directory (`monkeypatch.chdir`).
     - Test that a pack directory that does not exist is a `ConfigError` under the `markwright` key path with a fix hint.
   - In tests/test_linting_a11y.py:
     - Test that a link whose only content is an icon shortcode is reported by `link-empty`, since the icon is `aria-hidden`.

2. Document:
   - Docstrings on the pack helper (the root-most rule and why) and on the `packs` merge in the renderer factory.
   - ACKNOWLEDGMENTS.md: Octicons (MIT, GitHub, the vendored version) and Lucide (ISC, the vendored version, with the license text Lucide's LICENSE requires, including its notice for the icons derived from Feather); keep the existing Lucide sun entry. tests/test_acknowledgments.py walks every directory under base/icons and fails on one `_PACK_ENTRIES` does not list, so add `"lucide": ("Lucide", "ISC")` to `_PACK_ENTRIES` in that file. The test takes the first bullet whose first line holds `Lucide` and whose text holds `lucide`, and wants `ISC` on that bullet's second line; the existing Lucide sun bullet matches first, so keep ISC on its second line or place the pack bullet above it.

3. GREEN: Write MINIMAL code to make tests pass:
   - Vendor the packs with no build-time or run-time network use: download the `@primer/octicons` npm tarball at one pinned version and copy `build/svg/*.svg` into src/bartleby/themes/base/icons/octicons/; download the `lucide-static` npm tarball at one pinned version and copy `icons/*.svg` into src/bartleby/themes/base/icons/lucide/. Where an upstream Octicon differs from one of the 15 committed files, take upstream and confirm tests/test_accessibility.py still passes.
   - src/bartleby/icons.py: add `"lucide": ("lucide-", "lucide")` to `_PACK_PREFIXES`; add a public helper that takes the pack flags and a chain's `icons_dirs` and returns the shortcode packs (`octicons`, `lucide`) mapped to the root-most directory that holds each.
   - src/bartleby/markdown_pipeline.py `create_markdown_renderer`: when `markwright.icons` is selected, set its `packs` to the helper's result (built from `config.theme.icon_packs` over `DEFAULT_ICON_PACKS` and the `icons_dirs` argument) with the site's own `packs` merged over it.
   - src/bartleby/config.py `_parse_markwright`: take `config_dir` and rewrite each relative `icons.packs` directory to an absolute path under it before `markwright_config` validates the section.

4. RED: Add integration tests:
   - In tests/test_build.py: build a tmp_path site with one page that uses an Octicon and a Lucide shortcode, once per bundled theme (name material through `tests/theme_helpers.py::material_theme()`), and assert the built HTML holds two inline `svg` elements inside `span.mw-icon` and no `<img>` or off-site URL for them.
   - Assert a page with no shortcode renders byte for byte as it did before this step (the icons extension is a no-op there).

5. GREEN: Wire up minimally, then style the hook in both themes' tailwind.css: `.mw-icon` is an inline box sized in `em` that sits on the text baseline; `.mw-icon svg` fills its box; `.mw-icon svg:not([fill])` takes `fill: currentColor`; `.mw-icon.lg`, `.xl`, and `.xxl` step the size up; `.mw-icon.middle` centers it on the line. Add `mw-icon` and the four modifier classes to both safelist.txt files (no template references them) and run `just theme-css`.

6. REFACTOR: `_PACK_PREFIXES` in icons.py stays the one pack table; `get_icon_path`, the tree shaker, and the shortcode helper all read it, and markdown_pipeline.py holds no pack names of its own.

7. Update documentation:
   - docs/content/reference/pages/configuration.md: `theme.icon_packs` lists `lucide`, says which two packs have shortcodes, and shows a site adding its own pack under `markwright.icons.packs` with a project-relative directory.
   - The `Ejected theme 'scrivener' (N files)` line in docs/content/reference/pages/themes.md and docs/content/guides/posts/choose-and-customize-a-theme.md: update N to the real eject count.
   - CHANGELOG.md Unreleased: icon shortcodes for the full Octicons and Lucide sets, the size classes, and site-defined packs.
   - CLAUDE.md: the shortcode pack rule (root-most chain directory, `_PACK_PREFIXES` as the one table, project-relative site packs).

8. Verify meaningful coverage of the pack rule and the merge, then build a scratch page in each theme and check in a browser, both color modes, that an Octicon and a Lucide icon take the text color, sit on the baseline, and scale with `lg` and `xl`. Build the wheel before and after (`uv build`), record the size difference in the step report for Mason, and run `just check`.
```

### Step 4: Annotations, buttons, grids and cards, and `[tab NAME]` sets in both themes (task)

**NOTE**: Four markwright contracts that need theme CSS, and one that needs a script.
Buttons: `[button URL TEXT]` and `[button primary URL TEXT]` give `a.mw-button` and `a.mw-button.mw-button-primary`; no script.
Grids: `[grid]`, `[grid cards]`, and `[grid N]` (1 to 6) class the next list with `mw-grid`, `mw-grid-cards`, and `mw-grid-cols-N`; a paired `[grid ...]` ... `[/grid]` wraps blocks in `div.mw-grid`, and `[card]` ... `[/card]` inside it gives `div.mw-card`.
Tabs: consecutive `[tab NAME]` ... `[/tab]` blocks give `div.tabbed-set.tabbed-alternate.mw-tabs` with radio inputs (`id="mw-tab-S-T"`), `div.tabbed-labels > label[for]`, and `div.tabbed-content > div.tabbed-block`, the same classes `pymdownx.tabbed` emits, so the tab rules both themes already have (ten tabs deep) should apply as they are.
Annotations: `[annotate]` before a block and an ordered list after it give the block `mw-annotated`, the list `class="mw-annotations" data-mw-version="1"`, each item `id="mw-annotation-B-N"`, and each `(N)` an `a.mw-annotation` whose href targets its item.
With no script an annotation marker is a plain in-page link to its list item, which must stay true when JavaScript is off and in print.
Bartleby's `base` adds the reveal: the marker opens its item's content in a small popover beside it.
markwright's own docs site has a worked host example in `docs/javascripts/annotate.js` and `docs/stylesheets/extra.css`; read it for the behavior, write Bartleby's own script, and credit markwright in ACKNOWLEDGMENTS.md if any code is carried over.
Keep both themes free of colored left rules on cards.

```text
1. Scope:
   - Artifact(s): src/bartleby/themes/base/static/js/annotations.js and its conditional include in src/bartleby/themes/base/templates/base.html; a `uses_annotations` flag on the per-page usage-flag helper (`_ASSET_USAGE_DETECTORS` in src/bartleby/build.py) with tests in tests/test_asset_loading.py; button, grid, card, annotation, and popover rules in both themes' tailwind.css with every `mw-` class in both safelist.txt files; regenerated main.css; each theme's partials/code_copy.html (copied text leaves out annotation markers); tests/test_theme_contrast.py (button text and popover text pins); tests/test_crossrefs.py (a button to a `.md` page).
   - Desired end state: buttons look and focus like buttons; list grids, block grids, and cards lay out at desktop width and collapse to one column at phone width; `[tab NAME]` sets look and behave like the existing content tabs and link with them by label; an annotation marker opens its note by mouse, keyboard, and touch; all of it in both themes and both color modes with axe-core at zero violations.

2. Tooling:
   - Skills: frontend-design:frontend-design (button, grid, card, and popover design in both themes and modes, phone width), python:python (the flag and the tests)
   - MCPs: none
   - External: the "HTML Contract" and "Host CSS and Script" sections of button.md, grid.md, annotate.md, and tabs.md under ~/Code/MasonEgger/markwright/docs/extensions/, and docs/javascripts/annotate.js there (read only); `just theme-css`; `uv run bartleby build` on a scratch page; a browser and axe-core through Playwright.

3. Do the work:
   - Buttons: style `.mw-button` (bordered, the theme's text color) and `.mw-button-primary` (filled with the accent) in both themes' tailwind.css, with hover, a focus-visible ring at 3:1, and no underline; pin the primary button's text-on-accent pair and the plain button's text pair in tests/test_theme_contrast.py at AA.
   - Add a test to tests/test_crossrefs.py that `[button guide.md Read the guide]` has its href rewritten to the page's output URL and that a button to a missing `.md` file is reported as a broken cross-reference.
   - Grids: `.mw-grid` is a CSS grid with an auto-fit column minimum; `.mw-grid-cols-1` through `.mw-grid-cols-6` fix the column count at desktop width and collapse to one column at phone width; a list carrying `mw-grid` drops its bullets and indent. `.mw-card` and the items of a `.mw-grid-cards` list are cards: a border and the surface color, padding, and no colored left rule. List all six `mw-grid-cols-N` classes in both safelist.txt files.
   - Tabs: build a scratch page with a `[tab NAME]` set of three tabs beside a `pymdownx.tabbed` set that shares one label. Confirm the existing `.tabbed-set` rules style the `mw-tabs` set in both themes with no new rule (add one only for a difference you can see), that arrow keys move between tabs, and that linked_tabs.js from Section 1 Step 1 switches both sets together. Confirm the `uses_tabs` flag from Section 1 Step 1 is true for a page whose only tabs are an `mw-tabs` set, with a test in tests/test_asset_loading.py.
   - Annotations: add src/bartleby/themes/base/static/js/annotations.js (ABOUTME header). For each `a.mw-annotation`, find its `li` by the href, give the marker `aria-expanded` and `aria-controls`, and on click or Enter toggle a popover that shows that item's content beside the marker; Escape closes it and returns focus to the marker; a click outside closes it; hover or focus may preview it. Reuse the positioning code from tooltips.js by moving the shared function where both scripts can call it; do not write a second positioner. When the script runs, mark the page so CSS hides the `ol.mw-annotations` lists on screen; with JavaScript off and under `@media print` the lists stay visible and the markers stay plain links.
   - Style `a.mw-annotation` as a small round numbered marker with a 24 by 24 CSS pixel target and a visible focus ring, and the popover as a card (surface, border, shadow, text at AA in both color modes); keep the global `prefers-reduced-motion` rule; pin the popover text pair in tests/test_theme_contrast.py.
   - Add `uses_annotations` to the per-page usage-flag helper (`_ASSET_USAGE_DETECTORS`) (true when the rendered HTML has `mw-annotations`), test it both ways in tests/test_asset_loading.py, and include annotations.js from base.html only when it is set.
   - In each theme's partials/code_copy.html, copy the code text without the text of any `a.mw-annotation` inside the block, so `(1)!` markers in a code comment do not land on the clipboard.
   - Run `just theme-css`.

4. Verify:
   - Build the scratch page in each theme and check in a browser, both color modes, desktop and phone width: buttons, a list grid, a card grid, a three-column block grid, the two tab sets, an annotated paragraph, and an annotated code block. Annotations open by mouse, by keyboard, and by tap, and close on Escape; the Copy button leaves the marker out; with JavaScript disabled the markers jump to the visible list. axe-core reports zero violations; `uv run bartleby lint` on the scratch site reports zero findings; `just check` passes.

5. Document:
   - CHANGELOG.md Unreleased: buttons, grids and cards, `[tab NAME]` sets, and annotations are styled in both themes; annotations open in a popover.
   - CLAUDE.md: annotations.js, the `uses_annotations` flag, and the shared positioner.
   - ACKNOWLEDGMENTS.md: only if code was carried over from markwright's example.
```

### Step 5: The mermaid fence and the image lightbox (task)

**NOTE**: Two contracts that pair a markwright hook with a bundled script.
Mermaid: a closed fence at column 0 whose info string is exactly `mermaid`, with blank lines around it, becomes `<pre class="mermaid">` holding the escaped diagram text with no `<code>`; a mermaid fence inside a block quote stays a highlighted code block. A mermaid fence indented under a list item still becomes `pre.mermaid` inside the `li` (markwright's docs call that placement unsupported, but 0.5.0 renders it), so `uses_mermaid`, mermaid_init.js, and the `pre.mermaid` rules must hold for a diagram inside a list item as well as at column 0.
markwright loads nothing, so the host loads and starts Mermaid; markwright's own docs load it from a CDN, which Bartleby must not do.
Bartleby vendors Mermaid's self-contained browser build (`dist/mermaid.min.js`, MIT, about 2.7 MB) into `base`, extends the per-page usage-flag helper (`_ASSET_USAGE_DETECTORS` in src/bartleby/build.py) with `uses_mermaid`, and loads it only on a page with a diagram.
The Copy button already skips these blocks, because it selects `pre > code`; the code-line script, the environment tab, and the code-block chrome must skip them too.
Lightbox: `[lightbox URL]` or `[lightbox URL ALT TEXT]` on its own line becomes `<a class="mw-lightbox" href="URL"><img src="URL" alt="ALT" /></a>`, and the host script intercepts clicks on `a.mw-lightbox`.
With no script the link opens the image file, which is the fallback to keep.
A lightbox with no alt text is an image link with no accessible name, which `bartleby lint` should already report through `link-empty`.

```text
1. Scope:
   - Artifact(s): src/bartleby/themes/base/static/js/mermaid.min.js (vendored), its row in tests/test_acknowledgments.py, and src/bartleby/themes/base/static/js/mermaid_init.js; src/bartleby/themes/base/static/js/lightbox.js and src/bartleby/themes/base/templates/partials/lightbox.html (the `<dialog>` markup); `uses_mermaid` and `uses_lightbox` on the per-page usage-flag helper (`_ASSET_USAGE_DETECTORS`) and their conditional includes in src/bartleby/themes/base/templates/base.html; `pre.mermaid`, lightbox link, and dialog rules in both themes' tailwind.css + safelist.txt; regenerated main.css; ACKNOWLEDGMENTS.md (Mermaid, MIT, version); tests in tests/test_asset_loading.py and tests/test_linting_a11y.py; the `Ejected theme ... (N files)` docs line.
   - Desired end state: a `mermaid` fence renders as a diagram that follows the color mode, on pages that have one, and no page without a diagram loads Mermaid; an image written with `[lightbox ...]` opens in a dialog that keyboard users can open and close; both themes, both color modes; no request leaves the site.

2. Tooling:
   - Skills: frontend-design:frontend-design (the diagram block and the lightbox dialog in both themes and modes), python:python (the flags and their tests)
   - MCPs: none
   - External: mermaid.md and lightbox.md under ~/Code/MasonEgger/markwright/docs/extensions/ (read only); the `mermaid` npm tarball at one pinned version and its LICENSE; `just theme-css`; `uv run bartleby build` on a scratch page; a browser with the network panel open and axe-core through Playwright.

3. Do the work:
   - Vendor `dist/mermaid.min.js` from the `mermaid` npm tarball at one pinned version into src/bartleby/themes/base/static/js/. Use the single-file build, not the ESM build, which fetches chunks on demand. Record the version and the MIT license in ACKNOWLEDGMENTS.md, in a bullet that starts `**Mermaid`, names `mermaid.min.js`, and names MIT. tests/test_acknowledgments.py globs base for `**/*.min.js` and fails on a file its table does not know, so add `"mermaid.min.js": ("Mermaid", "MIT")` to `_LIBRARY_FOR_FILE` and `Mermaid` to `_REQUIRED_ENTRIES` in that file.
   - Add `uses_mermaid` to the per-page usage-flag helper (`_ASSET_USAGE_DETECTORS`) (true when the rendered HTML has `<pre class="mermaid">`) and `uses_lightbox` (true when it has `mw-lightbox`). In tests/test_asset_loading.py, test each flag both ways, that base.html includes mermaid.min.js and mermaid_init.js only when `uses_mermaid` is set and lightbox.js with the dialog partial only when `uses_lightbox` is set, and that none of the includes names an off-site host.
   - Add src/bartleby/themes/base/static/js/mermaid_init.js (ABOUTME header): keep each `pre.mermaid` block's source text, call `mermaid.initialize` with `startOnLoad: false`, `securityLevel: "strict"`, and the Mermaid theme that matches `document.documentElement.dataset.theme` (`dark` or `default`), then `mermaid.run()`. Watch `data-theme` on the root element and render again from the kept source when the reader switches color mode.
   - Style `pre.mermaid` in both themes' tailwind.css as a plain centered block: no code background, no monospace overflow box, no environment tab. Make the code-line script (code_lines.js) and the environment-tab rule skip `pre.mermaid`. With JavaScript off the diagram source stays readable as text.
   - Diagrams get their accessible name from `accTitle:` and `accDescr:` lines in the diagram source; use both in every diagram this plan writes (the scratch page here, the tour in Section 4 Step 1, the docs in Section 4 Step 2) and check the rendered `svg` with axe-core.
   - Add src/bartleby/themes/base/templates/partials/lightbox.html: one `<dialog class="lightbox" aria-label="Image viewer">` holding an `img` and a Close button with a visible label. Add src/bartleby/themes/base/static/js/lightbox.js (ABOUTME header): on a plain click of `a.mw-lightbox` (no modifier key, primary button) call `preventDefault`, copy the link's href and the inner image's alt into the dialog image, and `showModal()`. The native dialog gives Escape to close and returns focus to the link; a click on the backdrop and the Close button also close it. Enter on the focused link opens it, since the link is a link.
   - Style `a.mw-lightbox` (a zoom-in cursor and a focus-visible ring on the image), the dialog, its `::backdrop`, and the Close button in both themes and both color modes; the image fits the viewport; keep the global `prefers-reduced-motion` rule; add any class no template references to safelist.txt; run `just theme-css`.
   - In tests/test_linting_a11y.py, test that `[lightbox shot.png]` with no alt text is reported by `link-empty` and that `[lightbox shot.png A screenshot]` is not. If the first is not reported, stop and record it in `.ai-sessions/notes.md` for Mason; do not add a lint rule in this step.
   - Put a co-located image beside the scratch page and confirm `[lightbox shot.png ...]` resolves in the built site for both the link and the image.
   - Update the `Ejected theme ... (N files)` line in the two docs pages to the real count.

4. Verify:
   - Build the scratch site in each theme: the diagram page loads Mermaid and renders the diagram in both color modes and re-renders on a mode switch; a page with no diagram has no Mermaid include; the lightbox opens by click and by Enter, closes by Escape, the Close button, and the backdrop, and focus returns to the link; the browser's network panel shows no off-site request on either page; axe-core reports zero violations on both pages in both modes; `just check` passes.

5. Document:
   - CHANGELOG.md Unreleased: `mermaid` diagrams and an image lightbox, each bundled and loaded only on a page that uses it.
   - CLAUDE.md: the two flags, mermaid_init.js and the color-mode re-render, and the lightbox dialog partial in `base`.
```

---

## Section 4: The feature tour, the per-feature docs, and the acceptance gate

**Tools:**
- Skills: content-design:diataxis, content-design:tutorial-writing, content-design:style-linting, python:python, frontend-design:frontend-design
- MCPs: none
- Linters: uv run ruff check --output-format=json src/ tests/, uv run mypy src/ tests/

**Batch:** single

The complete reference set now renders, so the tour and the docs can show all fifteen features together and the acceptance gate can cover the whole item.
Steps 1, 2, and 4 are Task steps; Step 3 (the audit and the no-external-host proof) is a Feature step because its checks are real assertions a regression can break.

### Step 1: The feature tour shows every reference feature with a visible result (task)

**NOTE**: Rebuild the scaffold feature tour (`src/bartleby/scaffold/content/tour/index.md`) so every one of the fifteen mkdocs-material reference features (admonitions, annotations, buttons, code blocks, content tabs, data tables, diagrams, footnotes, formatting, grids, icons and emoji, images, lists, math, tooltips) has a tour section with its source beside a visible result.
The tour's sections today are Code Blocks, Text Formatting, Blocks and Layout, Standard Markdown Extras, Embeds, Images, and Not Shown Here.
The content tabs section shows both spellings, `=== "Name"` and `[tab NAME]`, with one shared label, so the linked-tabs script has something to do.
The attribute-list example from Section 2 Step 2 stays visible.
The tour directory is copied byte for byte (`_VERBATIM_STARTER_DIRS`), so edit the scaffold source.
Honor the writing hard rules.

```text
1. Scope:
   - Artifact(s): src/bartleby/scaffold/content/tour/index.md (one section per reference feature, source beside result) and any image it needs beside it; src/bartleby/scaffold/bartleby.yml only if the nav changes; tests/test_scaffold.py and tests/test_first_run_output.py where they pin tour content.
   - Desired end state: `new site` then `build` renders a tour where every reference feature shows a visible result in both themes: math typesets, a diagram renders, annotations open, icons show, tables sort, tooltips appear, tabs link, and a lightbox opens; the build prints no warning and `lint` reports zero findings.

2. Tooling:
   - Skills: content-design:tutorial-writing + content-design:style-linting (tour prose), frontend-design:frontend-design (the tour reads well in both themes)
   - MCPs: none
   - External: `uv run bartleby new site`, `build`, `lint`, `serve`; a browser in both themes and color modes.

3. Do the work:
   - For each of the fifteen features, add or rewrite a section in src/bartleby/scaffold/content/tour/index.md with the Markdown source in a fenced block and the rendered result directly after it. Use the markwright spellings pinned in tests/test_markwright_contracts.py: `[button ...]`, `[grid ...]`, `[card]`, `[annotate]`, `[tab NAME]`, `[lightbox ...]`, a `mermaid` fence, `:octicons-NAME-16:`, and `:lucide-NAME:`.
   - Read each built source listing and confirm it shows the Markdown as typed. If a directive or shortcode fires inside its own listing, use the escape markwright's docs give for that extension.
   - In the content tabs section, show one `=== "Name"` set and one `[tab NAME]` set that share a label.
   - Give the mermaid diagram `accTitle:` and `accDescr:` lines, give the lightbox image alt text, and use one Octicon and one Lucide icon with a size class.
   - Keep the Section 2 Step 2 attribute-list example. Update the "Not Shown Here" section so it lists only what the tour still leaves out.
   - Update any tour assertion in tests/test_scaffold.py and tests/test_first_run_output.py that the rewrite changes.

4. Verify:
   - `new site` then `build` exits 0 with no warning, a markwright diagnostic included; every feature shows a visible result in both themes and both color modes; `uv run bartleby lint` reports zero findings (the accessibility bar); `just check` passes; screenshots surfaced to Mason.

5. Document:
   - CHANGELOG.md Unreleased: the feature tour covers every mkdocs-material reference feature.
```

### Step 2: One docs reference page per feature (task)

**NOTE**: Add one docs page per reference feature under `docs/content/reference/pages/`, each with the authoring syntax, the emitted markup, and the theme hooks, in the Diataxis reference style the other reference pages use.
For the markwright features, the syntax and the markup come from markwright's docs at 0.5.0 and from tests/test_markwright_contracts.py; give the common forms and point to markwright's docs for the full grammar instead of copying it.
Update `docs/bartleby.yml` nav and the CLI reference for `bartleby new page`.
Honor the writing hard rules, and in docs pages write no bold-lead bullets and no `[Link](x): description` bullets.
A test ties the set of reference pages to the fifteen features so a missing page fails.

```text
1. Scope:
   - Artifact(s): fifteen pages under docs/content/reference/pages/ (one per feature); docs/content/reference/pages/cli.md (the `new page` command); docs/content/reference/pages/markdown-extensions.md (a link to each feature page); docs/bartleby.yml nav; tests/test_docs_reference.py (a reference page exists for each of the fifteen features).
   - Desired end state: a reader can look up any reference feature in the docs and see its syntax, markup, and theme hooks; the docs build and lint clean; the feature-coverage test passes.

2. Tooling:
   - Skills: content-design:diataxis (reference type), content-design:tutorial-writing, content-design:style-linting; python:python (the coverage test)
   - MCPs: none
   - External: `(cd docs && uv run bartleby build)` and `(cd docs && uv run bartleby lint)`; ~/Code/MasonEgger/markwright/docs/extensions/ (read only).

3. Do the work:
   - Add the coverage test to tests/test_docs_reference.py first: a fixed list of the fifteen feature slugs, and an assertion that each has a page under docs/content/reference/pages/ that the nav in docs/bartleby.yml reaches.
   - Write the fifteen pages. Each gives: what the feature is in one or two sentences, the authoring syntax with a live example, the emitted markup (the elements and classes a theme styles), which bundled asset loads and on which pages, and what an author must supply for accessibility (alt text on a lightbox image, `accTitle:` on a diagram, text beside an icon inside a link).
   - Document `bartleby new page <title> [--dir DIR]` in docs/content/reference/pages/cli.md, keeping the pinned tables in tests/test_docs_reference.py green.
   - Add the pages to the nav in docs/bartleby.yml and link each from docs/content/reference/pages/markdown-extensions.md.

4. Verify:
   - The docs build exits 0 with no warning and lint reports zero findings; the coverage test passes; every live example renders in the built docs site; `just check` passes.

5. Document:
   - These pages are the documentation; CHANGELOG.md Unreleased: a reference page per mkdocs-material feature.
```

### Step 3: The accessibility and no-CDN acceptance checks

**NOTE**: Prove the item's central claims with tests: every reference feature renders in both themes, no built page references an external host, and each bundled asset (KaTeX, tablesort, Mermaid, and the tooltip, code-line, linked-tab, annotation, and lightbox scripts) loads only on a page that uses it.
The accessibility bar holds: the tour and the docs pass axe-core with zero violations and `bartleby lint` at zero findings, and the contrast pins hold.
This is the honesty gate before the final gate.

```text
1. RED: Write acceptance tests first:
   - In tests/ (extend tests/test_accessibility.py, tests/test_asset_loading.py, and tests/test_docs_reference.py):
     - Test that the built tour contains the rendered hook for every one of the fifteen reference features in both themes (enumerate the features and assert each hook class or element is present, using the hooks pinned in tests/test_markwright_contracts.py for the markwright features).
     - Test that no built page in the scaffold or the docs references an external host (walk the built HTML and CSS for off-site `http(s)://` in script/link/img/url and assert none, allowing only documented author-content embeds).
     - Test that each usage flag from the per-page usage-flag helper (`_ASSET_USAGE_DETECTORS`) gates its asset: KaTeX, tablesort, Mermaid, and the tooltip, code-line, linked-tab, annotation, and lightbox scripts each appear on a page whose flag is set and on no other page.
     - Test that building the plain scaffold, the `--blog` scaffold, and the docs logs no warning, a markwright diagnostic included.
     - Test that `bartleby lint` reports zero findings on the tour in both scaffold shapes and on the docs.
   - axe-core is not a pytest test: the repo has no Playwright or axe-core dependency and this step adds none. Sub-step 8 runs the audit from the scratchpad.
     - Test that the contrast pins in tests/test_theme_contrast.py cover the scrivener accent and every text-on-color pair this plan added (button, tooltip, annotation popover, line numbers, selected line).

2. Document:
   - none beyond the tests.

3. GREEN: Fix any claim the tests expose as false (a feature that does not render in one theme, an asset that loads everywhere, an off-site reference, an axe-core or lint finding).

4. RED: Add an end-to-end test:
   - Scaffold, build, and assert the tour renders every feature, loads each asset only where used, references no external host, and lints clean.

5. GREEN: Wire minimally.

6. REFACTOR: Reuse the per-page usage flags (`_ASSET_USAGE_DETECTORS`) and the existing contrast harness; add no parallel scanner.

7. Update documentation: none.

8. Verify every claim of the item that a test can hold has a failing-if-broken test, and run `just check`. Then run the axe-core audit (Implementation Guidelines, "The axe-core audit runs outside the gate") over the scaffold tour, the scaffold home page with the search dialog open, and each of the fifteen docs feature pages, in both themes, both color modes, at 1280 and 390 wide. Fix every violation Bartleby owns, and record the counts per page in the step report for Mason.
```

### Step 4: Final gate for the reference features (task)

**NOTE**: The acceptance gate for the `reference features` item.
Bartleby stays on 0.1.x (no version bump).
Prove the reference-feature lines in spec.md's Success criteria from a clean environment and walk every line with evidence for Mason, who holds the governing bar.

```text
1. Scope:
   - Artifact(s): CHANGELOG.md (finalize the Unreleased entry for the cycle), README.md (feature list if it drifted); no version bump.
   - Desired end state: every reference-feature line in spec.md's Success criteria holds and is demonstrated; `just check` is green; a clean-install build reproduces the tour with every feature, no CDN request, and assets loaded only where used.

2. Tooling:
   - Skills: python:python
   - MCPs: none
   - External: `just check`; `uv build` and a clean-venv install of the built wheel; `bartleby new site`, `build`, and `serve` in the scratchpad; a browser for the tour in both themes and modes; the network panel to confirm no off-site request.

3. Do the work:
   - `just check` green.
   - Build the wheel, install it into a fresh venv, run `new site` then `build` and `serve`, and confirm every reference feature renders in both themes with no CDN request and the typesetter, diagram renderer, and table sorter load only where used.
   - Confirm the wheel bundles KaTeX, Mermaid, tablesort, and the full Octicons and Lucide packs, that the installed markwright is 0.5.0 or later, and record the wheel's size beside the size before this plan.
   - Walk every reference-feature line in spec.md's Success criteria with evidence per line.

4. Verify:
   - `just check` green AND the clean-env install reproduces the tour, the no-CDN property, and the per-page asset loading. Produce the success-criteria checklist with evidence for Mason.

5. Document:
   - Finalize CHANGELOG.md and README.md.
```

---

## Implementation Guidelines

- **The split is fixed.**
  markwright owns syntax and the HTML contract; Bartleby owns CSS, scripts, and bundled assets.
  No step changes markwright or reimplements its syntax; Section 3 names the hooks from markwright's docs at 0.5.0, and tests/test_markwright_contracts.py pins them.
- **Section 3 targets markwright 0.5.0.**
  Where this plan and the installed release differ, the release wins and the executor records the difference as a deviation in `.ai-sessions/notes.md`.
- **No external host.**
  Every bundled asset is vendored into `base`, credited in ACKNOWLEDGMENTS.md, and loaded only on a page that uses it, proven by a test in Section 4 Step 3.
- **Vendored files come from pinned npm tarballs.**
  Mermaid, Octicons, and Lucide are each taken from one pinned version.
  Unpack each tarball in its own empty scratchpad directory, copy only the files the step names, and record the name, version, and license in ACKNOWLEDGMENTS.md.
- **One asset-loading helper.**
  `_ASSET_USAGE_DETECTORS` in build.py is the single extension point; no step adds a parallel HTML scan.
  A usage flag reads only a page's own rendered body.
- **Bundled scripts** live in `src/bartleby/themes/base/static/js/`, start with the two-line ABOUTME comment, load from base.html only on a page whose usage flag is set, touch only classes and attributes they own, and throw nothing when their markup is absent.
- **One config writer.**
  `bartleby new page` appends `nav` through the same comment-preserving writer `enable` and `config set` use; no second YAML writer or nav-merge helper.
- **Accessibility.**
  Every visual addition passes axe-core at zero violations and the contrast pins, and the tour and docs lint at zero findings; a palette change updates the pins in the same step.
  State is never carried by color alone.
- **The axe-core audit runs outside the gate.**
  pyproject.toml has no Playwright or axe-core dependency and no step adds one.
  A step that names axe-core writes a script in the scratchpad and runs it with `uv run --with playwright python <script>`: serve the built site at its root (the themes link `/css/main.css` root-absolute), inject `axe.min.js` from the `axe-core` npm tarball at one pinned version with `page.add_script_tag`, run `axe.run()`, and print the violations per page, color mode, and width.
  Chromium builds are already under `~/.cache/ms-playwright`; run `playwright install chromium` if the installed Playwright wants another build.
  If the browser cannot run, say so in the step report and as an owner item in `.ai-sessions/notes.md`, and do not report the audit as passed.
- **Browser checks measure the largest realistic content.**
  A check of a sized box (a gutter, a popover, a grid) includes the widest and longest content the pipeline can emit, not only a small sample, and a dismiss or restore check drives the real dismissal and asserts the restored DOM.
- **Run the gate in the foreground.**
  Run `just check` and every browser script in the foreground and wait for it; start no background process and leave none running, and never wait with a loop that matches its own command line.
- **Fix rounds stay small.**
  A fix round changes what the finding names and adds no behavior nobody asked for; anything else goes in the report.
- **TDD for Feature steps:** failing test first, minimal code, refactor; test Bartleby's logic, never the framework, the internals of Mermaid, or markwright's parsing.
- **Task steps** carry literal Scope/Tooling/Do/Verify/Document instructions.
  A Task step that touches Python writes its test first inside "Do the work".
  Markup, CSS, and JS steps verify by building a site, grepping output, and a browser with axe-core, since the gate has no HTML or JS linter.
- **The gate is `just check`** (ruff, mypy strict over src/ and tests/, pytest, e2e smoke).
  Hold every diff to it.
- **Theme CSS** compiles with `just theme-css`; a component class in `tailwind.css` that no template references must be in the theme's `safelist.txt` or Tailwind purges it.
  Both themes keep the wash and add no colored left rule.
  Never hand-edit a compiled `main.css`.
- **Prose that quotes a number is pinned.**
  tests/test_docs_reference.py pins the module count in README.md, CLAUDE.md, and spec.md and the `Ejected theme ... (N files)` line in the docs; a step that adds a module under `src/bartleby/` or a file under a theme updates those lines in the same step.
- **spec.md is fenced.**
  No step edits spec.md; the plan's archive fold-in removes the `Planned (reference features):` prefixes after the plan converges.
- **Code style (CLAUDE.md):** ABOUTME headers, strict typing (`Any` only at the YAML boundary), single responsibility, validate at boundaries only, no impossible-scenario handling, evergreen names, preserve comments.
  Load the `python` skill before writing Python.
- **Writing hard rules** apply to docs, comments, commit messages, CHANGELOG, and scaffold prose: no em or en dashes, no banned words, straight quotes, one sentence per line in committed Markdown, Title Case headings.
- **Scope discipline.**
  No full Material Design Icons, FontAwesome, or Simple Icons sets; no migrate command, fourth theme, fountain, multi-site, env-var config, or skill generation rework; no `Known gap:` fix outside this item; no version bump.
- **Git workflow (CLAUDE.md):** never commit to main; work on `v0.1.2`.
  Commit only when Mason asks or inside the `/goal` run he starts, with `git commit -S -F commit-msg.md` and no attribution trailer.
  `commit-msg.md` stays gitignored, never staged.

## Success Metrics

The plan is done when every `Planned (reference features):` sentence in spec.md is true of the code:

1. Every mkdocs-material reference feature has a tour section with a visible result and a docs page (Section 4 Steps 1 and 2).
2. Every feature renders in both themes with no request to an external host (Sections 1 and 3, proven in Section 4 Step 3).
3. Each bundled script, the diagram renderer included, loads only where a page uses it (proven in Section 4 Step 3).
4. `bartleby new page` writes a page and appends its nav entry, and the scaffold leads with it (Section 2).
5. The accessibility bar holds: axe-core zero violations, contrast pins, and `bartleby lint` zero findings on the tour and the docs (Section 4 Step 3).
6. A markwright render problem reaches the author as one labeled build warning with a file, a line, and a fix, and Bartleby imports no private markwright module (Section 3 Step 2).
7. `just check` is green and a clean install reproduces the tour, the no-external-host property, and the per-page asset loading; Bartleby stays on 0.1.x (Section 4 Step 4).
