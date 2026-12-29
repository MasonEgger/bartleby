# Changelog

All notable changes to Bartleby are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed (Breaking)

The scaffold from `bartleby new site` is now a docs site, not a blog.
A new site has a home page, a feature tour, and a small `bartleby.yml` with no content types.
The blog is opt-in: run `bartleby new site --blog`, or `bartleby enable blog <name>` on an existing site.
Anything that scripted the old scaffold and expected `content/blog/` or a sample post must pass `--blog`.

A key left null in `bartleby.yml` now reads as its default, the same as leaving the key out.
A bare `enabled:` on a content type, `site.feed.enabled:`, and the `ai.*` flags that default to true used to read as false.
A null `site.title` or `site.url` used to become the string "None" and is now treated as missing.
Write `false` to turn a flag off.

The `on_serve` hook now receives a `uvicorn.Server` instead of an `http.server.ThreadingHTTPServer`.
A plugin that read attributes of the old server object sees a different type.
The hook is typed `object`, so the signature is unchanged.

`bartleby enable blog <name>` writes `rss` and `atom` under the content type's `feeds`.
Each enabled blog now publishes its own RSS and Atom feeds, and the combined site feed includes it.
A disabled content type produces no output on any surface: no listing, pages, feeds, taxonomy pages, `schema.json` entry, or generated skill.

The default theme is now `scrivener`, which replaces the old built-in look.
Set `theme.name: material` for a mkdocs-material style layout.

The `theme:` section of `bartleby.yml` now uses Bartleby-native names.
Old mkdocs-material names are a `ConfigError` that names the replacement.

| Old | New |
| --- | --- |
| `theme.features: navigation.tabs` | `nav.tabs` |
| `theme.features: navigation.sections` | `nav.sidebar` |
| `theme.features: navigation.indexes` | `nav.section-index` |
| `theme.features: navigation.top` | `nav.back-to-top` |
| `theme.palette` (for example `primary`, `accent`) | `theme.tokens` (for example `color.primary`, `color.accent`) |
| `theme.font` (for example `text`, `code`) | `theme.tokens` (for example `font.text`, `font.code`) |

The native feature names are `search`, `search.highlight`, `nav.tabs`, `nav.sidebar`, `nav.toc-fold`, `nav.section-index`, `nav.back-to-top`, `content.code.copy`, and `color-mode.toggle`.
Any other mkdocs-material feature (`navigation.footer`, `navigation.tracking`, `content.code.annotate`, `content.code.select`, `content.tabs.link`, `content.tooltips`, `content.footnote.tooltips`, `content.action.edit`, `content.action.view`, `search.suggest`, `search.share`, `toc.follow`) is not a Bartleby feature and is rejected.

`page.excerpt` is now plain text, and the rendered excerpt moved to `page.excerpt_html`.
Listings render the HTML; feeds and `llms.txt` use the plain text.
A theme template that printed `post.excerpt | safe` must print `post.excerpt_html | safe`.

Bartleby now needs markwright 0.5.0 or later and Python-Markdown 3.11.1 or later.
Seven more markwright extensions are on by default: `button`, `lightbox`, `mermaid`, `icons`, `grid`, `annotate`, and `tabs`, so a site with no `markwright:` section loads fifteen.
A page that already used their syntax as plain text now renders it; list the extensions you want under `markwright.enable` to keep the old set.
markwright 0.5.0 also changes some output the first eight extensions already produced:

- A code block with command prefixes closes each line's `span` inside its list item and drops the empty item after the last line.
- A literal `<^>` shown in a code sample is written with the entity `&#94;` for the caret, which displays the same.
- An embed beside text becomes its own block, so a tight list item that holds one may render loose.
- A fence with directives under a tight list item keeps the list.
- A fence inside a block quote is read as code.
- Directives inside a raw HTML block render.
- A fence that names an `[environment NAME]` outside `fence.allowed_environments` gains an `mw-fence` marker.

### Removed (Breaking)

`theme.color_mode.toggle` is a `ConfigError`.
The `color-mode.toggle` feature is the only switch for the light and dark toggle.
`ai.skills.include_examples` is a `ConfigError`, because generated skills never included examples.
`bartleby serve --dirty` is gone.
Incremental rebuilds are a non-goal, and the flag always ran a full rebuild.

### Added

A page with `hidden: true` in its front matter is built at its URL and left off every list; a `hidden` value that is not a boolean fails validation with the same hint `draft` gives.
A hidden page keeps its Markdown variant and JSON-LD, and links to it resolve, but it is left off the listings, the taxonomy pages, the feeds, the sitemap, the search index, `llms.txt`, `llms-full.txt`, `content-index.json`, `schema.json` term counts, the generated skills, and `bartleby export`.
A hidden page is left out of the automatic navigation and of previous and next links, an explicit `nav` entry that names one is left out with a warning, and the `orphaned-page` lint rule never reports one.

A file from `static/` or a co-located file that lands on the same output path as a page or a generated file logs one warning that names both and says which one won; the winner is unchanged, and `static/robots.txt` still replaces the generated `robots.txt` with no warning.
When a static file and a co-located file both land on a page's path, both warnings name the co-located file, which is copied last and wins.

Bundled assets load per page: the build reads each page's rendered HTML and ships a script or stylesheet only where the page uses it.
Math pages get the vendored KaTeX, and a page with a data table gets the vendored tablesort (both MIT, no CDN); a page with neither fetches neither.
A data table is now sortable by clicking a column header or pressing Enter or Space on it, with the sort direction shown by a glyph and `aria-sort`; a numbered code block's layout table is left alone.
An abbreviation, a link with a title, and a footnote reference show a styled tooltip in both themes on hover or keyboard focus; an abbreviation now takes keyboard focus so its definition is reachable, Escape dismisses the tooltip, and with JavaScript off the title and the footnote still work.
A numbered code block (`linenums`) renders without a layout table, so each line number is a real link that reads as "Line N" for a screen reader.
Clicking a line number selects the line and writes a shareable URL hash, shift-click extends the selection to a range, and opening the hashed URL selects the lines and scrolls to them.
The numbers stay out of copied text, a selected line carries a non-color cue beside its tint in both themes, and the line-selection script loads only on a page that holds a numbered block.
Content tabs that share a label stay in sync across a page: picking "Python" in one tab set picks "Python" in every set that has it, by click or arrow key, and a set without that label is left alone.
The set you clicked keeps its place on screen when a set above it changes height, and the linking script loads only on a page with a tab set.
An image with `{ align=left }` or `{ align=right }` floats beside the text in both themes, the next heading clears it, and on a phone-width screen it drops to a centered block.
A figure made with a `/// caption` block centers its image and shows the caption below it in muted text.

