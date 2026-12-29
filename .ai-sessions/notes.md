## Deviations

### Section 1, Step 1

- Plan said: add the slug tests and update any pin of the old `slug` field text.
- Deviated: the existing `taxonomy-index` case of `test_collision_with_a_generated_page_names_it` now expects the hint to offer `slug` or `url` for `tags/index.md`, since a `slug` on that page now moves it.
- Impact: the collision hint offers `slug` on every path-based page; no code beyond `_path_to_url` changed for it.

### Section 1, Step 3

- Plan said: compare the paths `static/` and the co-located assets will be written to before the copies, in `_emit_outputs`.
- Deviated: the co-located destinations come from `assets.colocated_destinations`, split out of `copy_colocated_assets` (its second caller is the new `_warn_on_shared_output_paths` in build.py), and `_destination_for` now returns a path relative to the output.
- Impact: one rule places a co-located asset for both the copy and the warning; the shared directory error is raised from that function, before any copy.
