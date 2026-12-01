# Bartleby Goal 10 TODO: Every mkdocs-material Reference Feature in Both Themes

Mirrors plan.md. Check sub-steps as execute-plan completes them; a step is done when all its sub-steps are checked.

## Section 1: Scrivener accent, environment tabs, and the header search field

### Step 1: Scrivener's forest green accent and environment edge tabs (task)
- [x] 1. Scope: scrivener tailwind.css accent + code-label + environment edge tab; material environment edge tab to match; regenerate both main.css; re-pin test_theme_contrast.py at AA
- [x] 2. Tooling: frontend-design, python; just theme-css; scratch build + browser both modes
- [x] 3. Do: forest green accent + labels; environment name as top-right edge tab clear of Copy; recompile; update contrast pins
- [x] 4. Verify: just check (contrast green); green links/labels + top-right env tab both themes/modes; screenshots to Mason
- [x] 5. Document: CHANGELOG; scrivener design note in tailwind.config.js

### Step 2: The header search field in both themes (task)
- [x] 1. Scope: both themes search_trigger.html button becomes a text field; search.js open handler takes an initial query; .search-trigger rules; regenerate main.css; trigger tests + contrast pins
- [x] 2. Tooling: frontend-design, python; just theme-css; scratch build + browser + axe-core
- [x] 3. Do: tests first; input type=search with accessible name; opens on click, typing, Enter, ArrowDown with detail.query; no focus handler (SC 3.2.1, see the CLAUDE_HELP flag); search.js show() takes the query; style + pins
- [x] 4. Verify: field markup present, old button gone; click/typing/shortcuts open, Tab does not, Escape returns focus closed; axe-core zero; just check
- [x] 5. Document: CHANGELOG; CLAUDE.md "Theme system" search sentences

## Section 2: The bundled typesetter and table sorter

### Step 3: Per-page asset loading and KaTeX for math (feature)
- [x] 1. RED: new tests/test_asset_loading.py: uses_math set on math page, false otherwise; math page HTML includes vendored KaTeX from local static, non-math page neither; no external host referenced
- [x] 2. Document: usage-flag helper docstring; ACKNOWLEDGMENTS KaTeX (MIT, version, loaded only on math pages)
- [x] 3. GREEN: flag helper (uses_math, one line per later flag) from rendered HTML; module-count pins if it is a new module; vendor KaTeX under base/static; conditional include in base.html with auto-render for arithmatex delimiters
- [x] 4. RED: integration (tour carries uses_math + KaTeX assets; home does not)
- [x] 5. GREEN: wire into build.py
- [x] 6. REFACTOR: one flag helper reused by Steps 4 to 7, 13, and 14
- [x] 7. Document: CLAUDE.md asset-loading helper + base KaTeX
- [x] 8. Verify: detection both ways + no-CDN + just check

### Step 4: tablesort for data tables (feature)
- [ ] 1. RED: uses_tables set on table page, false otherwise and for a highlighttable-only page; table page includes vendored tablesort from local static, prose page does not; no external host
- [ ] 2. Document: ACKNOWLEDGMENTS tablesort (MIT, version, loaded only on table pages)
- [ ] 3. GREEN: extend helper with uses_tables; vendor tablesort; conditional include + init (tables with a thead, not .highlighttable); keyboard-operable headers with aria-sort; sortable-header styling both themes + safelist + regenerate
- [ ] 4. RED: integration (table page carries uses_tables + tablesort; prose page does not)
- [ ] 5. GREEN: wire minimally
- [ ] 6. REFACTOR: reuse Step 3 helper, no second scan
- [ ] 7. Document: CHANGELOG (sortable tables; KaTeX + tablesort bundled, per-page)
- [ ] 8. Verify: flag both ways + no-CDN; header sorts by click and keyboard in both themes; just check

## Section 3: Theme-behavior reference features on stock markup

### Step 5: Tooltips for titles, abbreviations, and footnotes (task)
- [ ] 1. Scope: base tooltips.js + conditional include; uses_tooltips flag + tests; accessibility.py abbr tabindex + test; .tooltip and abbr[title] rules both themes + safelist; regenerate main.css; contrast pin
- [ ] 2. Tooling: frontend-design, python; just theme-css; scratch page (abbreviation, titled link, footnote); browser + axe-core
- [ ] 3. Do: Python tests first; abbr[title] gets tabindex=0; uses_tooltips flag; tooltips.js (one shared role=tooltip element, hover + focus, Escape, hoverable, title moved to data-title, aria-describedby, shared positioner, footnote body copy); styling + pin
- [ ] 4. Verify: include only where a trigger is present; three tooltip kinds on hover and focus, both modes; Escape; pointer onto tooltip; axe-core zero; lint zero; just check
- [ ] 5. Document: CHANGELOG; CLAUDE.md "Accessibility pass" abbr tabindex + tooltips.js and uses_tooltips

