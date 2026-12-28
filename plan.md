# Bartleby Plan: Decided Fixes

**Upcoming item:** decided fixes

This plan builds the `decided fixes` item from spec.md's Roadmap: every sentence in `## Goals` that starts `Planned (decided fixes):`.
That is 15 sentences across nine feature entries plus one bullet under Rules Every Feature Follows.
Everything else in Goals is built and out of scope.

The work falls into three packages and a final gate.
Pages and URLs makes a front matter `slug` work on the path-based default, gives a listing the files beside its intro, and warns when a static file and a built file share a path.
Hidden and Draft adds the `hidden` front matter key, puts the one decision for what is listed in one module, and gives `draft` and `hidden` a meaning on a listing intro.
Hooks and Validate sends hook output to stderr, runs the `validate` checks after the hooks, and makes the rebuild tests poll through the output swap.

## Starting Point

Verified against the tree at commit `49f8790` on branch `v0.1.2`.

1. **`slug` is read on two of three URL routes.**
   `generate_url` in src/bartleby/urls.py calls `_slug_for` under `url_format` (through `URL_PLACEHOLDERS`) and under `url_base`.
   A page with no content type, and a content type with neither key, go to `_path_to_url(page)`, which reads only `page.source_path`.
2. **An intro counts as a user of its directory.**
   `_find_associated_page` in src/bartleby/assets.py adds `asset.associated_page_source` to the directory's users and raises `AssetCollisionError` when there is more than one.
   `discover_content` in src/bartleby/content.py sets `associated_page_source` on a file beside a listing intro.
3. **The build copies static files with no path check.**
   `_emit_outputs` in src/bartleby/build.py calls `copy_static_files` and `copy_colocated_assets` after the pages and `404.html` are written, and writes the search index, feeds, Markdown variants, `llms.txt`, `llms-full.txt`, the sitemap, and the agent files after that.
   `_pages_inside_written_files` builds the set of files the build writes from `_GENERATED_FILES`, the per-type feeds, and the Markdown variants.
4. **Published is one function, and listings skip it.**
   `select_published` in src/bartleby/content_query.py returns the pages whose `draft` is false, and ten modules call it.
   `generate_listing_pages` in src/bartleby/listings.py tests `page.draft` itself.
5. **No `hidden` key exists.**
   `Page` in src/bartleby/content.py has `draft` and no `hidden`, and `STANDARD_FRONT_MATTER_FIELDS` has no `hidden` entry, so a `hidden` key in front matter is custom metadata today.
   A `draft` value that is not a boolean goes to `Page.rejected_fields`, and `_REJECTED_FIELD_TEXT` in src/bartleby/metadata.py holds its message and hint.
6. **An intro's front matter is read and dropped.**
   `read_listing_intros` in src/bartleby/listings.py calls `read_page_file` and keeps only the body.
7. **Two commands build a page's metadata map.**
   `_build_get` in src/bartleby/content_query.py holds title, date, description, authors, the taxonomy terms, and `draft`.
   `_render_metadata` in src/bartleby/cli.py holds title, date, description, and authors.
8. **One guard wraps every call into plugin code.**
   `_plugin_errors` in src/bartleby/plugins.py wraps each handler call (`PluginCollection._call`), each hook file import (`_load_hook_module`), and each plugin import (`_load_plugin_module`).
9. **`validate` checks before the shared phases run.**
   `_cmd_validate` in src/bartleby/cli.py calls `discover_content`, `validate_all_metadata`, `assign_urls`, and `_validate_template_overrides` itself, and only then calls `render_content`, which fires the hooks.
   `_filter_and_validate` in src/bartleby/build.py fires `on_files`, validates metadata, and raises one `BuildError` before `on_nav` and `on_env` fire.
10. **The rebuild test reads one response.**
    `_fetch` in tests/test_server.py raises `urllib.error.HTTPError` on a 404, and `test_run_rebuilds_when_a_path_theme_template_changes` calls it inside `_wait_for`.

## Design Decisions Carried From the Spec

- **`slug` works on every route.**
  On the path-based default it replaces the last path segment, and for an `index.md` the directory name. [D-0037] [D-0041]
- **A listing owns the files beside its intro.** [D-0038]
- **A static file and a built file on one path log one warning,** and the winner does not change. [D-0029] [D-0036]
- **`hidden: true` builds the page and leaves it off every list,** after Hugo's `build: list: never`. [D-0039] [D-0044]
- **What is built and what is listed are decided in one place,** and listings call it. [D-0040]
- **`draft: true` on a listing intro hides the intro unless drafts are included.** [D-0030]
- **`content list` and `content get` show a hidden page and mark it; `export` leaves it out.** [D-0043]
- **`render` prints every front matter key.** [D-0047]
- **Hook stdout goes to stderr in every output mode.** [D-0031] [D-0042]
- **`validate` checks metadata and templates after the hooks.** [D-0033]
- **The server keeps the swap window, and the tests poll through it.** [D-0032]

## Spec Fences Honored

- **Invariants (spec.md):** no step adds a dependency, a `pymdownx` import, a mkdocs-material alias key, or a second builder for a derived value.
  Section 2 moves the listed decision into the module that already holds the published one, which is the "one builder" rule applied.
- **Non-goals (spec.md):** no step touches build speed, parallel or incremental builds, dynamic features, hosting, or a registry.
- **Deferred (spec.md Roadmap):** no step adds a `noindex` robots meta tag, a per-content-type `hidden` default, scheduled publishing, redirects or aliases for a moved page, or a wider `--strict`.
  No step fixes a `Known gap:` sentence that stays in the spec, the disabled-type `nav` warning included.
