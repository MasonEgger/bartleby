## Deviations

### Section 1, Step 1

- Plan said: `_cmd_new_post` writes its title as `json.dumps(args.title, ensure_ascii=False)`, the form `_cmd_new_page` uses, and no helper is extracted.
- Deviated: `new site`, `new post`, and `new page` share `_yaml_quoted` in src/bartleby/cli.py, which takes that JSON string and also escapes DEL, the C1 controls, U+2028, U+2029, U+FFFE, and U+FFFF.
  `main` refuses any command-line argument that is not valid UTF-8 text with a usage error, before the command runs.
- Impact: those characters used to break the build or read back as a space, and any valid UTF-8 title now round-trips as the spec sentence says; every other title keeps the bytes the plan's form writes.
  A path argument whose name is not UTF-8, such as `--config`, is refused too.

## Owner Items

- src/bartleby/cli.py (simplify-dropped, decision): a path argument whose name is not valid UTF-8 (--config, export --file, theme eject --to) is refused with a labeled usage error. The last validator pass upheld it and notes one regression: --config under a non-UTF-8 directory built before; building from inside that directory still works.
- .github/workflows/ci.yml (first-ci-run, decision): the changed workflows cannot run from a local checkout. Watch the first CI run of `just check` after the push to a pull request, and the `check` job of publish.yml at the next release; both now install `just` with extractions/setup-just@v4.0.0, and the separate `lint` job is gone.