### Step 6: Code line selection with a shareable hash (feature)
- [ ] 1. RED: numbered fence renders no table, a __span- per line, a __codelineno- link per line; unnumbered fence unchanged; label/environment/hl_lines kept; site override wins; aria-label="Line N"; lint zero findings; uses_code_lines both ways
- [ ] 2. Document: comment beside the bundled pymdownx.highlight options; accessibility.py docstring (line-number label)
- [ ] 3. GREEN: pymdownx.highlight in _BUNDLED_EXTENSION_CONFIGS (anchor_linenums, line_spans, pymdownx-inline); aria-label postprocessor in accessibility.py; uses_code_lines flag
- [ ] 4. RED: code_lines.js included only on pages with a numbered block; contrast pins for line-number and selected-line text
- [ ] 5. GREEN: base code_lines.js (hash line or range, click, shift-click, replaceState); conditional include; numbers drawn from data-linenos; .is-selected tint + bold number + gutter marker, no left rule; safelist + regenerate
- [ ] 6. REFACTOR: flag in the Step 3 helper, label beside the other fenced-block repairs, no second scan
- [ ] 7. Document: CHANGELOG; markdown-extensions.md bundled highlight options; CLAUDE.md "Bundled extension options" + "Accessibility pass"
- [ ] 8. Verify: coverage of markup, label, flag; browser (select, range, reload hashed URL, Copy stays clean, both modes); docs + scaffold diff limited to numbered blocks; just check

### Step 7: Linked content tabs and image alignment and figures (task)
- [ ] 1. Scope: base linked_tabs.js + conditional include; uses_tabs flag + tests; image-alignment and figure/figcaption rules both themes; regenerate main.css; caption contrast pin if unpinned
- [ ] 2. Tooling: frontend-design, python; just theme-css; scratch page (two tab sets sharing a label, aligned image, captioned figure); browser + axe-core
- [ ] 3. Do: flag tests first; uses_tabs flag; linked_tabs.js (sync by label text across .tabbed-set, by class never id prefix, no storage, viewport steady); img[align] floats that drop at phone width; figure + figcaption styling
- [ ] 4. Verify: tabs switch together by click and arrow key; unlabeled set left alone; float + phone width; caption; both modes; axe-core zero; just check
- [ ] 5. Document: CHANGELOG; CLAUDE.md linked_tabs.js and uses_tabs

## Section 4: The new-page command and the CLI-first scaffold

### Step 8: `bartleby new page <title> [--dir DIR]` (feature)
- [ ] 1. RED: writes content/<slug>.md with title front matter + appends nav via config_edit preserving comments; --dir; run twice safe (no dup nav, no clobber); --output json fields; slug collision reported
- [ ] 2. Document: handler docstring + argparse help for new page and --dir (nav append, idempotency contract)
- [ ] 3. GREEN: cli.py new page subcommand (slugify, write page, append nav via config_edit); output.py result dataclass
- [ ] 4. RED: integration (new page then build; page in built nav and renders)
- [ ] 5. GREEN: wire minimally
- [ ] 6. REFACTOR: reuse the enable/config set writer path; no second YAML writer or nav-merge helper
- [ ] 7. Document: none here (Step 16 documents new page in the CLI reference)
- [ ] 8. Verify: idempotency + nav append both ways + just check

### Step 9: The CLI-first scaffold home, quickstart, and a visible attribute-list example (task)
- [ ] 1. Scope: scaffold content/index.md + README.md lead with bartleby new page; visible attribute-list example in scaffold content/tour/index.md; theme class only if needed (safelist + regenerate)
- [ ] 2. Tooling: tutorial-writing, style-linting, frontend-design; new site, build, lint
- [ ] 3. Do: rewrite home and quickstart around bartleby new page; replace the invisible tour-note example with a visibly styled one; add any class to both themes and recompile
- [ ] 4. Verify: new site then build exits 0 with no warnings; attribute-list example visibly styled both themes; lint zero findings; just check
- [ ] 5. Document: scaffold home and README are the deliverable; CHANGELOG

## Section 5: Consume markwright 0.5.0