The Markdown pipeline ends with an accessibility pass (`bartleby.accessibility`) that every theme inherits.
Each admonition title and `???` summary starts with an icon for its type (ten Octicons added to the `base` theme, overridable per theme) and, when the title is custom, hidden text that reads the type word first.
Each `[environment NAME]` code block starts with hidden text naming the environment, and both bundled themes print the name as a tag in the block's corner.
Task-list checkboxes are named after their item, tables take keyboard focus so a wide one can scroll, and the YouTube, image-compare, and slideshow embeds get the title, label, and focus they lacked.

`site.language` sets the `lang` attribute on `<html>` (default `en`), and every page starts with a "Skip to content" link to `<main id="main-content">`.
The search dialog keeps Tab and Shift+Tab inside it while open.

`tests/test_accessibility.py` builds the scaffold site with both themes and pins the landmarks, names, focus order, heading order, alt text, and the stylesheet cues behind them.

`bartleby lint` runs twelve accessibility rules by default, over the HTML the build renders for each page: `image-missing-alt`, `image-alt-is-filename`, `heading-level-skip`, `heading-empty`, `link-empty`, `link-generic-text`, `link-raw-url-text`, `duplicate-id`, `table-missing-header`, `iframe-missing-title`, `emphasis-as-heading`, and `language-invalid`.
Every finding now prints the Markdown source line and a fix (`<file>:<line>: <message> (fix: <hint>)`), and the JSON issue carries a `hint` key; the four content rules got fixes too.
`--rules IDS` and `--skip IDS` pick rules by id, and `--list-rules` prints the rule table in text or JSON without a site.
The generated review skill lists every rule with its fix.
`schema.json` reports the configured `site.language` instead of a constant `en`.

`bartleby new site` prints what it created and the exact next command, with the path quoted when it holds a space.
`bartleby serve` prints the build summary, the bound URL, and how to stop, after the socket binds, so `--port 0` shows the real port.
`serve --events` opens with a matching `ready` object, and `--output json` carries the same data as text.

`--full-config` on `bartleby new site` writes every option Bartleby accepts, each at its default with a one-line comment, on top of the minimal scaffold's config.
The site name, the `nav`, and the six starter theme features are kept, and the `content_types` and `taxonomies` blocks are a commented-out example rather than live keys, so the site builds the same pages as the minimal scaffold and `schema.json` lists no `example` type.
It is generated from `CONFIG_SCHEMA`, the one schema behind config validation, `config schema`, and the configuration reference, and a test fails when any accepted key is missing from it.

`--set key.path=value` on `build`, `serve`, and `validate` overrides config for one run without touching the file.
The key must be one the schema lists or sit under an open mapping (`markwright`, `plugins`, `theme.tokens`, `theme.icon_packs`, `ai.robots`); a misspelled key is an error that names the closest known one.
A string key takes the text as typed, and every other key parses the value as YAML and checks it against the key's type, so `--set site.title=Yes` is the text `Yes` and `--set dev_server.port=notaport` is an error naming the expected type.
The value goes through the same validator as the file, and an error names `--set` as its source, cross-field errors on a parent key (`theme: set only one of name, path, or package`) and markwright errors included.
A token name keeps its dots: `--set theme.tokens.color.primary=red` sets the one token `color.primary`.
`--base-url` overrides `site.url` for one run, so canonical and absolute URLs use it; it must be an absolute `http` or `https` URL with a host.
Environment-variable overrides are not part of this release.

The new `bartleby config` command group reads and writes config.
`config show` prints the resolved config with the source of each value (default, file, or `--set`).
`config get` prints one key and exits non-zero on an unknown key.
`config set` types the value by the key as `--set` does, validates the edited config (the `markwright` section included), and writes it into `bartleby.yml` with the file's comments, key order, byte order mark, and line endings intact, replacing the file in one step.
A read-only file, an unwritable directory, a `--config` path that is a directory, a repeated key, and a tab indent are each a `config_error` with a fix, not a traceback.
`config schema --output json` lists every key with its type, default, allowed values, and a one-line description.

`bartleby enable <content-type> <name>` adds a content type to `bartleby.yml`, and appends a `nav` entry when `nav` is explicit and has none, so the listing is reachable.
`bartleby disable <name>` sets `enabled: false` and keeps the block and the `nav` entry; it takes no shape, because the block is already in the file.
`bartleby new post --type <name>` on a disabled type is a usage error whose fix reads `run bartleby enable blog <name>`, and `bartleby schema <name>` reports `enabled: false` for it.
`enable` merges the config a blog needs, and running it twice changes nothing.
A site can enable the same shape more than once, so `bartleby enable blog tutorials` adds a second blog at `tutorials/`.

A `markwright:` section in `bartleby.yml` has the same shape as `markwright.toml`.
Bartleby validates it and passes it to the extensions through markwright's public config API, so it never reimplements markwright's schema.
A `markwright.toml` or `[tool.markwright]` table is ignored with one warning.
Embeds load eagerly by default.
A site opts into click-to-load per embed with `load: click`, and both bundled themes ship the script and styles that swap the preview for the embed.
Those assets load only on pages that print a click preview.

The dev server serves the theme's `404.html` for missing pages.
An enabled content type with no published posts writes a valid empty feed, so the alternate link a page advertises never returns 404.

A new `ACKNOWLEDGMENTS.md` credits every bundled library and icon pack, the Lucide-derived sun icon, and the projects that shaped the design, each with its license and a compatibility verdict.
It ships in the wheel's license files.
`THIRD-PARTY-NOTICES` now records htmx as Zero-Clause BSD (it said BSD 2-Clause) and Alpine.js with its upstream copyright years.

Docs pages now read as three columns in both bundled themes: the section navigation on the left, the page in the middle, and the page table of contents on the right.
Below 76rem the table of contents hides, and below 60rem the navigation folds behind a toggle.
A listing has no headings, so it gets two columns instead of an empty third.
The new `nav.toc-fold` feature folds the table of contents into the left navigation.
The current page's headings appear under its own entry in the tree, and the right column goes away.
`nav.tabs` already moves top-level sections into header tabs, so there is no second flag for that layout.
A header nav item for a section with no URL of its own now links to the section's first page, for every site, with or without `nav.tabs`.
On narrow screens the header nav wraps to its own scrolling row, code blocks scroll inside their box, and wide tables scroll inside theirs.

The feature tour at `content/tour/index.md` shows every markwright and pymdownx feature as its source followed by the live result, with embeds loading eagerly.
The scaffold README shows how to opt into click-to-load with `load: click` under `markwright:`.
`bartleby new site --blog` uses the same block as `bartleby enable blog blog`, and it combines with `--full-config`.

The new `config_edit` module is the one writer behind `config set`, `enable`, and `new site --full-config`.

