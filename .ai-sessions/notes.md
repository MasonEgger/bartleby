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