- **Version:** Bartleby stays on 0.1.x; no step bumps the version.

## Current Status

Legend: [ ] not started, [~] in progress, [x] complete.

- [ ] Section 1: Pages and URLs (3 steps)
- [ ] Section 2: Hidden and Draft (5 steps)
- [ ] Section 3: Hooks and Validate (3 steps)
- [ ] Section 4: Final Gate (1 step)

## Section 1: Pages and URLs

**Tools:**
- Skills: python:python, content-design:diataxis, content-design:style-linting
- MCPs: none
- Linters: uv run ruff check src/ tests/, uv run mypy src/ tests/

**Batch:** urls

### Step 1: `slug` replaces the last path segment on the path-based default

**NOTE**: `generate_url` in src/bartleby/urls.py returns `normalise_url(_path_to_url(page))` for a page with no content type and for a content type with neither `url_base` nor `url_format`. `_path_to_url` drops `index.md` and otherwise swaps the last part for the file stem. `slugify` in the same module is the one slug function.

```text
1. RED: Write the URL tests first:
   - Modify tests/test_urls.py:
     - Test that a page at `docs/setup.md` with `slug: install` and no content type gets `/docs/install/`
     - Test that the same page in a content type with neither `url_base` nor `url_format` gets `/docs/install/`
     - Test that `docs/index.md` with `slug: manual` gets `/manual/`, and that `docs/setup.md` beside it keeps `/docs/setup/`
     - Test that `guides/api/index.md` with `slug: reference` gets `/guides/reference/`
     - Test that the root `index.md` with `slug: home` gets `/home/`
     - Test that `slug: "Tools & Tips"` on `docs/setup.md` gets `/docs/tools-and-tips/` (the slug passes through `slugify`)
     - Test that a page with no `slug` keeps the URL it has today, for a plain file, an `index.md`, and the root `index.md`
     - Test that `url` in front matter still wins over `slug`

2. Document the behavior:
   - Update docs/content/concepts/urls.md, the section that says what `url`, `url_base`, and `slug` change: `slug` works on every page; without `url_base` or `url_format` it replaces the last path segment, and for an `index.md` the directory name
   - Update docs/content/reference/pages/front-matter-fields.md, the `slug` row, to say the same in one sentence

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/urls.py, `_path_to_url`: when `page.slug_override` is set, the last segment of the path-based URL is `slugify(page.slug_override)`; for an `index.md` that segment is the directory name, and for the root `index.md` the URL is `/<slug>/`
   - Modify src/bartleby/content.py, `STANDARD_FRONT_MATTER_FIELDS["slug"]`: the text says the slug is the last segment of the page's URL and fills `{slug}` in `url_format`

4. RED: Add integration tests:
   - Modify tests/test_build.py:
     - Test that a built site writes `docs/install/index.html` and no `docs/setup/index.html` for `docs/setup.md` with `slug: install`
     - Test that two pages in one directory given the same `slug` fail the build with the URL collision error, and that its hint offers `slug`
   - Modify tests/test_content_query.py:
     - Test that `content list` reports the slugged URL for that page

5. GREEN: Wire up integration minimally:
   - Run `grep -rn "slug" tests/test_skills.py tests/test_docs_reference.py` and update any pin of the old `slug` field text

6. REFACTOR: keep one place that turns a page's own name into a slug; `_slug_for` and `_path_to_url` share it when that removes a repeated expression, and no helper is added for one caller

7. Update documentation: add a line under Unreleased, Changed, in CHANGELOG.md saying a `slug` on a page whose type has neither `url_base` nor `url_format` now moves the page, with one before and after URL

8. Verify meaningful test coverage of the path route and run `just check`
```

### Step 2: A listing owns the files beside its intro

**NOTE**: `_find_associated_page` in src/bartleby/assets.py inserts `asset.associated_page_source` into `users` and raises `AssetCollisionError` when `len(users) > 1`. `_destination_for` copies an asset with no page to `output_dir / asset.source_path`, and an intro at `content/<name>/index.md` makes that path `/<name>/<file>`, the listing's URL. `drop_draft_only_assets` already keeps a file whose `associated_page_source` is set.

```text
1. RED: Write the ownership tests first:
   - Modify tests/test_assets.py:
     - Test that a file beside a listing intro and one post in the same directory is copied to `<name>/<file>` in the output and raises no `AssetCollisionError`
     - Test that the same holds with two posts in that directory
     - Test that a file beside two posts and no intro still raises `AssetCollisionError` naming both posts
     - Test that a file in a post's own bundle directory below the listing directory still follows that post's URL

2. Document the behavior:
   - Update docs/content/concepts/content-organization.md, the listing intro section: a file beside the intro belongs to the listing and is served at the listing's URL

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/assets.py, `_find_associated_page`: an asset whose `associated_page_source` is set returns `None` before the directory's pages are counted, and its docstring says the listing owns the file

4. RED: Add integration tests:
   - Modify tests/test_build.py:
     - Test that a site with `content_types.blog.path: blog`, `content/blog/index.md`, `content/blog/welcome.md`, and `content/blog/pic.png` builds, and that `site/blog/pic.png` exists

5. GREEN: Wire up integration minimally (no further change expected)

6. REFACTOR: none unless `AssetCollisionError`'s docstring or the error text in `_emit_outputs` still says an intro makes a directory shared; correct that text

7. Update documentation: add a line under Unreleased, Fixed, in CHANGELOG.md

8. Verify meaningful test coverage of asset ownership and run `just check`
```