### Step 10: Bump to markwright 0.5.0 and pin its HTML contracts (task)
- [ ] 1. Scope: pyproject.toml floors (markwright>=0.5.0, markdown>=3.11.1) + uv.lock; _MARKWRIGHT_EXTENSIONS to fifteen; new tests/test_markwright_contracts.py; default extension list in two docs pages; scaffold or docs sources the bump changes
- [ ] 2. Tooling: python; markwright docs "HTML Contract" sections and CHANGELOG 0.4.0 + 0.5.0 (read only); uv lock; scratch builds
- [ ] 3. Do: build three sites pre-bump; bump + uv lock + uv sync; extend the extension pin; write one contract test per hook; rebuild, diff -r, and record each difference under "## Step 10" in implementation-notes.md; update the docs lists; no private markwright import
- [ ] 4. Verify: just check; plain scaffold, --blog scaffold, and docs build with no new warning and lint at zero; lock shows markwright 0.5.0 or later
- [ ] 5. Document: CHANGELOG (new floors, seven more extensions, noticeable output changes); CLAUDE.md (fifteen extensions, test_markwright_contracts.py)

### Step 11: markwright render diagnostics as labeled build warnings (feature)
- [ ] 1. RED: diagnostics collected on RenderedContent, no raw RenderWarning escapes; one labeled warning per diagnostic with file, line, fix; line mapping with the front-matter offset; warn: false silent; clean page silent
- [ ] 2. Document: docstrings (RenderedContent.diagnostics, the reason table, the line-mapping rule); errors.md one entry per reason + warn: false
- [ ] 3. GREEN: markdown_pipeline.py imports Diagnostic and RenderWarning, catches warnings around convert, returns diagnostics, holds the reason table; build._render_page_bodies logs one format_error line per diagnostic when warn is on
- [ ] 4. RED: lint and export --include-html print the same single warning as build; both scaffolds log no diagnostic
- [ ] 5. GREEN: wire into build.py; remove the fence_environment_limits call and the disallowed_environments loop
- [ ] 6. REFACTOR: delete fence_environment_limits, disallowed_environments, and the private markwright._fences import; move _front_matter_lines to content.py as one shared public function
- [ ] 7. Document: CHANGELOG; rewrite CLAUDE.md "Fence environment warning" bullet for the diagnostics path
- [ ] 8. Verify: problem page warns once, clean page and warn: false silent; grep for "markwright\._" in src/ and tests/ is empty; just check

### Step 12: Icon shortcodes over the Octicons and Lucide packs (feature)
- [ ] 1. RED: pack helper (root-most chain directory per pack, octicons + lucide only); renderer passes packs to markwright.icons and keeps site packs; project-relative icons.packs paths; shortcode renders inline svg; a11y lint clean
- [ ] 2. Document: docstrings (root-most rule, packs merge); ACKNOWLEDGMENTS Octicons (MIT) and Lucide (ISC, license text, Feather notice), versions pinned
- [ ] 3. GREEN: vendor the full Octicons and Lucide SVG sets from pinned npm tarballs into base/icons; icons.py lucide prefix + pack helper; create_markdown_renderer sets icons.packs; config.py resolves relative icons.packs under config_dir
- [ ] 4. RED: integration (a page with one Octicon and one Lucide shortcode builds two inline svgs in each bundled theme; a page with no shortcode is byte-identical)
- [ ] 5. GREEN: wire minimally; style .mw-icon (em-sized, baseline, currentColor, size classes) in both themes + safelist + regenerate
- [ ] 6. REFACTOR: _PACK_PREFIXES stays the one pack table; markdown_pipeline.py holds no pack names
- [ ] 7. Document: configuration.md (theme.icon_packs, shortcode packs, site pack example); "Ejected theme (N files)" count in two docs pages; CHANGELOG; CLAUDE.md pack rule
- [ ] 8. Verify: pack rule + merge coverage; browser check both themes and modes (color, baseline, lg, xl); wheel and eject size change recorded for Mason; just check

### Step 13: Annotations, buttons, grids and cards, and `[tab NAME]` sets in both themes (task)
- [ ] 1. Scope: base annotations.js + conditional include; uses_annotations flag + tests; button, grid, card, annotation rules both themes + safelist; code_copy.html partials; crossref test for buttons; contrast pins; regenerate main.css
- [ ] 2. Tooling: frontend-design, python; markwright docs for button, grid, annotate, tabs (read only); just theme-css; scratch page; browser + axe-core
- [ ] 3. Do: style .mw-button and .mw-button-primary + pins; button crossref test; .mw-grid, column classes, .mw-card; confirm [tab NAME] sets take the existing tab rules and link by label; annotations.js popover (aria-expanded, aria-controls, Escape, shared positioner, list kept with JS off); marker + popover styling; uses_annotations; Copy skips markers
- [ ] 4. Verify: browser both themes, modes, desktop and phone width (buttons, grids, cards, both tab sets, annotated paragraph and code block); keyboard open and close; Copy omits markers; axe-core zero; lint zero; just check
- [ ] 5. Document: CHANGELOG; CLAUDE.md (annotations.js, uses_annotations, shared positioner); ACKNOWLEDGMENTS only if code came from markwright's example