markwright emits class hooks and ships no CSS, so both bundled themes now style them.
`scrivener` and `material` each skin fence labels and secondary labels, the five fence environments, command, super-user, custom and line-number prefixes, highlight marks, YouTube, CodePen, Twitter and Instagram embeds, the slideshow, and the image compare, in light and dark mode.

The docs now cover the configuration and layout surface.
The configuration reference lists every `bartleby.yml` key with its type, default, allowed values, and required flag, and a test regenerates that list from `CONFIG_SCHEMA` and fails when the page differs.
Three new guides cover enabling content types, configuring markwright and click-to-load embeds, and configuring from the command line.
The CLI reference documents `--set`, `--base-url`, `config`, `enable`, `disable`, the `new site` and `serve` output, and the `ready` event on the `--events` stream.
The themes reference documents the three-column layout, `nav.toc-fold`, and the phone-width behavior.

- `theme.name`, `theme.path`, and `theme.package` select a theme; set at most one.
- `theme.tokens` is a flat map of dotted design-token names to CSS values.
- A feature enabled in `theme.features` that the active theme does not implement logs a build warning.
  The build still succeeds.
- The single hardwired `theme/` package is replaced by a theme system.
  A theme is a directory with a `theme.yml` manifest, and it can build on another theme with `extends`.
- Three themes ship with Bartleby.
  `base` holds the shared templates, scripts, and icons that every other theme builds on.
  `material` is a forest green header bar, navigation tabs, a section sidebar, and a table of contents, in the style of mkdocs-material.
  `scrivener` is the default: a plain reading layout in the system sans, neutral colors, and one accent for the current page, with a light and a dark palette.
- Both `material` and `scrivener` ship compiled CSS, so a site builds with no Tailwind install and no custom CSS.
  Each has a section sidebar that folds behind a toggle on narrow screens, search with `?h=` result highlighting, and a color-mode toggle.
- `bartleby theme eject` copies the active theme, flattened, into one editable directory (`themes/<name>` by default; `--to` and `--force` are available).
  Point `theme.path` at that directory and edit the templates directly.
- The color-mode toggle in both bundled themes is a switch with a sun and a moon icon, shared from `base` as `partials/color_mode_toggle.html`.
- `bartleby new site` writes a `README.md` with the commands and the project layout.
- `bartleby theme inspect` lists every theme file with the layer that provides it, so you can see which files a project, an ejected theme, or a bundled theme supplies.

`bartleby new page TITLE [--dir DIR]` writes `content/<slug>.md` (or `content/DIR/<slug>.md`) with a front matter stub.
When `bartleby.yml` has a `nav` list, it appends the page's entry and keeps the file's comments; without one, the navigation comes from the content tree and the config is left alone.
A rerun with the same title changes nothing and exits 0, and a different title with the same slug is a usage error that writes nothing.

A `nav` target with a URL scheme, such as `Source: https://example.org/x` or a `mailto:` address, is an external link, printed as written.
Before, it became the dead link `/https://example.org/x/`.
Its `NavItem` reports `external` as true, and a section's header link opens the section's first page rather than an external entry above it.

### Changed

#### Changes That Can Break an Existing Site

A site that built before can fail, move a page, or print different output because of these.
Run `bartleby validate` after upgrading: it reports each of the config and page errors below.

Config errors, in `build`, `validate`, and `serve` rebuilds:

- An unknown key at any depth in `bartleby.yml` is a `config_error` that names its path and the closest accepted key, as `--set` and `config set` already did.
  Before, only a top-level key was checked, so `dev_server: {prot: 8001}` loaded and did nothing.
  Fix the spelling or delete the key.
  A mapping under a string key, such as an unquoted `title: {name}`, is an error too, and `config set` on a section refuses a mapping that holds an unknown key.
- A `nav` target that names a `.md` file missing from `content/` is a `config_error` with the entry's title and the closest file.
  Before, the typo shipped as a dead link.
  A target whose page is not in the build (a draft or an excluded file) is left out of the navigation with a warning, and so is an entry with no title, such as a bare `- index.md`.
- A `markdown_extensions` entry Bartleby cannot use is a `config_error`.
  The mkdocs shape (`- toc: {permalink: true}`) is refused with the native shape in the hint, and so are an extra key beside `name` and `config` and a `config` that is not a mapping.
  Before, each of these was ignored in silence.
  An extension name that cannot be loaded names the extension; before, it was an `ImportError` during the build.
- An unknown `url_format` placeholder, such as `{year}`, a placeholder inside another, and an unbalanced brace are a `config_error` at `content_types.<name>.url_format` whose hint lists the accepted placeholders.
  Before, the build stopped with a `ValueError` traceback at the first page of that type.

Page errors:

- A `date` that is not a calendar date (`12/24/2026`, `2026-02-30`) and a `draft` that is not a boolean (`"false"`) are metadata errors on their page, collected with the others.
  Before, a bad `date` was a `ValueError` traceback or was dropped in silence, and any non-empty `draft` text, `"false"` included, hid the page.
- A float in an `integer` metadata field is an error that names the value, and a float in a `string` field is an error until you quote it.
  Before, a float was dropped in silence.
- Two pages with the same output URL fail the build with one error that names every page on it and what to change, generated listing and taxonomy pages included; `validate` reports it as `E002`.
  Before, the page written later replaced the earlier one in silence.

URLs and output that move:

- A page bundle's `index.md` takes its directory name as the slug under `url_base` or `url_format`, so `blog/posts/my-trip/index.md` lands at `/blog/my-trip/`.
  Before, its slug was `index`, and every bundle in a content type landed on the same URL.
- A front matter `slug` moves a page whose type has neither `url_base` nor `url_format`, and a page in no content type: it replaces the last path segment, so `docs/setup.md` with `slug: install` is at `/docs/install/` instead of `/docs/setup/`.
  On an `index.md` it replaces the directory name.
  Before, the `slug` was ignored there.
- `content/<name>/index.md` for an enabled content type `<name>` is only the intro of the listing at `/<name>/`.
  Before, it was also built as a static page there, so the URL was in the sitemap twice and in search, `llms.txt`, and the Markdown variants.
  A Markdown link to the file still opens the listing; a `nav` entry for `<name>/index.md` is left out with a warning that says to write `<name>/`.
  `content get` and `render` no longer take the path, since it is not a page.
- Taxonomy values that slugify alike, such as `Python` and `python`, are one term that holds the pages of both and takes the first spelling in source-path order.
  Before, they were two terms at one URL, and the later term page replaced the earlier one.
  `TaxonomyData.terms` is now keyed by the slugified value, so a template that looks a term up by name must use its slug.
- A `..` in a page's `url` or `url_base` resolves inside the site, so `url: ../../x` is `/x/`.
  Before, the page was written outside the output directory.
- A site where no enabled content type has `feeds`, the plain scaffold included, writes no combined `feed.xml` or `atom.xml`, links none from its pages, and lists none in `schema.json`.
  Before, it wrote and linked both files with zero entries.