### Step 3: A static file and a built file on one path log a warning

**NOTE**: `_emit_outputs` in src/bartleby/build.py copies `static/` and the co-located assets over the rendered pages and `404.html`, then writes the search index, feeds, Markdown variants, `llms.txt`, `llms-full.txt`, the sitemap, and the agent files over whatever static file sits at their path. `_pages_inside_written_files` already builds the set of generated files from `_GENERATED_FILES`, the per-type feeds, and the Markdown variants. `write_robots_txt` takes `static_override_exists`, so `static/robots.txt` is the documented override. Warnings logged during a build reach the `warnings` array of the `build` JSON through `collect_warnings`.

```text
1. RED: Write the clash tests first:
   - Modify tests/test_build.py:
     - Test that `static/about/index.html` beside a page at `/about/` logs one warning that names `static/about/index.html` and the page's source file and says the static file won, and that the output holds the static file's text
     - Test that a co-located `index.html` beside a page logs the same warning naming the co-located file
     - Test that `static/404.html` logs one warning naming it and the 404 page, and that the static file won
     - Test that `static/sitemap.xml` logs one warning that says the generated sitemap won, and that the output holds the generated sitemap
     - Test the same for `static/llms.txt`, `static/feed.xml`, `static/schema.json`, `static/search/search_index.json`, and a static file at a page's Markdown variant path
     - Test that `static/llms.txt` logs no warning when `ai.llms_txt` is false, since the build writes no file there
     - Test that `static/robots.txt` logs no warning
     - Test that a static file at a path nothing else writes logs no warning
     - Test that the build still exits 0 under `--strict` with such a clash

2. Document the behavior:
   - Update docs/content/concepts/content-organization.md: add a Static Files section after Co-Located Assets (the page has none today; `static/` appears only in the Directory Layout tree) that says a static file or a co-located file that shares a path with a page or a generated file logs a warning that names both and says which won, and that `static/robots.txt` is the override and logs none
   - Update docs/content/reference/pages/errors.md: the page holds a Common Errors table keyed by error code and a Render Warnings From markwright table; add a short Build Warnings section after Common Errors that holds the new warning's text and its fix

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/build.py: move the set building out of `_pages_inside_written_files` into one function that returns the generated files this build writes for a config and its pages (the search index, the site and per-type feeds, the Markdown variants, `llms.txt`, `llms-full.txt`, the sitemap files, the agent files), each only when its switch is on, and have `_pages_inside_written_files` call it
   - In `_emit_outputs`, before the copies, compare the paths `static/` and the co-located assets will be written to with the page files plus `404.html` (the static file wins) and with that generated set (the generated file wins), leave `robots.txt` out, and log one warning per shared path through the module logger

4. RED: Add integration tests:
   - Modify tests/test_cli.py:
     - Test that `bartleby --output json build` on a site with `static/sitemap.xml` holds the warning in its `warnings` array

5. GREEN: Wire up integration minimally (no further change expected)

6. REFACTOR: the generated-file set has one builder; no second list of generated file names remains in build.py

7. Update documentation: add a line under Unreleased, Added, in CHANGELOG.md

8. Verify meaningful test coverage of the path comparison and run `just check`
```

## Section 2: Hidden and Draft

**Tools:**
- Skills: python:python, content-design:diataxis, content-design:style-linting
- MCPs: none
- Linters: uv run ruff check src/ tests/, uv run mypy src/ tests/

**Batch:** hidden-a

### Step 1: `hidden` is a standard front matter field

**Batch:** hidden-a

**NOTE**: `discover_content` in src/bartleby/content.py reads `draft` at the line `raw_date, raw_draft = metadata.get("date"), metadata.get("draft")`, puts a value that is not a boolean in `rejected_fields`, and sets `draft=raw_draft is True`. `_REJECTED_FIELD_TEXT` in src/bartleby/metadata.py maps each rejected field to its problem and hint. A key that is not in `STANDARD_FRONT_MATTER_FIELDS` becomes a taxonomy value or custom metadata. `_discover_pages` in src/bartleby/cli.py logs a warning per rejected value for the commands that do not validate.

```text
1. RED: Write the field tests first:
   - Modify tests/test_content.py:
     - Test that `hidden: true` sets `page.hidden` to `True` and leaves `custom_metadata` without a `hidden` key
     - Test that a page with no `hidden` key, and one with `hidden: false`, has `page.hidden` `False`
     - Test that `hidden: "true"` (a string) leaves `page.hidden` `False` and records the value in `page.rejected_fields["hidden"]`
     - Test that a null `hidden` reads as an absent key
   - Modify tests/test_metadata.py:
     - Test that `validate_standard_fields` reports a rejected `hidden` with the message `is not a boolean` and the hint `use true or false without quotes`

2. Document the field:
   - Update docs/content/reference/pages/front-matter-fields.md: add the `hidden` row (boolean, default `false`, the page is built and left off every list)
   - Update docs/content/concepts/front-matter.md: one short section on the three states, no key (live), `draft: true` (not built), and `hidden: true` (built at its URL, off every list)
   - Update docs/content/reference/pages/template-context.md, the page attribute table that `_page_attributes` in tests/test_docs_reference.py pins to `dataclasses.fields(Page)`: add the `hidden` row beside `draft`, and widen the `rejected_fields` row to say it holds a `date`, `draft`, or `hidden` value

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/content.py: add `hidden: bool = False` to `Page` beside `draft`, add `hidden` to `STANDARD_FRONT_MATTER_FIELDS` with a one-line meaning, and read it in `discover_content` the way `draft` is read
   - Modify src/bartleby/metadata.py: add `hidden` to `_REJECTED_FIELD_TEXT` with the text `draft` uses

4. RED: Add integration tests:
   - Modify tests/test_build.py:
     - Test that a build with `hidden: maybe` on one page fails with a metadata error that names the file and the hint
     - Test that a page with `hidden: true` is written to its URL
   - Modify tests/test_cli.py:
     - Test that `bartleby validate` reports that page as `E001` with the field `hidden` and the line of the key
     - Test that `bartleby content list` logs one warning for a rejected `hidden` value

5. GREEN: Wire up integration minimally:
   - Run `grep -rn "STANDARD_FRONT_MATTER_FIELDS\|standard fields" src/bartleby tests docs/content` and update every list of the standard fields the grep finds, the generated write skill's test included

6. REFACTOR: `draft` and `hidden` are read by one small expression or helper in `discover_content`, not two copies of the same four lines

7. Update documentation: add a line under Unreleased, Added, in CHANGELOG.md

8. Verify meaningful test coverage of the field and run `just check`
```

