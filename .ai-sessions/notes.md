## Deviations

### Section 1, Step 1

- Plan said: axe-core reports zero violations on the scratch page in each theme, both color modes, and phone width.
- Deviated: zero violations at page load in all eight runs; after scrolling past 400px, axe reports `region` on the `.back-to-top` link (outside every landmark) in both themes, the same with linked_tabs.js blocked, so it predates this step and was left alone as out of scope.
- Impact: the back-to-top link needs a landmark home (inside `main` or a `nav`) in a later step or the Section 4 Step 3 audit, which should run axe in the scrolled state too.

### Section 2, Step 1

- Plan said: `new page` appends its `nav` entry to `bartleby.yml` through `config_edit`.
- Deviated: the entry is appended only when the site has an explicit `nav`, as `enable` does; a site without `nav` builds its navigation from the content tree, and adding a one-entry `nav` list would hide every other page, so the config is left alone and the result reports `nav.status: automatic`. A rerun with the same title leaves the existing page alone and exits 0; a different title with the same slug is a usage error (exit 2) that writes nothing.
- Deviated also: step 7 said no docs here, but tests/test_docs_reference.py pins every CLI command and argument to docs/content/reference/pages/cli.md, so a short `bartleby new page` entry was added there (usage, nav rule, rerun contract, JSON fields).
- Impact: Section 4 Step 2 extends that cli.md entry rather than adding a second one.

### Section 3, Step 2

- Plan said: `unmatched-marker` and `malformed-marker` hints say to fix the `(N)` marker or the numbered list item it points at.
- Deviated: at markwright 0.5.0 both reasons concern the `<!-- mw-...:{JSON} -->` comments a pre stage leaves for its post stage (`markwright/_markers.py`, docs/config.md "Diagnostics"), not the `(N)` annotation markers, so the hints say to leave those comments as markwright wrote them and to check plugins and raw HTML that edit the page.
- Deviated also: a disallowed environment is now one warning per directive (each with its own line), not one per name per page, because the build logs one line per `Diagnostic`; the two integration tests in tests/test_markwright_config.py that pinned the per-name rule were removed, and tests/test_build.py covers the report and `warn: false`.
- Impact: spec.md is fenced, so its two Goals bullets at spec.md:379 and spec.md:894 still describe the old rule (one warning per disallowed name per page, ending "stays as text"); the plan's archive fold-in must rewrite both.
  The behavior now: each `[environment NAME]` directive outside `markwright.fence.allowed_environments` is one build warning, printed as `<source path>:<file line>: [environment NAME] is not in markwright.fence.allowed_environments and stays in the code block (fix: add the name to markwright.fence.allowed_environments, or set markwright.warn to false)`.
  It comes from markwright's own diagnostics, so it is never doubled, and the file line is dropped when a plugin or shortcode changed the page's lines.
  docs/content/reference/pages/errors.md documents the per-reason wording.

### Section 3, Step 4

- Plan said: axe-core reports zero violations on the scratch page; reuse the tooltips.js positioner by moving it where both scripts can call it.
- Deviated: all 24 axe runs (2 themes, 2 modes, desktop and phone, popover closed, open, and open on the longest note) report only `region` on `.back-to-top`, the pre-existing finding Section 1 Step 1 recorded; nothing this step adds is flagged.
  The positioner moved to its own file, `themes/base/static/js/floating.js` (`window.bartlebyPositionFloating`), which base.html loads before tooltips.js and annotations.js, so the ejected scrivener theme is 3410 files and both docs lines say so.
  The hover and focus preview the plan allowed ("may") was left out: a click, tap, or Enter opens the note.
- Impact: Section 4 Step 3 still owns the `.back-to-top` landmark fix.
  Two `[button ...]` shortcodes on one line render as one button whose text swallows the second (markwright 0.5.0 behavior), so the tour and docs put each button on its own line.

### Section 3, Step 5