- The agent files follow the `ai` switches.
  With `ai.markdown_variants: false`, `llms.txt` links to each page's HTML and every `md_url` in `content-index.json` is `null`; with `ai.llms_txt: false`, `schema.json` lists no `llms_txt`.
  Before, they pointed at files the build had not written.

Hooks and scripts:

- `bartleby validate` checks the page bodies the build renders, with plugin hooks run and `on_startup` receiving `"validate"`.
  A page that fails to render is an `E005` error, where before the page was skipped, and links are checked in the Markdown that hooks and shortcodes produce.
  A published page's link to a draft is an `E004` error, as `build --strict` already had it.
  Bodies are checked once metadata and URLs are valid, and the output says so when an error stops that check.
- `bartleby render` prints the body the build puts in the page: plugin hooks, the `build` value in shortcodes, and a theme's icon overrides apply, and `on_startup` receives `"render"`.
  It renders every page, drafts included, so an error on any page fails it with `build_error` (exit 1), a shortcode error or an unusable `date` or `draft` included.
- An exception inside a hook is a `plugin_error` that names the hook file, the event, and the exception, and a hook file or plugin that fails to load is one too.
  The full traceback follows on stderr in both output formats, and `--output json` prints the error object.
  A hook that calls `sys.exit()` fails the same way; before, the build ended with exit code 0 and no output, and `serve` stopped rebuilding.
- Every failure after the hooks load fires `on_build_error` and then `on_shutdown`: a hook's own exception, a `ConfigError` from `nav`, an output directory that cannot be replaced, and an `internal_error` too.
  `on_build_error` can therefore receive any exception, and only a `BuildError` has `errors`.
- A path argument whose name is not valid UTF-8, such as `--config` under a directory with such a name, is a usage error.
  Before, `--config` could name one; run the command from inside that directory instead.
- `bartleby content list --type <unknown>` is a usage error (exit 2) that lists the defined types, where it printed an empty list.
- `bartleby validate` reports the line of a front matter key or a link in the file, and `null` (no `:<line>` in text) where there is none; it always reported 0.

#### Other Changes

The scaffold home page and README now add a page with `bartleby new page` first, and show the file it writes and the `nav` entry it appends.
The tour's attribute-list example is a link styled as a button by the `md-button` class, so a reader can see the attribute list take effect; it used to add a class no theme styles.
The feature tour covers every mkdocs-material reference feature, one section each: admonitions, annotations, buttons, code blocks, content tabs, data tables, diagrams, footnotes, formatting, grids, icons and emoji, images, lists, math, and tooltips.
Each section shows its Markdown source and then the live result, so the tour's math typesets, its diagram draws, its table sorts, its two tab sets switch together, and its lightbox opens.
The docs have a reference page per mkdocs-material feature, under Reference, Markdown Features: each gives the syntax with a live example, the markup a theme styles, the bundled asset it loads and on which pages, and what an author supplies for accessibility.
The CLI reference shows a `bartleby new page` run and its output, and the Markdown Extensions page says KaTeX is bundled instead of telling the reader to add a math renderer.

Scrivener's accent moved from blue to forest green, the same hue material uses, and the fence label now carries it.
Each pair holds AA text contrast, and `tests/test_theme_contrast.py` pins the new ratios.
Both themes now render a fence environment's name as a tab welded to the block's top-right edge, lifted onto the page ground so it reads as a label outside the code and never collides with the Copy button.

Search is a header text field in both themes instead of a button.
Clicking it, typing in it, or pressing Enter or ArrowDown opens the search dialog and carries the typed text into the query; Tab focus alone does not open it, and the `/` and Ctrl/Cmd+K shortcuts still do.

Material prose links are underlined at all times, since the link green is 2.27:1 against the body text, under the 3:1 a color-only link needs.
Material's muted text moved from a 62% to a 68% mix of text into page, and faint from 38% to 50%, so secondary copy clears 4.5:1 on every surface and the line-number gutter uses muted; header nav links are no longer faded to 80%.
Material honors `prefers-reduced-motion` for every transition, as scrivener already did.
The 404 page's section list is labeled by its own heading, so it no longer shares a landmark name with the tab strip.

The dev server now runs on Starlette and uvicorn.
Pages and the live-reload WebSocket share one port, so the reload script connects to the page's own host and port.
A busy port fails fast with a `--port` hint before any build runs, and `--port` must be 0 to 65535.
A rebuild that hits a labeled error reports it and keeps the watcher alive.
`serve` takes `--set` and `--base-url` along with the flags it had before.
Changes that land within 100 ms of each other are one rebuild and one reload, so an editor's save (probe, rename, write, unlink) no longer runs seven builds.
The `rebuild` event carries `output_dir`, and `output_dir` in `ready`, `rebuild`, and `bartleby build` is the path the build wrote: relative to the project when under it (`build/site/`), absolute otherwise, instead of the directory's bare name.
The server watches the selected theme's directories, a `theme.path` inside or outside the project, and rebuilds when a theme template, static file, or manifest changes.
In text mode a failed rebuild prints each error to stderr and a good one prints `Rebuilt N pages in X ms`.
Changing `output_dir` while serving moves the output and the serving to the new directory.

Neither bundled theme draws a colored rule on the left edge of admonitions, collapsible sections, and fence environment blocks any more.
Each block keeps its faint wash of one hue, the way DigitalOcean's community site renders the do-markdownit syntax that markwright comes from.
The wash on environment blocks is a little stronger in both themes now that it carries the whole signal.

The material theme's palette is forest green instead of indigo.
The primary is `#1f801f`, links are a darker shade of it, the accent is `#2e7d32`, and dark mode lightens links and the accent so every text-on-color pair meets WCAG AA; a test pins each ratio.

`pymdownx.tabbed` now defaults to `alternate_style`, so content tabs render in the shape both themes style.
A `markdown_extensions` override for an extension Bartleby configures (`pymdownx.tabbed`, `pymdownx.arithmatex`, `pymdownx.emoji`) merges over the bundled options instead of replacing them, so setting one key keeps the rest.
The tour's Critic Markup source block prints the literal markers instead of being processed itself.

`pymdownx.arithmatex` runs in generic mode.
Inline math is `<span class="arithmatex">\(...\)</span>` and a block is `<div class="arithmatex">\[...\]</div>`, which MathJax 3 and KaTeX's auto-render script typeset as they come; before, the output was MathJax 2 `<script type="math/tex">` markup that neither reads.
Both themes center a math block and let it scroll sideways.

`pymdownx.emoji` renders `:smile:` as the character itself (the `twemoji` index with the `to_alt` generator).
Before, every emoji was an `<img>` fetched from an EmojiOne CDN when the page opened.
A site that wants images sets `emoji_generator` to a dotted path such as `pymdownx.emoji.to_svg` under `markdown_extensions`; `emoji_index` takes a dotted path the same way.