### Step 2: One module decides what is listed

**Batch:** hidden-a

**NOTE**: `select_published` in src/bartleby/content_query.py is the shared draft filter. Its callers are agent_surface.py (three), build.py (two), content_query.py (`list_content`), export.py, feeds.py, llm.py (two), schema_introspection.py, search.py, sitemap.py, and skills.py. `generate_listing_pages` in src/bartleby/listings.py tests `page.draft` itself. `_filter_and_validate` in src/bartleby/build.py passes every page to `build_taxonomies`, and `_emit_outputs` writes the sitemap from `state.published` plus the generated pages. The third agent_surface.py call is in the collision check, which must keep reading published pages.

```text
1. RED: Write the selection tests first:
   - Modify tests/test_content_query.py:
     - Test that `select_listed` returns the pages that are neither a draft nor hidden, in order
     - Test that `select_published` still returns a hidden page
     - Test that `drop_hidden` returns every page that is not hidden, drafts included
   - Modify tests/test_listings.py:
     - Test that a hidden post is not on its content type's listing, and that the listing's pagination counts leave it out
   - Modify tests/test_taxonomies.py:
     - Test that a hidden page adds no term, and that a term only a hidden page carries gets no term page
   - Modify tests/test_feeds.py, tests/test_sitemap.py, tests/test_search.py, tests/test_llm.py, tests/test_agent_surface.py, and tests/test_export.py:
     - In each, test that a hidden page is absent from that file's output (the feeds, the sitemap, the search index, `llms.txt` and `llms-full.txt`, `content-index.json`, and the export records) while a published page beside it is present

2. Document the behavior:
   - Update docs/content/concepts/front-matter.md, the section Step 1 added: list what a hidden page is left off
   - Update docs/content/reference/pages/agent-surface.md: hidden pages are in none of the four agent files and not in `export`

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/content_query.py: add `select_listed(pages)` (published and not hidden) and `drop_hidden(pages)` beside `select_published`, with a docstring on each that says which features call it
   - Modify src/bartleby/listings.py, `generate_listing_pages`: call `select_listed` in place of the `page.draft` test
   - Switch these callers from `select_published` to `select_listed`: feeds.py, sitemap.py, search.py, both calls in llm.py, export.py, schema_introspection.py, skills.py, and the `schema.json` and `content-index.json` builders in agent_surface.py; leave the agent_surface.py collision check on `select_published`
   - Modify src/bartleby/build.py: `build_taxonomies` receives `drop_hidden(pages)`, and the sitemap is written from the listed pages plus the generated ones

4. RED: Add integration tests:
   - Modify tests/test_build.py:
     - Test that a hidden page is written to its URL with its JSON-LD block, and that its Markdown variant file exists
     - Test that a link from another page to the hidden page's `.md` file resolves to its URL with no unresolved cross-reference
     - Test that a page that is both `draft: true` and `hidden: true` is not built
   - Modify tests/test_agent_surface.py:
     - Test that the four agent files are byte-identical across two builds of a site that holds a hidden page

5. GREEN: Wire up integration minimally:
   - Run `grep -rn "\.draft\b\|\.hidden\b" src/bartleby` and confirm no module outside content.py, content_query.py, and the two that set the value (`_discover_pages` in cli.py, and build.py's draft bookkeeping) tests either flag

6. REFACTOR: none beyond the above; do not rename `select_published`

7. Update documentation: add a line under Unreleased, Added, in CHANGELOG.md, and correct the sentence in CLAUDE.md under "Where Things Are Defined" if it names the published decision, so it names both functions

8. Verify meaningful test coverage of the selection and run `just check`
```

### Step 3: Hidden pages stay out of the nav and the orphan rule

**Batch:** hidden-a

**NOTE**: `build_navigation` in src/bartleby/navigation.py builds `pages_by_source` from the pages it is given; `_build_explicit_item` warns that a `.md` target with no page "is not in this build (it is a draft or excluded)"; `_auto_generate_nav` builds the automatic nav from the same pages. `link_pages` sets `previous` and `next` from `nav.pages_flat`. `_lint_orphans` in src/bartleby/linting.py reports each page that the nav and the links do not reach, and `lint_site` calls `build_navigation` when it is given no nav.

