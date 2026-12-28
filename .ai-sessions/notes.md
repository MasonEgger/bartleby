## Deviations

### Section 1, Step 1

- Plan said: `_cmd_new_post` writes its title as `json.dumps(args.title, ensure_ascii=False)`, the form `_cmd_new_page` uses, and no helper is extracted.
- Deviated: `new site`, `new post`, and `new page` share `_yaml_quoted` in src/bartleby/cli.py, which takes that JSON string and also escapes DEL, the C1 controls, U+2028, U+2029, U+FFFE, and U+FFFF.
  `main` refuses any command-line argument that is not valid UTF-8 text with a usage error, before the command runs.
- Impact: those characters used to break the build or read back as a space, and any valid UTF-8 title now round-trips as the spec sentence says; every other title keeps the bytes the plan's form writes.
  A path argument whose name is not UTF-8, such as `--config`, is refused too.

### Section 2, Step 1

- Plan said: `resolve_path` learns that a key under `plugins` is open, and the file walk raises the unknown-key error the top-level check raised.
- Deviated: the walk calls `resolve_segments`, the part of `resolve_path` after the split, because a content type or metadata name in the file may hold a dot.
  `plugins` joins `DOTTED_KEY_SECTIONS`, so `--set plugins.acme.feed=false` names one plugin.
  The hints for the keys refused by name (`theme.palette`, `theme.font`, `theme.color_mode.toggle`, `ai.skills.analyze_content`, `ai.skills.include_examples`) moved from the parse helpers into `_REMOVED_KEYS` in src/bartleby/config_schema.py, since the walk now meets those keys first.
  A mapping under a string key is `must be a string`.
- Impact: `_TOP_LEVEL_KEYS` is gone, and tests/test_docs_reference.py pins the schema's top-level keys to the `BartlebyConfig` fields instead.
  `--set theme.palette.primary=x` gives the same hint as the file.

### Section 2, Step 3

- Plan said: `_resolve_field` and `_format_url` read one public constant of placeholder names.
- Deviated: the constant, `URL_PLACEHOLDERS` in src/bartleby/urls.py, maps each name to the function that fills it, and `_resolve_field` is gone.
  `_format_url` parses the format once with `string.Formatter`, `{date:...}` included, where a regex handled the date first.
- Impact: the accepted names and the resolved names cannot differ, and `{{date}}` is literal text, which config accepts and the old two-pass parse failed on.

### Section 2, Step 4

- Plan said: check `(content_dir / target).is_file()`, and keep the two list walks of `_build_explicit_nav` and `_build_explicit_item`.
- Deviated: the target is compared as text with the `.md` paths under `content/`, the list the hint needs anyway.
  One walk, `_build_explicit_nav`, builds the top level and each section, and an entry that is not a mapping (`- index.md`) is left out with a warning at both levels.
  `RenderedContent` carries the build's `nav`, and `lint_site` takes it.
- Impact: `./about.md` and a different letter case are errors on every file system instead of a false "not in this build" warning.
  A bare top-level entry used to end `build` in an `AttributeError`, which `validate` would now have shared.
  `lint` resolves the nav once, so each nav warning prints once.