The `markwright` section's `warn` is on unless the site sets it to `false`.
With `fence.allowed_environments` set, a page that names an environment outside the list gets one build warning per directive, with the page, the line, and a fix; before, the directive stayed in the code block as text with no message.
The warning comes from markwright's own diagnostics, so it is reported once.

markwright's grid, tabs, and annotation problems (an unclosed `[tab]`, a stray `[/grid]`, a `[card]` outside a grid, a directive with nothing after it) are build warnings with the file, the line, and a fix, in `build`, `lint`, and `export --include-html` alike.
Before, they printed as raw Python warnings.
They never fail a build, `--strict` included, and `markwright.warn: false` silences them.

Icon shortcodes work for the full Octicons (19.44.0, 788 icons, MIT) and Lucide (1.96.0, 2,537 icons, ISC) sets, which the `base` theme now vendors whole.
`:octicons-alert-16:` and `:lucide-check:` inline the icon's SVG in a `span.mw-icon`, hidden from screen readers, that takes the text color and sits on the baseline in both themes.
Add `{ .lg }`, `{ .xl }`, or `{ .xxl }` after a shortcode to make it larger, or `{ .middle }` to center it on the line.
`theme.icon_packs.lucide: false` (or `octicons: false`) turns that pack's shortcodes back into text.
A site adds its own pack under `markwright.icons.packs`, with a directory relative to `bartleby.yml`, and its entries are merged over the two bundled packs.
The ten Octicons the admonition titles use are now the upstream files, which carry `width` and `height` attributes, and `star-16` is now the upstream outline star.
The wheel and an ejected `scrivener` theme hold about 3,300 more files.

Both bundled themes style markwright's buttons, grids, cards, `[tab NAME]` sets, and annotations, in light and dark mode and at phone width.
`[button URL TEXT]` is a bordered button in the text color and `[button primary URL TEXT]` is filled with the theme's green; a button to a `.md` page gets the page's URL, and a missing page is a broken cross-reference.
`[grid]`, `[grid cards]`, and `[grid N]` lay a list or a block of `[card]` boxes out in columns, N from 1 to 6, and every grid is one column at phone width.
A `[tab NAME]` set looks and behaves like a `===` content tab set and switches with any set that shares a label.
An annotation marker is a small numbered badge, and clicking, tapping, or pressing Enter on it opens its note in a popover beside it; Escape or a click outside closes it.
With JavaScript off, and in print, the markers link to the numbered list of notes after the block.
The Copy button on an annotated code block leaves the markers out of the copied text.

A `mermaid` fence draws as a diagram in both bundled themes, in the page's color mode, and draws again when the reader switches modes.
Mermaid 13.0.0 (MIT) is bundled in the `base` theme and loads only on a page with a diagram, from the site's own static path.
Write `accTitle:` and `accDescr:` lines in the diagram to give it an accessible name and description.
With JavaScript off, the diagram source shows as text.

`[lightbox URL ALT TEXT]` shows an image that opens larger in a dialog on click or Enter, and Escape, the Close button, or a click outside closes it and puts focus back on the image.
The dialog script is bundled and loads only on a page with a lightbox; with JavaScript off, the image links to its file.
A lightbox with no alt text is reported by `bartleby lint` as `link-empty`.
The wheel and an ejected `scrivener` theme hold four more files, the Mermaid build among them (about 2.7 MB).

Errors name the file, the key path or id, and a concrete fix, in one shape: `<file>: <key path>: <message> (fix: <hint>)`.
`bartleby.yml` now rejects unknown top-level keys, unknown metadata field types, and a non-list `choices`.
Invalid YAML in `bartleby.yml`, `.authors.yml`, `theme.yml`, and page front matter is a clean error, not a traceback.
A duplicated author id is an `author_error`.
A build with no `content/` directory fails and says how to fix it.
A page that would overwrite `schema.json` or `content-index.json` is an `agent_surface_error` with exit code 1.

`--quiet` hides warnings and the text confirmation of `new`, `build`, and `generate-skill`.
`--verbose` logs per-phase progress to stderr, and the two flags cannot be combined.
`ai.skills.regenerate_on_build` rewrites the skills after `bartleby build`.
`theme.logo` and `theme.favicon` render in all three bundled themes.
They are paths relative to `static/`, or full URLs.

`llms.txt` and `llms-full.txt` use absolute URLs, and each page summary is one line.
`urls.absolute_url` is the one place that builds an absolute URL, so the sitemap, feeds, SEO tags, `llms.txt`, and `content-index.json` agree.
`schema.json` has a `theme` block with the theme name, its `extends` chain, and three feature lists: `enabled`, `implemented`, and `active`.
`active` is the intersection and is the list an agent should rely on.
The four agent files are byte-identical across builds of the same content.

Generated skills (`bartleby-write`, `bartleby-review`, `bartleby-ops`) are built from the same introspection as `schema.json`.
They list real source directories, fields, authors, taxonomy terms, the active theme and its feature split, and commands with their real flags.
Generated skills contain no placeholders.

`export --include-html` returns real rendered HTML from the build's own render path.
During that export `on_startup` receives `"export"`, and the page hooks fire.

The public reference docs (hooks, config schema, template context, CLI, theme manifest, agent output formats) were corrected against the code.
`tests/test_docs_reference.py` compares 30 surfaces in both directions, so a change to code or docs that drifts apart fails the suite.
The docs site builds on the Scrivener theme, with a corrected listing, excerpt, and tag display, and a new `errors.md` reference page.

The CI and release workflows run `just check`, the full gate: ruff, mypy over `src/` and `tests/`, pytest, and the end-to-end smoke test.
Before, neither type-checked the tests, and the release build could start before its checks finished.

`bartleby render` reports every front matter key in `metadata`: the standard fields the page sets, `title`, `draft`, and `hidden` always, the taxonomy terms, and the custom keys.
Before, it held `title`, plus `date`, `description`, and `authors` when set.
A custom key YAML reads as a number (`2026: roadmap`) is the text `"2026"` in `render` and `content-index.json`, and `build` no longer fails on such a page.
In text mode, `--format metadata` prints the path and then one `key: value` line per key, where it printed `<title> (<path>)`.
`content list` and `content get` carry `hidden` beside `draft`, and `content list` includes hidden pages.

What a hook prints goes to stderr in every output mode, in a handler and in a hook file's top level, so stdout holds only the command's result and `--output json` prints one JSON object.
Before, a hook's `print` landed in the JSON on stdout.
While any hook runs, a `print` from any thread goes to stderr, a thread the hook starts included.
A child process the hook starts still writes to Bartleby's own stdout.

### Fixed

#### Errors, JSON Output, and Silent Failures