```text
1. RED: Write the nav tests first:
   - Modify tests/test_navigation.py:
     - Test that automatic navigation leaves a hidden page out, and that a directory section holding only a hidden page is not an empty section
     - Test that an explicit `nav` entry naming a hidden page's `.md` file is left out and logs one warning that names the entry and says the page is hidden
     - Test that a `dir/` nav target leaves a hidden page out of the section it expands to
     - Test that the warning for a draft or excluded target is unchanged
     - Test that after `link_pages` no page has a hidden page as `previous` or `next`, and a hidden page has neither
   - Modify tests/test_linting.py:
     - Test that a hidden page nothing links to is not an `orphaned-page` finding
     - Test that a page linked only from a hidden page is still reachable, since the link is real

2. Document the behavior:
   - Update docs/content/reference/pages/configuration.md, the `nav` section: an entry that names a hidden page is left out with a warning
   - Update docs/content/reference/pages/cli.md, the `orphaned-page` row of the lint rule table, only if its text needs the exception; run tests/test_docs_reference.py to see whether the rule table is pinned to `RULES`

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/navigation.py: `build_navigation` looks pages up through `content_query.drop_hidden`, and `_build_explicit_item` gives a hidden target its own warning text with the fix "remove `hidden` from the page or remove the entry"
   - Modify src/bartleby/linting.py, `_lint_orphans`: iterate `drop_hidden(pages)`

4. RED: Add integration tests:
   - Modify tests/test_build.py:
     - Test that a built site's rendered nav holds no link to a hidden page, in both bundled themes (name material through `tests/theme_helpers.py::material_theme()`)
     - Test that `bartleby --output json build` holds the hidden-target warning in `warnings`

5. GREEN: Wire up integration minimally (no further change expected; `link_pages` reads the nav, so it needs no edit)

6. REFACTOR: none; navigation.py tests neither `page.draft` nor `page.hidden` itself

7. Update documentation: add a line under Unreleased, Added, in CHANGELOG.md

8. Verify meaningful test coverage of the nav and orphan rules and run `just check`
```

### Step 4: `draft` and `hidden` on a listing intro

**Batch:** hidden-b

**NOTE**: `read_listing_intros` in src/bartleby/listings.py calls `read_page_file(intro_path, source)`, binds the front matter to `_metadata`, and never reads it. `_filter_and_validate` in src/bartleby/build.py calls it with `(config, state.content_dir, state.md_renderer)` and knows `include_drafts`. `DevServer` builds with drafts included. A listing with no entry in `intros` renders with no intro.

```text
1. RED: Write the intro tests first:
   - Modify tests/test_listings.py:
     - Test that an intro with `draft: true` is absent from the returned intros when drafts are not included, and present when they are
     - Test that an intro with no `draft` key, and one with `draft: false`, is present either way
     - Test that an intro with `hidden: true` is present and logs one warning that names the intro file and says `hidden` has no effect on a listing intro
     - Test that an intro with `draft: "yes"` raises a `ContentError` that names the file and carries the hint `use true or false without quotes`

2. Document the behavior:
   - Update docs/content/concepts/content-organization.md, the listing intro section: `draft: true` leaves the intro off the listing in a normal build and shows it under `--include-drafts` and `serve`; `hidden` has no effect there

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/listings.py, `read_listing_intros`: take `include_drafts` as a keyword argument, read `draft` and `hidden` from the front matter, skip a draft intro unless drafts are included, log the `hidden` warning, and raise the `ContentError` for a `draft` that is not a boolean
   - Modify src/bartleby/build.py, `_filter_and_validate`: pass `include_drafts`

4. RED: Add integration tests:
   - Modify tests/test_build.py:
     - Test that a normal build of a site with a draft intro writes the listing page without the intro text, and that `build --include-drafts` writes it with the text
     - Test that a draft intro, one post, and an image in one directory build in both modes, and that the image is at the listing's URL in both
     - Test that a link in a draft intro to a missing `.md` file is not reported in a normal build

5. GREEN: Wire up integration minimally:
   - Run `grep -rn "read_listing_intros" src/bartleby tests` and pass `include_drafts` at every call

6. REFACTOR: none

7. Update documentation: add a line under Unreleased, Fixed, in CHANGELOG.md

8. Verify meaningful test coverage of the intro rules and run `just check`
```

### Step 5: The CLI marks hidden pages, and `render` prints every key

**Batch:** hidden-b

**NOTE**: `_curated_entry` and `_build_get` in src/bartleby/content_query.py build the `content list` entry and the `content get` metadata, each ending with `draft`. `list_content` selects with `select_published`, which keeps hidden pages. `_render_metadata` in src/bartleby/cli.py builds a second, shorter map for `render`. In text mode `RenderOutput.to_text` in src/bartleby/output.py prints one line for `--format metadata`, `<title> (<path>)`. `_jsonable` in src/bartleby/agent_surface.py turns a custom metadata value into JSON-safe data for `content-index.json`.

