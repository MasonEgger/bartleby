---
title: "Error Messages"
description: "How Bartleby words its errors, and the fix for each common one."
tags:
  - cli
---

Bartleby errors name where the problem is and what to change.
Every structured error has the same shape:

```text
<file>: <key path>: <message> (fix: <hint>)
```

- The file is the one the problem lives in, such as `bartleby.yml`, `.authors.yml`, or a theme's `theme.yml`.
- The key path is the field or id inside it, such as `site.url` or `content_types.blog.metadata.rating.type`.
- The hint says what to change.

Any part can be missing when it does not apply.
A page-level error from `build` starts with the page's source path instead of a config file.

The CLI prints the message after `error [code]` on stderr and exits 1.
With `--output json` it is the `error` value of one JSON object on stdout.
See [CLI commands](cli.md) for the codes and exit codes.
`BARTLEBY_DEBUG=1` shows the full Python traceback.

## Common Errors

| Code | Message contains | Fix |
|------|------------------|-----|
| `config_error` | `unknown key` | Fix the spelling, or delete the key. The path names the key at any depth, and the hint suggests the closest valid key or lists the valid ones. |
| `config_error` | `an entry must be an extension name` | Write the `markdown_extensions` entry as `name:` and `config:`. The hint rewrites an entry in the mkdocs shape. |
| `config_error` | `cannot load this Markdown extension` | Fix the name in `markdown_extensions`, fix the module's own error, or install the package that provides the extension. |
| `config_error` | `unknown placeholder` | Use a placeholder the hint lists in `content_types.<name>.url_format`. |
| `config_error` | `which does not exist under content/` | Fix the path in the `nav` entry the message names. The hint suggests the closest file. |
| `config_error` | `must be a string` | Quote the value. YAML reads a bare `{slug}` as a mapping. |
| `config_error` | `required field is missing` | Add the named key. A site needs `site.title` and `site.url`. |
| `config_error` | `invalid YAML at line N` | Fix the indentation, quotes, or brackets at that line of `bartleby.yml`. |
| `config_error` | `unknown field type` | Set `type` under `content_types.<name>.metadata.<field>` to `string`, `integer`, `boolean`, `date`, or `list`. |
| `config_error` | `references undefined taxonomy` | Declare the taxonomy under `taxonomies:`, or remove it from the content type. |
| `config_error` | `theme.color_mode.toggle` | Add `color-mode.toggle` to `theme.features` and delete the key. |
| `config_error` | `ai.skills.include_examples` | Delete the key. Generated skills carry no example pages. |
| `author_error` | `duplicate key` | Keep one entry per author id in `.authors.yml`. |
| `author_error` | `missing required field 'name'` | Add `name:` under the author id. |
| `build_error` | `unknown author key` | Use one of the ids the message lists, or add the id to `.authors.yml`. |
| `build_error` | `content_types.<type>.metadata.<field>` | Fix the page's front matter, or relax the schema line the message names. |
| `build_error` | `is not a calendar date` | Write the page's `date` as `YYYY-MM-DD`, with a day the month has. |
| `build_error` | `is not a boolean` | Write the page's `draft` as `true` or `false`, without quotes. |
| `build_error` | `but this page has no date` | Add a `date` to the page, or remove `{date}` from the content type's `url_format`. `content list`, `content get`, and `export` without `--include-html` report it as a `content_error`. |
| `build_error` | `content directory does not exist` | Run from the directory that holds `bartleby.yml`, or create `content/`. |
| `build_error` | `unknown shortcode` | Create `shortcodes/<name>.html` under `templates/`, or fix the name. |
| `build_error` | `shortcode '<name>' failed` | Fix the Jinja2 error in `shortcodes/<name>.html`. For a syntax error, the hint names the line. |
| `theme_error` | `missing theme.yml` | A theme directory needs a `theme.yml` with a `name`. `bartleby theme eject` copies a working one. |
| `theme_error` | `theme path does not exist` | Point `theme.path` at an existing directory, relative to the project. |
| `theme_error` | `unknown bundled theme` | Use `base`, `material`, or `scrivener`, or use `theme.path`. |
| `agent_surface_error` | `would overwrite the generated artifact` | Rename the page or set another `url:`. `schema.json` and `content-index.json` are reserved. |
| `content_error` | `invalid YAML` | Fix the page's front matter between its two `---` lines. |

The `build` command collects every page error before it stops, so one run lists them all.

## Render Warnings From markwright

markwright reports a directive it cannot apply, and Bartleby prints each report as one warning in the same shape.
`build`, `lint`, and `export --include-html` print the same lines.

```text
WARNING: guides/tabs.md:12: [tab] has no matching closer and stays as text (fix: add the matching closer, such as [/tab] for [tab], on its own line after the block)
```

The line is the line of the page file, front matter included.
The warning names the file without a line when markwright gives no line, or when a plugin's `on_page_read_source`, an `on_page_markdown` hook, or a shortcode changed the page's lines before it rendered.
A render warning never fails a build, `--strict` included.
Set `warn: false` under `markwright:` in `bartleby.yml` to silence all of them.

| Reason | Warning says | Fix |
|--------|--------------|-----|
| `unclosed` | `[tab] has no matching closer and stays as text` | Add the matching closer, such as `[/tab]` for `[tab]`, on its own line after the block. |
| `stray-closer` | `[/grid] has no matching opener and stays as text` | Remove the closer, or add its opener before the block. |
| `card-outside-grid` | `[card] is not directly inside a block grid and stays as text` | Put the `[card]` ... `[/card]` inside a `[grid]` ... `[/grid]` block. |
| `disallowed-environment` | `[environment zed] is not in markwright.fence.allowed_environments and stays in the code block` | Add the name to `markwright.fence.allowed_environments`, or set `markwright.warn` to `false`. |
| `no-target` | `a [grid] directive has no block after it to apply to and is skipped` | Put the directive directly before the block it applies to. |
| `malformed-marker` | `a markwright annotate marker has a malformed payload and is skipped` | Leave markwright's `<!-- mw-... -->` marker comments as markwright wrote them, and check plugins and raw HTML that edit the page. |
| `unmatched-marker` | `a markwright tabs marker has no partner marker and is skipped` | Leave the marker comments in pairs, and check plugins and raw HTML that edit the page. |

A reason a later markwright release adds prints the directive and the reason, with a pointer to the Diagnostics section of markwright's config docs.