- Plan said: vendor Mermaid at one pinned version (about 2.7 MB); `uses_lightbox` is true when the body has `mw-lightbox`; make the environment-tab rule skip `pre.mermaid`.
- Deviated: the pin is Mermaid 13.0.0, the npm `latest` tag (released 2026-12-16, a rewrite whose README still calls v12 latest); its `dist/mermaid.min.js` is 2.66 MB, imports no chunk, fetches no font, and keeps `initialize` and `run`, while 12.4.1's file is 5.76 MB. `uses_lightbox` matches `class="mw-lightbox"`, as `uses_annotations` matches its class, so prose that names the class in a code span loads nothing. The tab is removed by `.prose pre.mermaid::before { content: none; }` beside the diagram rules rather than by editing the environment rules, since markwright's mermaid stage runs first and a diagram never carries an environment class.
- Impact: Section 4 Step 1 and Step 2 diagrams should stay on the diagram types and syntax Mermaid 13 accepts; if 13.x proves unstable, swapping the file for 12.4.1 needs only the version in ACKNOWLEDGMENTS.md, CHANGELOG.md, and CLAUDE.md.

### Section 4, Step 1

- Plan said: rewrite the tour with one section per reference feature, source beside result.
- Deviated: the sections now follow the fifteen feature names in alphabetical order (Embeds and Not Shown Here stay last), so the old Text Formatting, Blocks and Layout, Standard Markdown Extras, and Images groupings were regrouped under the feature names; a Selecting Lines example (`linenums="1"`) was added under Code Blocks so `code_lines.js` has a block to act on, and the Math section now says KaTeX is bundled instead of telling the reader to add a renderer.
- Impact: in the browser the tour's four embeds (YouTube, CodePen, Twitter, Instagram) request their own hosts as they load, which the tour has always done; the Section 4 Step 3 no-external-host proof has to exempt embed markup the author wrote or check a page without embeds.
  spec.md:262 still describes the old tour sections; the archive fold-in should rewrite it.

### Section 4, Step 2

- Plan said: fifteen pages under docs/content/reference/pages/, the nav, markdown-extensions.md links, and the `new page` entry in cli.md.
- Deviated: the lightbox, alignment, and figure examples need images the docs site did not have, so the scaffold tour's slide-1.svg, slide-2.svg, and slide-3.svg were copied to docs/static/images/ and the examples link them root-absolute (`/images/slide-3.svg`).
  The fifteen pages sit in the nav as a nested "Markdown Features" section under Reference, and markdown-extensions.md links them from a "Reference Features" table.
  The `new page` entry in cli.md already covered the command (Section 2 Step 1), so it gained a sample run and the rerun message rather than a second entry; the sample sits in a bare fence, since a fence with a language tag shifts the fence pairing in `_usage_blocks` of tests/test_docs_reference.py.
  markdown-extensions.md still said Bartleby ships no math renderer; that sentence now points at the bundled KaTeX and the Math page.
  The validator's pass 1 found `uses_math` matched the bare word `arithmatex`, so KaTeX loaded on three docs pages that only name the extension; `build.py` now matches the `<span class="arithmatex">` or `<div class="arithmatex">` tag (`_ARITHMATEX_RE`), with two tests in tests/test_asset_loading.py, which is a code change in a docs step.
  The other usage flags in the docs build load only on pages that use their asset; `uses_tabs` (`tabbed-set`) and `uses_code_lines` (`data-linenos`) are still plain substring tests a code span could trip.
- Impact: none for later steps; Section 4 Step 3's audit can use the docs feature pages as well as the tour, and the Images page has a lightbox with no embed beside it.

### Section 4, Step 3

- Plan said: fix every axe-core violation Bartleby owns; earlier notes said this step owns the `.back-to-top` landmark fix.
- Deviated: the back-to-top fix was left out, because spec.md:824 records it as a `Known gap:` and plan.md's Deferred fence says no step fixes a `Known gap:` that this item's Planned sentences do not cover (it waits under `gap cleanup`).
  The audit (axe-core 4.14.1, 264 runs: the scaffold tour, the scaffold home with the search dialog open, and the fifteen docs feature pages, in both themes, both color modes, 1280 and 390 wide, at load and scrolled to 1200px) found zero violations at load and with search open, and exactly one `region` on `.back-to-top` in each of the 128 scrolled runs.
  Moving the include inside `main` in base.html clears it (tried and reverted; the link is `position: fixed`, and `main` sets no transform or containment).
  Also: `uses_tooltips` (footnote-ref), `uses_code_lines`, `uses_tabs`, `uses_annotations`, and `uses_lightbox` fired on a code span naming their markup, since a code span escapes `<` but keeps quotes; each now matches inside one opening tag (`_opening_tag_re` in build.py).
  The lint and contrast checks the step lists were already pinned (`TestDogfood` in tests/test_linting_a11y.py; the button, annotation, tooltip, line-number, selected-line, and scrivener accent pins in tests/test_theme_contrast.py), so only the e2e test lints again.