```text
1. RED: Write the command tests first:
   - Modify tests/test_content_query.py:
     - Test that each `content list` entry carries `hidden`, `false` for a plain page and `true` for a hidden one, and that a hidden page is in the list
     - Test that `content get` metadata carries `hidden` beside `draft`
   - Modify tests/test_cli.py:
     - Test that `bartleby render PATH --format metadata --output json` on a page with `title`, `date`, `description`, `authors`, `tags: [x]`, a custom `level: 3`, a custom mapping, and `slug: s` returns a `metadata` object holding every one of those keys with its value, plus `draft: false` and `hidden: false`
     - Test that the same `metadata` object is returned under `--format html` and `--format markdown`
     - Test that a standard field the page does not set (`template`, `url`, `url_base`, `slug`, `description`, `date`) is absent from the object, while `draft` and `hidden` are always present
     - Test that the object's keys are sorted in the JSON output

2. Document the commands:
   - Update docs/content/reference/pages/cli.md: `content list` and `content get` carry `hidden`; `render` prints every front matter key in `metadata`, and in text mode `--format metadata` prints one line per key where it printed the title and the path
   - Update docs/content/reference/pages/agent-surface.md where it lists the fields of those three commands

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/content_query.py: `_curated_entry` and `_build_get` add `hidden`; add one public function that returns a page's full front matter as a JSON-safe map (the standard fields that are set, `draft`, `hidden`, the taxonomy terms, and the custom keys)
   - Modify src/bartleby/cli.py: `_cmd_render` calls that function, and `_render_metadata` is deleted

4. RED: Add integration tests:
   - Modify tests/test_output.py:
     - Test that text-mode `render --format metadata` prints one `key: value` line per key of the map, in sorted key order, with a list value joined by `, ` and a mapping value as compact JSON
     - Test that the path is still printed, on the first line

5. GREEN: Wire up integration minimally:
   - Modify src/bartleby/output.py, `RenderOutput.to_text`: in metadata mode print the path line and then one `key: value` line per key, in place of the single `<title> (<path>)` line
   - The custom values go through the converter `content-index.json` uses; move `_jsonable` to where both callers can import it without a cycle (content_query.py imports nothing from agent_surface.py today, so check the import direction with `grep -n "^from bartleby\|^import bartleby" src/bartleby/content_query.py src/bartleby/agent_surface.py` first) and keep one copy

6. REFACTOR: `_build_get` builds its map from the same function where the two overlap, so the title, date, description, authors, and taxonomy lines exist once

7. Update documentation: add a line under Unreleased, Changed, in CHANGELOG.md

8. Verify meaningful test coverage of the metadata map and run `just check`
```

## Section 3: Hooks and Validate

**Tools:**
- Skills: python:python, content-design:diataxis, content-design:style-linting
- MCPs: none
- Linters: uv run ruff check src/ tests/, uv run mypy src/ tests/

**Batch:** hooks

### Step 1: Hook stdout goes to stderr

**NOTE**: `_plugin_errors` in src/bartleby/plugins.py is the context manager around every handler call, every `hooks/*.py` import, and every installed plugin import. The dev server runs each rebuild, hooks included, on its worker thread, and prints the `--events` and `--output json` lines for `serve`.

```text
1. RED: Write the stream tests first:
   - Modify tests/test_plugins.py:
     - Test that a handler that calls `print("hi")` leaves stdout empty and writes `hi` to stderr (use `capsys`)
     - Test that a hook file whose top level calls `print` at import writes to stderr and not stdout
     - Test that a handler that writes with `sys.stdout.write` goes to stderr too
     - Test that after the handler returns, and after a handler raises, `sys.stdout` is the stream it was before the call
     - Test that a nested dispatch (a handler that triggers another event) restores stdout once, at the outer exit

2. Document the behavior:
   - Update docs/content/reference/pages/plugin-hooks.md: what a hook prints goes to stderr in every output mode, so stdout holds only the command's result; a child process the hook starts is not redirected
   - Update docs/content/concepts/plugins-and-hooks.md with one sentence that says the same

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/plugins.py, `_plugin_errors`: run the guarded block under `contextlib.redirect_stdout(sys.stderr)`, reading `sys.stderr` when the block is entered

4. RED: Add integration tests:
   - Modify tests/test_cli.py:
     - Test that `bartleby --output json build` on a site whose `hooks/h.py` prints in `on_page_markdown` leaves stdout as exactly one JSON object, with the printed text on stderr
     - Test the same for `--output json validate`, `--output json render PATH`, and `--output json lint`
     - Test that text-mode `bartleby build` prints the hook's text on stderr and its `Built` line on stdout
   - Modify tests/test_server.py:
     - Test that under `serve --output json` a rebuild with a printing hook writes only JSON lines to stdout

5. GREEN: Wire up integration minimally:
   - If the server test shows a line of the server's own output written from another thread while a hook runs can land on stderr, write those lines to the stream object the server captured at start, not through `print` to the current `sys.stdout`

6. REFACTOR: none

7. Update documentation: add a line under Unreleased, Changed, in CHANGELOG.md

8. Verify meaningful test coverage of the redirect and run `just check`
```

### Step 2: `validate` checks metadata and templates after the hooks

**NOTE**: `_cmd_validate` in src/bartleby/cli.py runs `discover_content`, `validate_all_metadata`, `assign_urls`, and `_validate_template_overrides` before `render_content`, so no hook has run. `_filter_and_validate` in src/bartleby/build.py fires `on_files`, then validates metadata and assigns URLs and raises one `BuildError` holding both kinds, before `on_nav` and `on_env` fire; `_cmd_validate` reports any `BuildError` from `render_content` as `E005`. `_validate_template_overrides` builds its own environment with `create_jinja_env(config, project_dir)`. The documented hook order puts `on_nav` before `on_env`, and docs/content/reference/pages/plugin-hooks.md and build-pipeline.md state it.