### Step 14: The mermaid fence and the image lightbox (task)
- [ ] 1. Scope: vendored mermaid.min.js + mermaid_init.js; lightbox.js + base partials/lightbox.html; uses_mermaid and uses_lightbox flags + tests; pre.mermaid, a.mw-lightbox, and dialog rules both themes; ACKNOWLEDGMENTS; eject count lines; regenerate main.css
- [ ] 2. Tooling: frontend-design, python; markwright mermaid.md and lightbox.md (read only); pinned mermaid npm tarball; just theme-css; scratch page; browser with the network panel + axe-core
- [ ] 3. Do: vendor the single-file Mermaid build (MIT, version recorded); both flags tested both ways; mermaid_init.js (strict security, theme follows color mode, re-render on switch); pre.mermaid styling, skipped by code-line script and environment tab; accTitle + accDescr; dialog partial + lightbox.js (click, Enter, Escape, focus return); styling; link-empty lint test for alt text; co-located image resolves; eject count
- [ ] 4. Verify: diagram renders and follows the color mode; no Mermaid include without a diagram; lightbox opens and closes by pointer and keyboard; no off-site request; axe-core zero; just check
- [ ] 5. Document: CHANGELOG; CLAUDE.md (the two flags, mermaid_init.js re-render, lightbox dialog partial in base)

## Section 6: The feature tour, the per-feature docs, and the Goal 10 gate

### Step 15: The feature tour shows every reference feature with a visible result (task)
- [ ] 1. Scope: scaffold content/tour/index.md (one section per reference feature, source beside result) + any image; bartleby.yml only if nav changes; tour assertions in test_scaffold.py and test_first_run_output.py
- [ ] 2. Tooling: tutorial-writing, style-linting, frontend-design; new site, build, lint, serve; browser both themes and modes
- [ ] 3. Do: a section for each of the fifteen features with source then result, in the pinned markwright spellings; listings show the Markdown as typed; both tab spellings sharing a label; accTitle + accDescr, alt text, one Octicon + one Lucide icon; keep the Step 9 example; update "Not Shown Here"; update tour tests
- [ ] 4. Verify: new site then build exits 0 with no warning or diagnostic; every feature shows a visible result both themes and modes; lint zero findings; just check; screenshots to Mason
- [ ] 5. Document: CHANGELOG (tour covers every reference feature)

### Step 16: One docs reference page per feature (task)
- [ ] 1. Scope: fifteen pages under docs/content/reference/pages/; cli.md (new page); markdown-extensions.md links; docs/bartleby.yml nav; coverage test in test_docs_reference.py
- [ ] 2. Tooling: diataxis (reference), tutorial-writing, style-linting, python; docs build + lint; markwright docs (read only)
- [ ] 3. Do: coverage test first (fifteen slugs, each with a page the nav reaches); write the pages (what it is, syntax with a live example, emitted markup, which asset loads where, author duties); document new page in cli.md; nav + links
- [ ] 4. Verify: docs build exits 0 with no warning; lint zero findings; coverage test passes; live examples render; just check
- [ ] 5. Document: the pages are the documentation; CHANGELOG

### Step 17: The accessibility and no-CDN acceptance checks (feature)
- [ ] 1. RED: acceptance tests (every feature hook in the tour in both themes; no external host in built output; each flag gates its asset; three builds log no warning or diagnostic; lint zero on the tour and docs; contrast pins cover every added pair)
- [ ] 2. Document: none beyond the tests
- [ ] 3. GREEN: fix any claim the tests expose as false
- [ ] 4. RED: end-to-end (scaffold, build, tour renders every feature, per-page assets, no external host, lint clean)
- [ ] 5. GREEN: wire minimally
- [ ] 6. REFACTOR: reuse the Step 3 flags and the existing contrast harness; no parallel scanner
- [ ] 7. Document: none
- [ ] 8. Verify: every testable Goal 10 claim has a failing-if-broken test + just check; axe-core audit from the scratchpad, counts recorded

### Step 18: Final gate for Goal 10 (task)
- [ ] 1. Scope: CHANGELOG Unreleased finalized; README feature list if it drifted; no version bump
- [ ] 2. Tooling: python; just check; uv build + clean-venv wheel install; new site, build, serve; browser + network panel
- [ ] 3. Do: just check green; wheel install reproduces the tour in both themes with no CDN request and per-page assets; wheel bundles KaTeX, Mermaid, tablesort, Octicons, Lucide; markwright 0.5.0 or later; wheel size recorded; walk every Goal 10 criterion with evidence
- [ ] 4. Verify: just check green AND clean-env install reproduces tour, no-CDN, per-page loading; success-criteria checklist with evidence for Mason
- [ ] 5. Document: finalize CHANGELOG and README
