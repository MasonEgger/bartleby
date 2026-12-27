# Todo: Bartleby Plan: Gap Cleanup

Mirrors plan.md, one checkbox per step; check off each step as it finalizes.

## Section 1: First-Run Truth

- [ ] Step 1: `new post` writes a title that round-trips
- [ ] Step 2: The combined feed needs a feed-bearing type
- [ ] Step 3: The `--strict` help and the ops skill say what the flag does
- [ ] Step 4: template-context.md documents every usage flag
- [ ] Step 5: Both scaffold shapes are linted under `material`
- [ ] Step 6: CI runs the gate

## Section 2: Typos Are Loud

- [ ] Step 1: An unknown config key at any depth is a config error
- [ ] Step 2: `markdown_extensions` entries are checked at load
- [ ] Step 3: An unknown `url_format` placeholder is a config error
- [ ] Step 4: A `nav` target that does not exist is a config error
- [ ] Step 5: An external URL in `nav` is an external link
- [ ] Step 6: Custom metadata keeps floats and mappings

## Section 3: No Tracebacks

- [ ] Step 1: A bad `date` or `draft` is a metadata error
- [ ] Step 2: `{date}` on a dateless page is a page error
- [ ] Step 3: A Jinja error inside a shortcode is a labeled page error
- [ ] Step 4: A hook exception is a `plugin_error`
- [ ] Step 5: Anything else is an `internal_error`
- [ ] Step 6: Every labeled error carries a fix hint

## Section 4: One Render Path

- [ ] Step 1: `render` prints the build's own body
- [ ] Step 2: `validate` checks the build's own bodies
- [ ] Step 3: `validate` reports real lines and fills `warnings`

## Section 5: JSON Contract Holds

- [ ] Step 1: An argparse error is a JSON object under `--output json`
- [ ] Step 2: A failed build lists every page error in JSON
- [ ] Step 3: The `build` JSON carries the warnings the build logged
- [ ] Step 4: The agent commands refuse an unknown type and give hints
- [ ] Step 5: The agent files honor the `ai` switches
- [ ] Step 6: `serve` honors `--output json` and `--quiet`

## Section 6: No Silent Overwrites

- [ ] Step 1: A page bundle's `index.md` takes its directory name as slug
- [ ] Step 2: The listing intro file is never also a static page
- [ ] Step 3: Terms that share a slug are one term
- [ ] Step 4: Two pages on one URL fail the build

## Section 7: Watch List and Final Gate

- [ ] Step 1: `serve` watches `authors_file` and the site's icon pack directories
- [ ] Step 2: Final gate for gap cleanup