```text
1. RED: Write the validate tests first:
   - Modify tests/test_cli.py:
     - Test that a required metadata field an `on_files` hook sets on each page passes `bartleby validate`, where today it is `E001`
     - Test that a field an `on_files` hook removes is `E001` with the field name, and no line when the source file does not hold the key
     - Test that a `template:` override naming a template an `on_env` hook adds (through a loader the hook installs) passes, where today it is `E003`
     - Test that with no hooks, a missing required field is still `E001` with its field and the line of the nearest key rule in use today, a bad `url_format` date is still `E002`, and a missing template is still `E003` with the line of the `template` key
     - Test that a page with an `E001` and another page with an `E003` are both reported in one run, and that the `note` line `page bodies and cross-references are checked once metadata and URLs are valid` is printed
     - Test that a metadata failure is reported as `E001` and never as `E005`
     - Test that `on_startup` receives `validate` exactly once and `on_shutdown` fires exactly once in a run that finds an `E001`

2. Document the behavior:
   - Update docs/content/reference/pages/cli.md, the `validate` entry: metadata and `template:` overrides are checked after the hooks that can change them
   - Update docs/content/guides/posts/validate-metadata.md where it says what `validate` reads
   - Update docs/content/reference/pages/plugin-hooks.md, the paragraph on which commands fire hooks, if it says `validate` checks metadata before hooks

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify src/bartleby/build.py: `_filter_and_validate` raises a `BuildError` subclass for the metadata and URL failure that carries the metadata errors (with their fields), the URL errors, and the pages as the hooks left them; `render_content` takes a keyword that, on that failure, still creates the Jinja environment and fires `on_env` before the error leaves, and puts the environment on the error; on success `RenderedContent` carries the environment
   - Modify src/bartleby/cli.py, `_cmd_validate`: remove the direct calls to `discover_content`, `validate_all_metadata`, and `assign_urls`; call `render_content` first; build `E001` and `E002` from the new error and `E003` from `_validate_template_overrides`, which takes the environment it is given
   - Keep `files_checked` equal to the number of content pages after `on_files`

4. RED: Add integration tests:
   - Modify tests/test_plugins.py:
     - Test that `bartleby build` fires `on_env` exactly once on a site with a metadata error only when the new keyword asks for it: a failing `build` fires no `on_env`, as today
   - Modify tests/test_cli.py:
     - Test that `bartleby --output json validate` keeps the keys `valid`, `errors`, `warnings`, `files_checked`, and `note`, and that each error keeps `file`, `line`, `field`, `message`, and `code`

5. GREEN: Wire up integration minimally:
   - Run `grep -rn "E005\|unplaced_note" src/bartleby/cli.py` and confirm the `E005` branch now catches only render failures

6. REFACTOR: `_cmd_validate` holds no second copy of the metadata or URL phase; the line lookup for `E001` reads the page the error names

7. Update documentation: add a line under Unreleased, Fixed, in CHANGELOG.md, and update the sentence in CLAUDE.md that describes `validate` if it says the checks run before the render

8. Verify meaningful test coverage of the validate flow and run `just check`
```

### Step 3: The rebuild tests poll through the swap window (task)

**NOTE**: `_fetch(port, path)` in tests/test_server.py raises `urllib.error.HTTPError` for a 404, and a request that lands during the output swap gets one. `_wait_for(condition, timeout)` polls a condition. `test_run_rebuilds_when_a_path_theme_template_changes` calls `_fetch` inside its `_wait_for` lambda and fails at random. The server keeps the window by decision; this step changes tests only.

```text
1. Scope:
   - Artifact(s): tests/test_server.py, tests/server_helpers.py
   - Desired end state: no test that waits for a rebuild fails because one request landed in the swap window, and no file under src/ changes

2. Tooling:
   - Skills: python:python
   - MCPs: none
   - External: uv run pytest tests/test_server.py

3. Do the work:
   - Run `grep -n "_wait_for(" tests/test_server.py` and list every condition that fetches a page while a rebuild may be in flight
   - Add one helper beside `_fetch` that returns the body, or `None` when the response is a 404, and use it inside each of those conditions; leave `_fetch` raising for the tests that assert a 404
   - Leave `test_html_removed_between_stat_and_read_is_a_404` and `test_run_serves_static_assets_directory_indexes_and_the_404_page` as they are, since a 404 is what they assert
   - Add one test that drives the helper against a server whose output directory is missing for one request and present for the next, and asserts the waiting condition passes

4. Verify:
   - `uv run pytest tests/test_server.py -p no:cacheprovider -x -q` exits 0 on 20 runs in a row: `for i in $(seq 20); do uv run pytest tests/test_server.py -q -x || break; done`
   - `git diff --name-only -- src/` prints nothing for this step

5. Document:
   - CHANGELOG.md: none, since no behavior changes
   - CLAUDE.md, the Dev server paragraph: add one sentence that a request during the output swap gets a 404 by decision and the rebuild tests poll through it
```

## Section 4: Final Gate

**Tools:**
- Skills: python:python, content-design:diataxis, content-design:style-linting
- MCPs: none
- Linters: uv run ruff check src/ tests/, uv run mypy src/ tests/

**Batch:** closeout

### Step 1: Final gate for decided fixes (task)

**NOTE**: spec.md holds 15 sentences that start `Planned (decided fixes):`. The archive fold-in removes the prefixes after this plan converges; this step does not edit spec.md.