- Interim, done in Section 4, Step 2 (both are deleted, and the build's phases raise the error): `_cmd_validate` calls `build_navigation` itself, and lets its `ConfigError` go when a plugin or project hook handles `on_startup`, `on_config`, `on_pre_build`, or `on_files` (every event the build fires before it builds the nav), because `validate` does not run hooks yet and one of those may supply the page or the nav.
  When Section 4, Step 2 moves `validate` onto the build's phases, delete both the direct `build_navigation` call and that `try`/`except` in src/bartleby/cli.py; the build's own phases then raise the error.
  Keep `test_validate_accepts_a_nav_that_a_hook_makes_valid` in tests/test_cli.py.

### Section 2, Step 5

- Plan said: change a nav partial only if it prefixes or rewrites `item.url`; none does.
- Deviated: `first_url` in nav_macros.html returns the first page or listing URL at any depth, and an external URL only when the section holds no other.
  A URL `urlsplit` cannot parse is a `ConfigError`.
- Impact: a section's header link still opens its first page, as themes.md says, and a malformed URL is not a `ValueError` traceback.

### Section 2, Step 6

- Plan said: `curate_page_fields` is the only non-template reader of `page.custom_metadata`.
- Deviated: the check is false.
  src/bartleby/seo.py (`image`), crossrefs.py (`intro_content`), templates.py (`taxonomy_name`), build.py (the page kinds), and metadata.py read it too.
  Each tests the type or value it reads, so none needed a change, and `content-index.json` is still the one JSON output with custom fields.
  A null inside a mapping is dropped like a top-level null, and `_jsonable` writes NaN and infinity as the strings `nan` and `inf`.
- Impact: `content-index.json` stays valid JSON for every float YAML can hold.

### Section 3, Step 1

- Plan said: record a `date` string that is not ISO and a `draft` that is not a boolean on the page, and report them in `validate_page_metadata`.
- Deviated: `Page.rejected_fields` also takes a `date` of another type (`20261224`, a list), which used to be dropped in silence.
  `parse_front_matter` loads with a `SafeLoader` subclass that keeps an impossible date (`2026-02-30`) as text, because PyYAML raises a `ValueError` for it during discovery.
  A null `date` or `draft` reads as an absent key, the rule custom metadata follows.
  The commands that read pages without validating them (`content list`, `content get`, `render`, `export`, `schema taxonomies`, `generate-skill`) go through `_discover_pages` in src/bartleby/cli.py, which logs one warning per rejected value and sets `page.draft` to `True` when the `draft` value was rejected.
- Impact: a page with `draft: "true"` stays hidden from those commands, `--quiet` included, while discovery leaves `page.draft` as `False` so the build and `validate` still reach the error.

### Section 3, Step 2

- Plan said: the URL phase raises its own `BuildError` after metadata validation, and `_validate_urls` reports each problem.
- Deviated: the spec sentence says the error is "collected with the metadata errors", so one `BuildError` holds both.
  `assign_urls` in src/bartleby/build.py wraps `generate_all_urls` for `build`, `validate`, and `render`, and `_validate_urls` is gone.
  A page whose `date` was rejected gets that one error and no second one for the missing date.
  `generate-skill` places no pages, since no skill holds a page URL.
- Impact: `render` reports a dateless page as `build_error`; `content list`, `content get`, and `export` without `--include-html` place one page at a time and report it as `content_error`.

### Section 3, Step 3

- Plan said: catch `TemplateNotFound` first, then `TemplateError`, around `get_template` and `render`.
- Deviated: the "unknown shortcode" branch covers `get_template` only, since a `TemplateNotFound` from `render` is a missing include inside a fragment that exists.
- Interim, done in Section 4, Step 2 (a shortcode failure is an `E005` error): `_validate_crossrefs` still skips a page on `ShortcodeError`, so `validate` passes a site whose fragment has a Jinja error until it reports `E005`.

### Section 3, Step 4

- Plan said: the guard wraps each handler call, `_load_inputs` sets `passthrough`, and `_pair_failure_hooks` skips re-firing the event that failed.
- Deviated: the same guard also covers loading a hook file or an installed plugin, with `import` in place of the event.
  `load_plugins` in src/bartleby/build.py builds the collection for the build, `on_serve`, and `validate`, and also sets `project_dir`, which the hook's name is relative to.
  `on_startup` and `on_post_build` now run inside `_pair_failure_hooks` and the final `on_shutdown` runs after it, so neither failure event can be dispatched twice and no skip is needed.
  src/bartleby/server.py reads `LABELED_ERRORS` from build.py, and a failed rebuild prints the traceback of a hook failure or an unlabeled exception after its error line.
- Impact: a broken hook file is not blamed on Bartleby as an `internal_error`.
  A `BuildError` from the output swap fires `on_build_error` and `on_shutdown`, as the spec sentence for `on_build_error` says.
- Plan said: `_pair_failure_hooks` handles `PluginError` beside `BuildError`, and `except Exception` is allowed in four places.
- Deviated: `_pair_failure_hooks` is a fifth place, because the spec says `on_shutdown` fires once at the end of every run that fired `on_startup`, and D-0025 fires both events for an `internal_error`.
  It fires the two events and re-raises the original exception unchanged.
  The plugin guard also catches `SystemExit`, and `BuildError` refuses an empty list.
- Impact: `on_build_error` can receive any exception, and a hook can no longer end a build or the rebuild thread in silence.

### Section 3, Step 5

- Plan said: the hint says this is a bug in Bartleby.
- Deviated: the hint says so "unless your own files, permissions, or network caused it", because an unreadable content file takes this path.
  The render and template loops in src/bartleby/build.py and `DevServer.rebuild` no longer catch a bare `ValueError`, and printing the result happens inside the `try` in `main`.
  A Python exception that a template's own code raises, or a template that is not UTF-8, is a `jinja2.TemplateError` through `template_errors` in src/bartleby/templates.py, for page templates, `404.html`, shortcode fragments, and `validate`.
  That departs from Section 3, Step 3, which sent every non-Jinja exception from a fragment to `internal_error`; one from a Python function the fragment calls, a filter a hook registers included, still goes there.
- Impact: a `ValueError` from a bug keeps its traceback, and a template author's mistake is a page error with a hint and no traceback, as the spec sentence says.

### Section 3, Step 6

- Plan said: three messages gain a hint.
- Deviated: the table test and the search for sites without `hint=` also found the template page errors, the `404.html` template (a Jinja error there was a traceback), the `validate` `E003` line, and every `ThemeCompileError`, whose `hint` is now a required argument.
  A second test reads the package's source and fails on a labeled error built from literal text with no hint.
  Every file the author writes that is not UTF-8, or that holds a value YAML cannot convert (`2026-02-30`, `!!bool maybe`), is a labeled error naming the file, through `describe_value_error` in src/bartleby/errors.py; `_template_sources` and a `pyproject.toml` skip such bytes, since neither needs them.
- Interim, done in Section 5, Step 4 (the three errors carry hints, and the test covers `UsageError`): the three Agent Surface usage errors have no hint until then, and that test leaves `UsageError` out.

### Section 4, Step 1

- Plan said: `render_content` runs the phases as they are, and removes the empty staging directory after them.
- Deviated: `_create_staging_dir` in src/bartleby/build.py is split out of `_filter_and_validate`, and only `build` calls it.
  `RenderedContent` gains `markdown`, `diagnostics`, and `crossref_errors`, and drops a cross-reference error that repeats the same file and target.
- Impact: `render` and `validate` still work in a project directory they cannot write to, and `lint` and `export --include-html` now do too.
  `render` validates the site, so it left the group in Section 3, Step 1 that warns about a rejected `date` or `draft`: such a page is a `build_error`, and a rejected `draft` still publishes nothing.
  With `include_drafts`, a published page's links resolve against the pages a normal build holds, and only a draft's links reach drafts, so `render` prints the build's href and `validate` agrees with `build --strict`.
  `--format markdown` prints the source after `on_page_markdown` handlers too, since that is what the build renders.

### Section 4, Step 2

- Plan said: put a note in the output that cross-references are checked once metadata and URLs are valid.
- Deviated: the note is `ValidateOutput.note`, a last `note:` line in text and a `note` key in JSON that is absent when every check ran.
  A second note covers `E005`, because the build collects cross-references only after every page renders.
- Impact: a site with one failing page does not look free of broken links.
  Any `BuildError` from the shared phases, a missing `content/` directory included, is an `E005` error, where `validate` used to pass with 0 files.

### Section 4, Step 3

- Plan said: one search in src/bartleby/content.py finds the line for `E001`, `E003`, and `E004`.
- Deviated: `source_line` searches the body and `_Source.line_of` calls it, while `front_matter_key_line` reads a key's position from the YAML parser, since `page.raw_content` holds no front matter and a text search for `tier:` also finds `frontier:` or a nested key.
  The link search looks for the target after a link opener (`](`, `]: `, a quote), so `a.md` does not match `data.md`.
  Render warnings carry the code `W001`, which the plan leaves open.
  A fixture in tests/conftest.py gives each test its own CLI log handler, because `validate` and `render` now log warnings and the handler kept a stream pytest had closed.
- Impact: a link that a hook or a shortcode wrote has no line rather than a wrong one.

### Section 5, Step 1

- Plan said: `error(message)` raises `UsageError(message)`, and the scan looks for `--output json` and `--output=json`.
- Deviated: it raises `ArgumentUsageError`, a `UsageError` that carries the parser, so text mode prints that parser's own usage block through argparse.
  The scan also reads an abbreviation argparse accepts (`--out json`) and stops at `--`, and the last valid value wins.
  `bartleby`, `new`, `content`, `theme`, and `config` with no command after them, under `--output json`, print an error object on stdout and the help on stderr.
- Impact: those five used to print help text on stdout in JSON mode; they still print the top-level help and exit 1, as the spec sentence says.

### Section 5, Step 3

- Plan said: `BuildOutput.to_text` leaves out the absent `file` and `code` of each warning it prints.
- Deviated: `to_text` prints no warnings, since `from_result` now fills them and each one is already a `WARNING:` line on stderr.
  `collect_warnings` in src/bartleby/build.py is public, and `_cmd_build` also wraps the skill step of `ai.skills.regenerate_on_build` in it.
- Impact: the text of `build` and `serve` is unchanged, and the JSON holds a warning about a draft that only the skill step reads.
  A `--dry-run` result still has no `warnings` key, because the spec lists its keys without one.
- Plan said: `except Exception` is allowed in four places only.
- Deviated: `_WarningCollector.emit` in src/bartleby/build.py is one more, around `record.getMessage()` alone, and it only calls `handleError`, as `logging.StreamHandler.emit` does.
- Impact: a hook's log call whose arguments fail to format in any way prints its traceback on stderr and does not end the build.

### Section 5, Step 6

- Plan said: `--events` with `--output text` is unchanged.
- Deviated: its stdout is unchanged, but a rebuild that fails in a hook's or Bartleby's own code now also prints `error: <path>: <message>` on stderr before the traceback.
  Events mode used to print the traceback alone there, and D-0025 wants the labeled line and the traceback on stderr every time.
- Impact: `serve --quiet` also drops the `Output directory changed` line, which the plan does not name, since it only confirms progress.

### Section 6, Step 1

- Plan said: when the stem is `index`, `_slug_for` uses the parent directory's name.
- Deviated: `_slug_for` and the `URL_PLACEHOLDERS` functions also take the page's content type, because an `index.md` directly in the type's `path` keeps the slug `index`, and only the type knows its `path`.
- Impact: none outside src/bartleby/urls.py; config reads the placeholder names only.

### Section 6, Step 2

- Plan said: discovery skips the intro file, and `_read_intro_content` reads it from one shared path rule.
- Deviated: the rule is `listing_intro_source` in src/bartleby/content.py, since listings.py imports content.py.
  `read_listing_intros` in src/bartleby/listings.py replaces `_read_intro_content` and returns each intro as a `Page` that is in no page list, and `generate_listing_pages` takes those.
  Skipping the file alone would have broken every `[x](blog/index.md)` link, dropped the intro's render warnings and lint findings, lost the line of its broken links in `validate`, and made a page linked only from an intro an orphan.
  A `blog/` nav target and the automatic nav keep the listing when the type's `path` is elsewhere or it has no published post.
  A file beside the intro names it in `ColocatedAsset.associated_page_source`, so a draft or a post in the same directory does not take it.
- Impact: `RenderedContent.intros` is new, and `lint_site` takes it.
  `render` and `content get` no longer accept the intro's path.

### Section 6, Step 3

- Plan said: key terms by slug.
- Deviated: the key is the slugified value before `slug_format`, as the spec sentence words it, so a `slug_format` without `{slug}` is a URL collision and does not merge every term.
  A page that spells one term twice gets one link to it.
- Impact: `C` and `C++` share the slug `c`, so they are one term; docs/content/concepts/taxonomies.md says so.

### Section 6, Step 4

- Plan said: the hint names `slug` or `url`, and pages group by `output_url`.
- Deviated: the hint offers `slug` only when a new slug moves the page, and a collision between generated pages gets a config or term change instead.
  Pages group by the file they are written to, so `/tags//`, the URL of a term with no letters or digits, collides with `/tags/`.
  The build raises `UrlCollisionError`, a `BuildError`, which `validate` catches as `E002`.
- Impact: a URL shared only because of a draft fails `build --include-drafts` and `validate`, while `render` still prints the page, as a normal build does.

### Section 7, Step 1

- Plan said: `watch_theme` becomes one method called where `watch_theme` is called now, and every site icon pack directory is watched.
- Deviated: `DevServer.rebuild` also calls it, before the build, with the config on disk.
  A path inside the output, and a directory that holds the project or its output, is not watched.
  An outside path also gets watches on the directories above it, up to the one that holds the project, and `config._parse_markwright` keeps symlinks in a pack directory.
  The method is `watch_config_paths`, and the entries it records are the public attribute `config_entries`.
- Impact: when `authors_file` moves to a file that fails the rebuild, fixing that file starts the next one.
  A replaced directory or a relinked symlink is followed too.
  A pack of `.`, `..`, or `site/icons` does not rebuild without end, because each build writes files there; docs/content/reference/pages/cli.md says so.

### Section 7, Step 2

- Plan said: every `Planned (gap cleanup):` sentence in spec.md is true of the code.
- Deviated: "a user's mistake never prints a traceback" has one exception, a content file Bartleby has no permission to read, as the Section 3, Step 5 entry says.
  An option a Markdown extension refuses (`name: toc`, `config: {permalnk: true}`) is a `config_error`, raised when the renderer is built or at the first page that uses the option, which no plan step names.
- Impact: such an option is reported by every command that renders, and not when the config loads.
- Plan said: `except Exception` is allowed in four places only.
- Deviated: src/bartleby/markdown_pipeline.py has three more, around building the renderer, rendering a page, and the trial render that looks for the option at fault, because an extension may raise any type for a bad option (`toc_depth: .inf` is an `OverflowError`).
- Impact: the first two raise the original exception again unless an option or a snippet caused it, so a bug keeps its headline and traceback; tests/test_markdown_options.py holds the grid of cases.

## Owner Items

- src/bartleby/cli.py (simplify-dropped, decision): a path argument whose name is not valid UTF-8 (--config, export --file, theme eject --to) is refused with a labeled usage error. The last validator pass upheld it and notes one regression: --config under a non-UTF-8 directory built before; building from inside that directory still works.
- .github/workflows/ci.yml (first-ci-run, decision): the changed workflows cannot run from a local checkout. Watch the first CI run of `just check` after the push to a pull request, and the `check` job of publish.yml at the next release; both now install `just` with extractions/setup-just@v4.0.0, and the separate `lint` job is gone.
- src/bartleby/server.py (dev-server.swap-window-404, pre-existing-large): At HEAD too, a request during the output swap gets a 404, which explains the random path-theme rebuild test failure. The owner picks: hold requests during the swap, or accept the window and let the test poll through a 404.
- src/bartleby/cli.py:1047 (validate.precheck-ignores-hooks, pre-existing-large): As at HEAD, validate checks metadata and template: before any hook runs, so a field on_files supplies or a template on_env adds is E001/E003 while build and render pass. Plan Step 2 keeps these checks as they are; the owner picks.
- src/bartleby/plugins.py (json.hook-stdout, pre-existing-large): As at HEAD, a print() in a hook lands on stdout before the object under --output json, so stdout is not one JSON object. The owner picks: send hook stdout to stderr, or document that hooks must not print.
- src/bartleby/listings.py:66 (listings.draft-intro, decision): spec.md does not say what `draft: true` on a listing intro means. Its text is published anyway, as at HEAD, and a post plus an image beside it now fails the build. Owner picks: draft hides the intro, or has no effect and the docs say so.
- src/bartleby/build.py (overwrites.static-over-page, pre-existing-large): A co-located `index.html` beside a page, or `static/<url>/index.html`, replaces the rendered page with no message. spec.md lets later static writes win, so the owner picks: keep it, warn, or fail like a URL collision.