- `bartleby validate` checks metadata after the `on_files` hooks and `template:` overrides after the `on_env` hooks, as `build` and `render` do.
  Before, it checked the files as written, so a required field an `on_files` hook fills in was an `E001` error and a template an `on_env` hook adds was an `E003` error, though the build passed.
- Any unexpected exception outside a hook is an `internal_error` with a hint to report it, the traceback on stderr, and an error object under `--output json`.
  Before, it was a bare traceback with no JSON.
- A template or shortcode expression that Python refuses (`{{ page.title + 1 }}`) is a page error with a fix, and so is a template file that is not UTF-8.
  A page, a listing intro, `bartleby.yml`, `.authors.yml`, `theme.yml`, a style guide, or an icon file that is not UTF-8 is a labeled error naming the file, and so is a value YAML cannot convert, such as the date `2026-02-30` or `!!bool maybe`, in a YAML file or `--set`.
  A broken file under `data/` is a `config_error`, and `validate` reports a `template:` override that does not load as `E003`.
  Before, most of these were tracebacks.
- An option that a Markdown extension does not take, such as `permalnk` for `toc`, or a value it refuses is a `config_error` at `markdown_extensions.<name>.config` with a fix.
  Before, it was a `KeyError` or `ValueError` traceback.
- A `--8<--` line whose file, section, or URL cannot be read is an error that names the page and a fix; before, it was a traceback.
- A null `toc_class` on `toc` drops the class; before, a page with `[TOC]` ended the build in a traceback.
- A Jinja error inside a shortcode's template is a page error that names the page, the shortcode, and the file to fix, collected with the other page errors.
  Before, an attribute of an undefined name or a syntax error in `shortcodes/<name>.html` ended the build in a Jinja traceback.
- A page without a `date` in a content type whose `url_format` uses `{date}` is a page error with a fix, collected with the metadata errors, and `validate` names the file on its `E002` line.
  Before, the build stopped at the first such page with a `ValueError` traceback.
- The errors for an empty title, a strict cross-reference, a shared asset directory, a template Jinja2 cannot load or render, and `theme compile`, and the `E003` and `E004` lines of `validate`, each carry a fix hint.
  So do the errors for an unknown `schema` target and for a missing `content get` or `render` page, which names the closest page that exists.
  A Jinja2 error in `404.html` is a `build_error`; before, it was a traceback.
- A config error's hint shows only a value or command that works as written.
  Before, the hint for an undefined taxonomy gave a bare `tags:` line the loader refuses, a wrong-typed list suggested `[a, b]` for a key with a closed set, and the hint for an unquoted `slug_format` printed `taxonomies.<name>` in place of the taxonomy's own name.
- An invalid argument (an unknown flag, an invalid choice, a port out of range) with `--output json` prints one JSON object with the code `usage_error` and exits 2, where it printed usage text on stderr.
  A command group with no command, such as `bartleby --output json theme`, prints a JSON error object too, with the help on stderr.
- A failed build with `--output json` lists every page error under `errors`, each with `file` and `message`; it reported only the first.
- `bartleby build --output json` lists every warning the build logged under `warnings`, `--quiet` included; the array was always empty.
  The `warnings` array of `bartleby validate` holds markwright's render warnings under the code `W001`; it was always empty too.
- `bartleby serve` honors the global flags: `--output json` prints the `--events` lines, and `--quiet` drops the startup and `Rebuilt` lines while errors still print.
- A rebuild in `serve` that fails in a hook or in Bartleby's own code prints its error line and then the traceback on stderr, under `--events` too.
- `bartleby serve` watches the file `authors_file` names and every directory under `markwright.icons.packs`, inside or outside the project.
  Before, it watched only `.authors.yml`, whatever the config said, and an edited icon in a site's own pack started no rebuild.
- `bartleby serve` keeps watching a theme, authors file, or icon directory outside the project after the directory is replaced or its symlink points elsewhere, and it watches a theme whose `theme.yml` failed the rebuild.
- Custom front matter keeps floats and mappings, so `version: 1.2` and `links: {repo: ...}` reach templates and `content-index.json`.
  Before, both were dropped in silence, and a `required` field that held one was reported as missing.
  A null value still means the key is absent.
- `--set plugins.<name>=false` and `config set plugins.<name> false` turn off one plugin.
- `bartleby new post` writes its title as a quoted YAML scalar, so a title with a double quote or a backslash reads back as typed and the post builds.
- `bartleby new site`, `new post`, and `new page` escape the control and line-separator characters that YAML does not take raw, such as a mis-decoded apostrophe (U+0092), so a pasted title or name no longer breaks the build.
- A title, name, or config value given on the command line that is not valid UTF-8 text is a usage error, and nothing is written.
  Before, `new` printed a traceback and left an empty page behind, and `config set` and `new page --dir` wrote a value that failed every later build.
- The `build --strict` help and the generated `bartleby-ops` skill say that the flag fails the build on unresolved cross-references, which is all it checks.
- The template context reference documents all eight `page.asset_usage` flags, with the markup that sets each one and the files it loads.
  Before, it named `uses_math` only.

#### Other Fixes

- A file beside a listing intro, such as `content/blog/cover.png` next to `content/blog/index.md`, belongs to the listing and is copied to `/blog/cover.png`.
  Before, a post in the same directory made the build fail with a shared asset directory error.
- A listing intro with `draft: true` is left off its listing unless drafts are included (`--include-drafts`, `serve`); the listing is still built, and a quoted `draft` or `hidden` value on an intro is a content error with the hint `use true or false without quotes`.
  Before, `draft` on an intro was ignored and its text was published.
  `hidden: true` on an intro has no effect and logs a warning that names the file.
- The back-to-top link renders inside `main`, so it sits in a landmark.
  Before, it sat between `main` and the footer, and an accessibility audit of a scrolled page reported it as content outside every landmark.
- A global flag given before the subcommand name is honored: `bartleby --output json validate` prints JSON, `bartleby --quiet build` prints nothing, and `bartleby --config PATH build` reads that file.
  Before, the subcommand's own copy of each flag reset it to the default, so only a flag given after the name counted.
  A flag given after the name still wins over one given before it.
- `output_dir` set to `.`, `..`, `content`, or any other directory the build reads is a `config_error` with a fix, from the file and from `--set`.
  Before, the build deleted the project before failing on the missing staging directory.
  The build itself refuses to replace an output directory that holds `bartleby.yml` or `content/`, as a last guard.
- The output swap moves the old output aside, moves the new one in, and only then deletes the old one, so a failed move leaves the previous output in place and no request lands on an empty directory.
  Before, the old output was deleted first.
- A symlinked `output_dir` keeps the link and replaces its target.
  Before, the build died on "Cannot call rmtree on a symbolic link".
- The output directory gets the mode a plain `mkdir` would under the current umask.
  Before, it was always `0700`, because the staging directory came from `mkdtemp`.
