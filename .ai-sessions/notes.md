## Deviations

### Section 1, Step 1

- Plan said: add the slug tests and update any pin of the old `slug` field text.
- Deviated: the existing `taxonomy-index` case of `test_collision_with_a_generated_page_names_it` now expects the hint to offer `slug` or `url` for `tags/index.md`, since a `slug` on that page now moves it.
- Impact: the collision hint offers `slug` on every path-based page; no code beyond `_path_to_url` changed for it.

### Section 1, Step 3

- Plan said: compare the paths `static/` and the co-located assets will be written to before the copies, in `_emit_outputs`.
- Deviated: the co-located destinations come from `assets.colocated_destinations`, split out of `copy_colocated_assets` (its second caller is the new `_warn_on_shared_output_paths` in build.py), and `_destination_for` now returns a path relative to the output.
- Impact: one rule places a co-located asset for both the copy and the warning; the shared directory error is raised from that function, before any copy.

### Section 2, Step 1

- Plan said: read `hidden` the way `draft` is read, and warn about a rejected value in the commands that do not validate.
- Deviated: `_discover_pages` in cli.py also sets `page.hidden = True` for a rejected `hidden` value, the way it sets `draft` for a rejected `draft` value, and the front matter fields reference says so.
- Impact: `export`, `schema taxonomies`, and `generate-skill` never list a page whose `hidden` value they cannot read; tested in `test_page_with_an_unreadable_hidden_value_is_never_listed`.

### Section 2, Step 2

- Plan said: `build_taxonomies` receives `drop_hidden(pages)` in `_filter_and_validate`.
- Deviated: `_check_url_collisions` also passes `drop_hidden(built)` to its own `build_taxonomies` call, so the draft-collision recheck sees the same term pages the build makes; the sitemap call in `_emit_outputs` passes `select_listed(state.published)`, though sitemap.py filters with `select_listed` itself.
- Impact: a term only a hidden page carries makes no term page in either check.

### Section 2, Step 4

- Plan said: `read_listing_intros` reads `draft` and `hidden` from the front matter and raises the `ContentError` for a `draft` that is not a boolean.
- Deviated: content.py's `_boolean_field` is now the public `read_boolean_field`, which the intro reader calls; the intro's `Page` carries `draft`, the skip goes through `select_published`, and the error text comes from `metadata.validate_standard_fields`, so the hint is the one `draft` gives on a page.
  A `hidden` value that is not a boolean is the same content error, since spec.md makes it a metadata error on every file.
- Impact: no second copy of the flag rule or the error text; a published page's link to a draft intro's file is unresolved in a normal build, as a link to any draft is.

### Section 2, Step 5

- Plan said: move `_jsonable` where both callers can import it, and print the path line first in text mode.
- Deviated: the converter is the public `content_query.jsonable` (content_query imports nothing from agent_surface.py), the text-mode first line is the path alone, and `content get` picks its spec fields (`title`, `date`, `description`, `authors`, `draft`, `hidden`, and the taxonomy terms) out of `page_front_matter`, so it gains no custom keys.
- Impact: agent-surface.md has no `render` section, so only cli.md describes the `render` map.

### Section 3, Step 1

- Plan said: write the server's own lines to the stream the server captured at start, if the server test shows they can land on stderr.
- Deviated: the test showed it (an `on_serve` hook that holds the loop thread sent the worker's `change` and `rebuild` events to stderr), so `DevServer` keeps the stdout it had at construction and `_print_line` writes every stdout line through it: the events, `Rebuilt`, the output directory change, the startup summary, and the Tailwind hint.
- Impact: a hook running on one thread never moves the server's lines written from another; stderr lines still go through `sys.stderr`.

### Section 3, Step 2

- Plan said: a `BuildError` subclass for the metadata and URL failure carries the environment, and `_cmd_validate` builds `E003` from it.
- Deviated: the subclass is `PagePlacementError`, and `UrlCollisionError` is now one of them (it carries the pages and, under `env_on_failure`, the environment), and a body that fails to render raises `PageRenderError(BuildError)` with the pages and the environment.
  Without both, a page with a missing `template:` would no longer be `E003` in a run that also finds a shared URL or an `E005`, which it was before; `files_checked` on an `E005` run also counts the pages, as before.
  `_cmd_validate` looks up a front matter line through `_front_matter_line`, which gives no line for a page an `on_files` hook added with no file on disk.
- Impact: `E003` and `files_checked` keep their behavior on every failing path; a missing `content/` directory is still one `E005` with 0 files checked.

### Section 3, Step 1 (redirect)

- Plan said: run the guarded block under `contextlib.redirect_stdout(sys.stderr)`.
- Deviated: `_plugin_errors` enters `_StdoutRouter.to_stderr()`, which points `sys.stdout` at stderr when the first block opens and puts the replaced stream back after the last, by count, for every thread.
  `redirect_stdout` restores by stack, so an `on_serve` hook that ended while a rebuild hook ran on the worker let the worker's print reach stdout and left `sys.stdout` pointed at stderr.
- Impact: a thread a hook starts prints on stderr too, and while any hook runs another thread's print does as well; the server's own stdout lines go through `_print_line` to the stream it held at construction, so they stay on stdout.
  `test_overlapping_hooks_on_two_threads_route_each_print` and `test_print_from_a_thread_a_hook_starts_goes_to_stderr` cover both.

### Section 4, Step 1

- Plan said: name the test that holds each of the 15 `Planned (decided fixes):` sentences, write one where none does, and record where the code differs from a sentence.
- Deviated: two sentences had no test of their claim, so `test_no_module_outside_content_query_reads_the_hidden_flag` (spec.md line 182, the one place) and `test_slugged_path_does_not_depend_on_the_site_address` (line 377, the same path under `serve` and `build`) were added; every other sentence already had one.
  The hook sentence (line 899) says what a hook writes goes to stderr; the code also sends every other thread's writes to stderr while any hook block is open, and the dev server keeps its own lines on stdout through `_print_line`.
  The `render` sentence (line 783) names no text layout; text-mode `render --format metadata` prints the path and then one sorted `key: value` line per key.
  build.py still reads `page.draft` twice outside content_query.py, for `draft_sources` (the drafts a published page may not link to) and for a draft placed at an agent file; neither chooses what is built or listed, and both predate this plan.
- Impact: the archive fold-in should word line 899 as "while any hook runs, a write to `sys.stdout` from any thread goes to stderr" and may add the text layout to line 783; no code changed for either.

## Owner Items

- src/bartleby/plugins.py (simplify-dropped, decision): While a hook runs, a print from a thread outside any hook goes to stderr too, where the per-thread version left it on stdout. The last validator pass upheld the drop: the dev server writes its own lines to the stdout it holds from construction, so they stay on stdout.
- src/bartleby/urls.py:181 (slug.empty, decision): A `slug` that slugifies to nothing (`!!!`) puts the page at its parent directory's URL with no message, as `{slug}` already does under url_base. The spec does not say whether that is an error, a warning, or a fall back to the file name.
- src/bartleby/build.py (static-colocated.shared-path, decision): With static/robots.txt and content/robots.txt both present, the output holds the co-located file and nothing is logged. spec.md covers only build-written files; it does not say whether a static and co-located clash warns.