```text
1. Scope:
   - Artifact(s): CHANGELOG.md, CLAUDE.md, README.md, docs/content/, .ai-sessions/notes.md
   - Desired end state: every `Planned (decided fixes):` sentence in spec.md is true of the code, the docs describe what was built, and the gate is green

2. Tooling:
   - Skills: python:python, content-design:diataxis, content-design:style-linting
   - MCPs: none
   - External: just check, uv run bartleby build, uv run bartleby lint

3. Do the work:
   - Run `grep -n "Planned (decided fixes)" spec.md` and, for each of the 15 sentences, name the test that holds it; where no test does, write one; where the code differs from the sentence, record a deviation in .ai-sessions/notes.md and do not edit spec.md
   - Run `grep -rn "hidden" docs/content/` and confirm front-matter.md, front-matter-fields.md, agent-surface.md, cli.md, configuration.md, and content-organization.md agree on what a hidden page is left off
   - Read the Unreleased section of CHANGELOG.md and merge the lines this plan added into Added, Changed, and Fixed with no duplicate
   - Update CLAUDE.md: the facts this plan changed (the `slug` rule, `select_listed` and `drop_hidden` in content_query.py, the hook stdout redirect in `_plugin_errors`, the path clash warning, and where `validate` runs its checks)
   - Build the docs site with `(cd docs && uv run bartleby build --strict)` and lint it with `(cd docs && uv run bartleby lint)`; both exit 0 with zero findings
   - Build the plain scaffold and the `--blog` scaffold in a temporary directory and confirm neither logs a warning

4. Verify:
   - `just check` exits 0

5. Document:
   - .ai-sessions/notes.md: one deviation entry per sentence the code does not match, or none
```

## Implementation Guidelines

- **The spec is the contract.**
  Each step builds one or more `Planned (decided fixes):` sentences; where a step and the sentence differ, the sentence wins and the executor records the difference as a deviation in `.ai-sessions/notes.md`.
- **One decision for draft and hidden.**
  `select_published`, `select_listed`, and `drop_hidden` in src/bartleby/content_query.py are the only places that read `page.draft` or `page.hidden` to choose pages.
  A feature that needs a different cut asks for a fourth function there; it does not test the flags itself.
- **One builder per derived value.**
  No step adds a second metadata map, a second list of generated files, a second slug rule, or a second copy of the metadata and URL phase.
- **No helper for one caller.**
  Extract a function only when a second caller exists or the step names it.
- **Read before you edit.**
  Each NOTE names the functions as they stood at `49f8790`; read the function in full before changing it, and build against what the code does when it differs from the NOTE, recording a deviation.
- **Warnings are log lines.**
  Each new warning goes through the module logger, so it prints as `WARNING: <message>` on stderr and reaches the `warnings` array of the `build` JSON; none fails a build, `--strict` included.
- **Named errors, raised `from` the original.**
  A new error is built by `errors.format_error` and carries a concrete fix hint; `tests/test_errors.py` refuses one without.
- **Determinism holds.**
  Any new JSON field is sorted and carries no timestamp, and the four agent files stay byte-identical across builds.
- **Docs move with the code.**
  Each step updates the docs pages it names and adds one CHANGELOG.md line under Unreleased; tests/test_docs_reference.py pins the reference pages to the code, so run it after a docs edit.
- **Prose that quotes a number is pinned.**
  Prefer not adding a module under `src/bartleby/`; a step that does updates the module count in README.md, CLAUDE.md, and spec.md's quoted phrase through the test that pins it.
- **Accessibility holds.**
  The docs and both scaffold shapes stay at zero `bartleby lint` findings in both themes.
- **Run the gate in the foreground.**
  Run `just check` in the foreground and wait for it; start no background process and leave none running.
- **Fix rounds stay small.**
  A fix round changes what the finding names and adds no behavior nobody asked for.
- **TDD for Feature steps:** failing test first, minimal code, refactor; test Bartleby's logic, never argparse, Jinja, PyYAML, or markwright internals.
- **Task steps** carry literal Scope/Tooling/Do/Verify/Document instructions, and a Task step that touches Python writes its test first inside "Do the work".
- **The gate is `just check`** (ruff, mypy strict over src/ and tests/, pytest, e2e smoke).
  Hold every diff to it.
- **spec.md is fenced.**
  No step edits spec.md; the plan's archive fold-in removes the `Planned (decided fixes):` prefixes after the plan converges.
- **Code style (CLAUDE.md):** ABOUTME headers, strict typing (`Any` only at the YAML boundary), single responsibility, validate at boundaries only, no impossible-scenario handling, evergreen names, preserve comments.
  Load the `python` skill before writing Python.
- **Writing hard rules** apply to docs, comments, commit messages, CHANGELOG, and error text: no em or en dashes, no banned words, straight quotes, one sentence per line in committed Markdown, Title Case headings.
- **Scope discipline.**
  No `noindex` tag, no per-type `hidden` default, no scheduled publishing, no redirects, no wider `--strict`, no `Known gap:` fix outside this item, no version bump, and no new dependency.
- **Git workflow (CLAUDE.md):** never commit to main; work on `v0.1.2`.
  Commit only when Mason asks or inside the `/goal` run he starts, with `git commit -S -F commit-msg.md` and no attribution trailer.
  `commit-msg.md` stays gitignored, never staged.

## Success Metrics

The plan is done when every `Planned (decided fixes):` sentence in spec.md is true of the code:

1. A front matter `slug` moves a page on the path-based default, a file beside a listing intro is served at the listing's URL, and a static file that shares a path with a built file logs a warning that names both and says which won (Section 1).
2. `hidden: true` builds a page at its URL and leaves it off the nav, listings, taxonomy pages, previous and next links, feeds, the sitemap, search, `llms.txt`, `llms-full.txt`, `content-index.json`, and `export`; `content list` and `content get` show it and mark it; a draft intro is off its listing unless drafts are included; `render` prints every front matter key; and no module outside content_query.py chooses pages by `draft` or `hidden` (Section 2).
3. A hook's output is on stderr in every mode and stdout holds one JSON object under `--output json`; `validate` passes a field `on_files` supplies and a template `on_env` adds; and the rebuild tests pass 20 runs in a row (Section 3).
4. `just check` is green, the docs build strictly and lint at zero findings, and CHANGELOG.md and CLAUDE.md describe the result (Section 4).