- A rebuild that fails outside the labeled errors, such as a hook file with a syntax error or a `bartleby.yml` missing mid-save, is reported with the exception's type and message and the watcher stays alive.
  Before, the watcher thread died and `serve` never rebuilt again, in silence.
  The `--events` contract holds: a `change` is always followed by a `rebuild` or an `error`.
- The dev server serves a page in any encoding and returns 404 when a page vanishes between the lookup and the read.
  Before, a Latin-1 file and a mid-swap request were each a 500 with a traceback.
- `serve --port 70000` is a usage error, and `--host ::1` binds an IPv6 socket.
  Before, the first was an `OverflowError` traceback and the second failed with a wrong port hint.
- Deleting or moving a whole directory out of the project rebuilds.
  Before, directory events were dropped.
- `build(..., dry_run=flag)` accepts a `bool` variable under mypy; only literal `True` and `False` were typed before.
- Every published page has a Markdown variant, including pages with an empty body.
  The `text/markdown` alternate link renders only when the variant exists, so `ai.markdown_variants: false` no longer leaves a link that returns 404.
- JSON-LD is `Article` for posts, `CollectionPage` for generated listing and taxonomy pages, and `WebPage` otherwise.
  Each carries `name` alongside `headline`.
- Any build or `export --include-html` `BuildError` after `on_startup` now fires `on_build_error` and then `on_shutdown`, once each.
  That includes a missing `content/` directory, metadata validation, a strict-mode cross-reference failure, and an asset collision.
  Before, some of these skipped both, so a plugin that opened a resource in `on_startup` never got to release it.
- A successful `export --include-html` fires `on_shutdown` exactly once, as a build does.
- Relative `.md` links in a listing intro (`content/{type}/index.md`) now resolve to the target page's URL.
  Before, they were left as `.md` links that returned 404.
- Excerpts no longer show literal backticks and other Markdown syntax (see the breaking change for `page.excerpt` above).
- Taxonomy pages scoped to a content type are titled by their scope ("Tags in Guides"), so they no longer look like duplicates of the global tag pages.
- A listing row for a page without a date drops the date column in `scrivener`.
- Posts with no date, author, or reading time no longer render an empty meta paragraph under the title.
- Posts and listings in both bundled themes now get the section sidebar and table of contents that pages get.
  The sidebar needs the section's pages listed under it in `nav`, because `nav` keeps a content-type directory as one link.
- With `nav.tabs`, `nav.sidebar`, `nav.section-index`, and `nav.toc-fold` all on, a section's index page keeps its table of contents in both themes: the sidebar title links to the index page and the headings fold under it.
  Before, the fold removed the right column and the sidebar printed nothing, because the index page is not repeated as a child under `nav.section-index`.
- `bartleby new site` quotes the site name for YAML, so a name with a double quote or a backslash lands in `site.title` as typed, and a failure after the directory is made removes it so a retry does not stop at "already exists".
- `schema.json` lists only the taxonomies an enabled content type uses.
  Before, a taxonomy that only a disabled type opted into appeared with no terms while its pages were not built.
- Live reload works: the injected script connects to the page's own host and port.
- A string key left null in `bartleby.yml` (`output_dir:` with nothing after it) reads as its default instead of the text `None`, so a build never writes into `None/`.
- `site.url` is validated: it must be an absolute `http` or `https` URL with a host, so the sitemap never carries `<loc>/</loc>` or a scheme-less address.
- A key written twice in one mapping is rejected with its line number, where PyYAML used to keep the second value silently; `bartleby validate` and `config set` now agree.
- A YAML date in a `config set` or `--set` value is carried as its ISO text, so `config set markwright.x 2026-01-01` no longer crashes in `json.dumps`.
- A markwright error names the config file that was loaded (`--config other.yml`) or `--set`, instead of a hard-coded `bartleby.yml`.
- One file edit triggers one rebuild.
  The watcher ignores open and close events, so the build reading its own sources no longer starts another build.
- `bartleby serve` flushes its startup line, so the URL shows up when output is piped.
- Highlighted code is colored in both bundled themes, in light and dark mode.
  The Pygments token classes under `.highlight` had no CSS, so every block rendered in one color.
  `scrivener` uses a quiet palette with one blue for keywords, and `material` uses its violet, green, orange, blue, and teal code colors.
  Every color holds a 4.5:1 contrast ratio on the code background.
- A non-integer `site.feed.limit`, `content_types.<name>.pagination.per_page`, or `dev_server.port` is a labeled error with a fix hint, from the file, `--set`, and `config set`.
  Before, `--set site.feed.limit=oops` printed a Python traceback.
- A boolean key set to anything but `true` or `false` is a labeled error.
  Before, `maybe` was read as true.
- A scalar where a list belongs is a labeled error that says a list is expected.
  This covers `theme.features`, `exclude_patterns`, `plugins`, `extra_css`, `extra_js`, `markdown_extensions`, `nav`, `content_types.<name>.taxonomies`, `content_types.<name>.feeds`, `ai.robots`, and `ai.agent_context.constraints`.
  Before, `--set theme.features=bogus` reported an unknown feature `b`, and several of these keys ignored the value without a word.
- `theme.color_mode.default` accepts only `light` or `dark`, and `site.feed.formats` and a content type's `feeds` accept only `rss` and `atom`.
  The allowed values come from the same list `config schema` prints.
- `taxonomies.<name>.slug_format` must be a string.
  `config set taxonomies.tags.slug_format '{slug}'` used to store a YAML mapping, so quote the pattern: `config set taxonomies.tags.slug_format '"{slug}"'`.
- `bartleby build` and `serve` report an unwritable project directory or output directory as a labeled error that names the directory and suggests `chmod` or `output_dir`, instead of a traceback.
  An `output_dir` on another filesystem no longer raises a traceback either.
- The docs site enables `feeds` for guides, so its feed links lead to feeds with entries.
- `bartleby lint` no longer reports a post as orphaned when its content type's listing is in `nav` or linked from a page, since the generated listing links to every post.
  A post whose listing nothing reaches is still reported, and the finding names the listing to add.
  The `--blog` scaffold lints clean.

### Dependencies

- markwright is now `>=0.5.0` (was `>=0.1.0`), and Python-Markdown is now `>=3.11.1`, the floor markwright 0.5.0 needs.
  0.3.0 added the public config API and click-to-load embeds, and 0.5.0 adds the buttons, lightbox, mermaid, icons, grid, annotation, and `[tab NAME]` extensions and the render diagnostics Bartleby reports as build warnings (see "Changed (Breaking)" for the output changes).
