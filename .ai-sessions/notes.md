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

## Owner Items

- src/bartleby/cli.py (simplify-dropped, decision): a path argument whose name is not valid UTF-8 (--config, export --file, theme eject --to) is refused with a labeled usage error. The last validator pass upheld it and notes one regression: --config under a non-UTF-8 directory built before; building from inside that directory still works.
- .github/workflows/ci.yml (first-ci-run, decision): the changed workflows cannot run from a local checkout. Watch the first CI run of `just check` after the push to a pull request, and the `check` job of publish.yml at the next release; both now install `just` with extractions/setup-just@v4.0.0, and the separate `lint` job is gone.
- src/bartleby/markdown_pipeline.py:234 (markdown-extensions.unknown-option, pre-existing-large): A misspelled option (`name: toc`, `config: {permalnk: true}`) still ends validate and build in a KeyError traceback, as at HEAD. No spec sentence or plan step covers it; the owner picks load-time or render-time checking.
- src/bartleby/server.py (dev-server.swap-window-404, pre-existing-large): At HEAD too, a request during the output swap gets a 404, which explains the random path-theme rebuild test failure. The owner picks: hold requests during the swap, or accept the window and let the test poll through a 404.