- Impact: Mason decides whether the back-to-top landmark fix joins this item (a spec change moving the gap into a Planned sentence) or waits for `gap cleanup`; the zero-violation claim holds at load and not in the scrolled state until then.

### Section 4, Step 4

- Plan said: finalize CHANGELOG.md and README.md; walk the reference-feature Success criteria lines with evidence from a clean install.
- Deviated: README.md, docs/content/installation.md, docs/content/quickstart.md (two lines), and docs/content/reference/pages/cli.md quoted `Built N pages (12 static files)`; a clean-install scaffold build prints `46 static files` (and the quickstart flow `Built 5 pages (46 static files)`), so the five lines now say 46.
  The CHANGELOG gained an Added entry for `bartleby new page`, and its Dependencies list now gives the markwright 0.5.0 and Python-Markdown 3.11.1 floors and the wheel size, where it still said `markwright>=0.3.0`.
  Clean-install evidence (wheel built to the scratchpad, installed into a fresh Python 3.14 venv): the wheel is 3,315,768 bytes (706,735 before this plan, about 2.36 MB after the icon packs), holds 788 Octicons, 2,537 Lucide icons, KaTeX with 20 woff2 fonts, tablesort, and Mermaid 13.0.0 (2,661,855 bytes), and installs markwright 0.5.0 and Markdown 3.11.5.
  `new site` and `new site --blog` build with no warning and lint clean; `serve` in both themes and both color modes, in Chromium, renders every tour hook (KaTeX, a Mermaid SVG, sortable tables, tab sets, icons, grids, buttons, annotations, the lightbox, footnotes, tooltips, numbered lines) with no page error.
  The home page fetches none of the eleven bundled script and stylesheet files and the tour fetches all eleven; the docs build loads Mermaid only on reference/pages/diagrams, KaTeX only on reference/pages/math, and the lightbox only on reference/pages/images.
  The tour as shipped requests eighteen off-site hosts, every one from its four embeds (YouTube, CodePen, Twitter, Instagram) by design; the same tour with the Embeds section removed requests no off-site host in either theme or mode, and the built docs and both themes' CSS reference none.
- Impact: the Success criteria line for the reference features holds with the embed exemption above; the axe-core line does not fully hold, because the 264-run audit of Section 4 Step 3 found one `region` violation on `.back-to-top` in every scrolled run, the Known gap (spec.md:824) the Deferred fence bars this item from fixing.
  "Mason is willing to send it to people" is Mason's call.

## Owner Items

- spec.md:379 (spec.invariant, decision): Deferral upheld: plan.md:647 fences spec.md, so Goals bullets at spec.md:379 and spec.md:894 still say one warning per name per page; the archive fold-in must rewrite both to per-directive wording.
- spec.md:824 (executor-deferred, decision): Settled by the owner on 2026-12-25 and fixed after the sweep: the back-to-top include moved inside `main` in themes/base/templates/base.html, with a test, and a 32-run axe-core audit (both themes, both modes, 1280 and 390 wide, at load and scrolled) reports zero violations. The archive fold-in removes the Known gap at spec.md:824.
- spec.md:63 (spec.invariant, decision): Settled by the owner on 2026-12-25: embeds load eagerly by default and in the scaffold tour, because a click-to-load tour reads as broken. The archive fold-in amends the invariant at spec.md:63 to cover Bartleby's bundled assets and exempt embeds an author writes.
- src/bartleby/server.py:113 (serve.watch-icon-packs, decision): Settled by the owner on 2026-12-25: record as a Known gap. The archive fold-in adds a Known gap sentence to the Dev Server entry: serve does not rebuild when an SVG changes in a site `markwright.icons.packs` directory outside the watched paths.