- The wheel is about 3.3 MB, up from about 0.7 MB, because the `base` theme now vendors the full Octicons and Lucide packs (about 1.65 MB of the growth) and the Mermaid build (about 0.95 MB compressed).
- pymdown-extensions is now `>=11.0.1` (was `>=10.0`), the first release without PYSEC-2026-3654.
  The lock resolves 12.2, which escapes quotes in highlighted code as `&quot;` and `&#39;`, which a browser renders as the same text.
- pydantic arrives as a transitive dependency of markwright 0.3.0.
- ruamel.yaml (`>=0.19.1`) is new.
  Its round-trip loader writes `bartleby.yml` without losing the comments and key order in a file you wrote by hand.
- starlette (`>=1.7.0`) and uvicorn (`>=0.54.0`) are new, for the dev server.

## [0.1.0] - 2026-10-05

### Fixed

Remediation cycle addressing 20 confirmed findings from a multi-agent code review of the v1 branch (R1 through R17 in `spec.md`; some requirements cover more than one defect). R2 through R17 (19 findings) were code or test fixes; R1 was re-verified on the project's pinned Python 3.14 and dispositioned as not-a-defect (see below).

- R1 (CLI importability) does not reproduce on Python 3.14: PEP 758 legalizes the unparenthesized `except` tuple in `linting.py`, so the CLI already imports cleanly on the pinned interpreter and `linting.py` is left unchanged. An import-health regression gate (`tests/test_import_health.py`) was added so a real future import or syntax error in any module still fails the suite.
- `bartleby theme compile` always failed on a clean machine because the release checksum map was empty.
- CLI failures could surface a raw Python traceback instead of a clean, structured error.
- `bartleby serve` now serves the configured `output_dir`, not a hardcoded `site/`, and live reload is fully wired: a watchdog observer triggers rebuilds and a WebSocket channel reloads the browser.
- Cross-references now resolve before the lint orphan pass runs, so a page linked only via a `.md` crossref is no longer reported as orphaned.
- Draft pages and their co-located assets are excluded from production output everywhere, including the previously-missed shared-directory asset path; two pages sharing a bundle directory with a co-located asset now fail the build loudly instead of guessing an association.
- JSON-LD output is valid even when a page title contains characters that could break naive string interpolation (embedded quotes, `<`, `>`, `&`).
- Icon pack defaults merge with project overrides instead of being replaced by them.
- Listing intro content (`content/{type}/index.md`) now renders as HTML instead of being dropped.
- Shortcode protection covers multi-backtick inline code spans, not just single-backtick ones.
- Shortcode discovery checks all three documented lookup locations instead of only one.
- The aggregate site-wide feed is advertised in `schema.json`.
- The `hooks/` `sys.path` insertion is scoped to the discovery loop instead of leaking into the rest of the process.
- The temporary build directory is always cleaned up, including on a failed build.
- `static_file_count` counts only files actually copied, not every candidate considered.
- The end-to-end smoke test now exercises a custom `output_dir`, a draft page with a co-located asset, and a quoted title through both a build and a serve cycle, so this class of regression fails the smoke gate again if it recurs.

## [0.1.0] - 2026-06-23

First public release. Bartleby builds Markdown content into a static site with
search, feeds, taxonomies, an LLM-readable output layer, and an agent CLI.

### Added

#### Content and rendering

- Markdown rendering via Python-Markdown, pymdownx, and do-markdown, with the
  do-markdown fence preprocessor ordered ahead of pymdownx superfences.
- YAML front matter parsing into typed dataclasses, with author resolution and
  byline support.
- Co-located page assets (Hugo-style page bundles) that follow the page output
  URL rather than the source path.
- Shortcodes via `[% ... %]` syntax backed by Jinja2 fragments.
- Cross-references: relative `.md` links rewritten to output URLs.
- Five-level template lookup cascade with per-page `template:` overrides.
- Taxonomies (global and per-content-type), listing pages, and pagination.

#### Theme

- Built-in Material-style theme with dark mode.
- Vendored Alpine.js, HTMX, and lunr.js bundles with recorded versions and
  licenses (`THIRD-PARTY-NOTICES`).
- Hybrid Tailwind pipeline: package-built CSS shipped by default, with a
  `bartleby theme compile` command that resolves, caches, and SHA-256-verifies
  the standalone Tailwind CLI. The build prefers a compiled `.bartleby/theme.css`
  with no implicit download.
- Full icon packs with build-time tree-shaking; unused packs emit zero files.

#### Output layer

- Client-side search backed by a JSON index consumed by lunr.js.
- RSS 2.0 and Atom 1.0 feeds per content type plus a site-wide aggregate feed
  (`site.feed`) with contextual auto-discovery.
- Sitemap (plus gzipped variant) and `robots.txt` with AI-crawler directives.
- SEO output: Open Graph, Twitter Card, canonical URLs, JSON-LD.
- LLM output: `llms.txt`, `llms-full.txt`, and a Markdown variant alongside
  every HTML page.
- Standalone `404.html`.
- Static agent surface: `schema.json` and `content-index.json`, with curated
  public fields, per-page alternate links, and an `ai.agent_surface` toggle.

#### Plugin system

- All 16 plugin hook events fire with the documented arguments and return-value
  semantics; `BasePlugin` exposes matching no-op methods.
- Plugin discovery from `hooks/*.py` and from `bartleby.plugins` entry points,
  merged through one registration path with priority-then-registration ordering
  and a config disable list. Hook files can import sibling helper modules.

#### CLI and agent surface

- Commands: `new site`, `new post`, `build`, `validate`, `serve`, `theme
  compile`, `schema`, `content list`, `content get`, `render`, `lint`, `export`,
  `generate-skill`.
- `--output json` on every command, with stable result shapes and exit codes.
- `build --dry-run` reports what would be written without touching the output
  directory.
- Schema introspection for content types, authors, and taxonomies (public
  author fields only).
- `lint` checks broken links, missing descriptions, and orphan pages, with
  opt-in `--check-external`.
- `export` to JSONL, JSON, and CSV; deterministic skill generation.

#### Dev server

- Live reload with full rebuild on change across all watched paths, hook and
  config reload, last-good-build retention on failure, and an `--events` JSON
  stream. Reload wiring is serve-only and absent from production builds.

#### Build semantics

- Per-page errors are collected rather than failing on the first; the existing
  output directory is left untouched on failure and replaced via an atomic swap
  on success. Config errors fail fast.
- Clean error reporting (no traceback) with `BARTLEBY_DEBUG` to re-enable
  tracebacks; `on_build_error` fires once with the collected list.
- Configurable output directory (no longer hardcoded to `site/`).
- `validate` dry-runs URL generation and checks template existence for
  `template:` overrides and cross-references.

### Project

- Licensed under MIT.
- Python 3.14+, managed with uv; ruff, mypy (strict), and pytest for quality.

[Unreleased]: https://github.com/MasonEgger/bartleby/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/MasonEgger/bartleby/releases/tag/v0.1.0
