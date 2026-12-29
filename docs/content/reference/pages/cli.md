---
title: "CLI Commands"
description: "Every bartleby subcommand and its flags."
tags:
  - cli
---

Bartleby ships a single `bartleby` executable built on argparse.
Run `bartleby --help` for the top-level usage, or `bartleby <command> --help` for one command.

## Global Flags

Every command that does work accepts these flags, before or after the subcommand name:

| Flag | Default | Purpose |
|------|---------|---------|
| `--output {text,json}` | `text` | Output format. `json` is machine-readable and is the stable contract for agents. |
| `--config CONFIG` | `./bartleby.yml` | Path to `bartleby.yml`. |
| `--quiet` | off | Hide warnings and the text confirmation of `new`, `build`, `serve`, and `generate-skill`. Errors, JSON output, and commands that return data still print. |
| `--verbose` | off | Log detailed progress to stderr, such as how many pages were found and where the build wrote them. |

`--quiet` and `--verbose` exclude each other.
Commands run from the directory that holds `bartleby.yml`, or take `--config` with a path to it.
Commands do not take a site directory as an argument.
To act on the docs site from the repository root, run `bartleby build --config docs/bartleby.yml`.

Every argument must be valid UTF-8 text, a path included.
One that is not is a usage error, and the command does nothing.

## `bartleby new`

### `bartleby new site`

Scaffold a new project directory.

```
bartleby new site NAME [--full-config] [--blog]
```

Creates `NAME/` containing `bartleby.yml`, `content/index.md`, and a feature tour at `content/tour/index.md`.
It also creates empty `templates/`, `static/`, and `hooks/` directories.
The generated config holds only what the site needs to build and defines no content types.
`--full-config` writes a `bartleby.yml` that lists every option with its description as a comment, on top of the minimal config: the site name, `nav`, and theme features are kept, and `content_types` and `taxonomies` appear as a commented-out example, so the site builds the same pages either way.
`--blog` also adds the blog content type, the `tags` taxonomy, a `nav` entry, a sample post at `content/blog/posts/welcome.md`, and `.authors.yml`.
Fails if `NAME` already exists.

The command lists what it created and the command to run next:

```
Created site at demo/
  .authors.yml
  README.md
  bartleby.yml
  content/ (with a blog in content/blog/)
  hooks/
  static/
  templates/
Next: cd demo && bartleby serve
```

`.authors.yml` and the `with a blog` note appear only with `--blog`.
`--quiet` hides the text.
With `--output json`, the result has `path`, `config`, `created`, `blog`, `full_config`, and `next_command`.
`--blog` is the same block that `bartleby enable blog blog` writes.
[Enable Content Types](../../guides/posts/enable-content-types.md) shows how to add more.

### `bartleby new post`

Create a new content file under a content type.

```
bartleby new post TITLE [--type TYPE]
```

`--type` defaults to `blog`.
The command slugifies the title to name the file, and writes it to the content type's `path` under `content/`.
The front matter stub holds `title`, `date` (today, in ISO format), and `draft: true`.
Any title round-trips through the front matter, including one with quotes, a backslash, a colon, or a leading `#`.
Fails if the content type is not declared in `bartleby.yml`, or if the file already exists.
A disabled content type is a usage error whose fix line reads `run bartleby enable blog <name>`, because nothing would build the post.

### `bartleby new page`

Create a page under `content/` and link it from `nav`.

```
bartleby new page TITLE [--dir DIR]
```

The command slugifies the title to name the file, and writes `content/<slug>.md`, or `content/DIR/<slug>.md` with `--dir`.
The front matter stub holds `title`.
When `bartleby.yml` has a `nav` list, the command appends `- TITLE: <path>` to it and keeps the file's comments.
An entry that already links the page, or a directory entry such as `- Guides: guides/` that holds it, means nothing is appended.
A directory that is or holds a content type's `path` is a plain listing link, so a page under it still gets its own entry.
A page that is a listing's intro file, such as `content/blog/index.md`, gets an entry for the listing, `- TITLE: blog/`.
Without `nav`, the navigation comes from the content tree, so the config is left alone.

```
$ bartleby new page "Release Notes" --dir guides
Created page content/guides/release-notes.md
Added nav entry 'Release Notes: guides/release-notes.md' to bartleby.yml
```

The page opens with the stub line `Write something here.` under its front matter.
See the [Markdown feature pages](markdown-extensions.md#reference-features) for what to write in it.

A rerun with the same title leaves the page as you edited it and adds no second `nav` entry; if the entry was removed, the rerun adds it back.
The rerun prints `Page content/guides/release-notes.md already exists; left unchanged` and exits 0.
A different title with the same slug is a usage error, and nothing is written.

With `--output json`, the result has `path`, `created`, `config`, and `nav` with `title`, `target`, and `status` (`appended`, `present`, or `automatic`).

## `bartleby build`

Render the site.

```
bartleby build [--include-drafts] [--strict] [--dry-run] [--set KEY.PATH=VALUE] [--base-url URL]
```

- `--include-drafts` includes pages with `draft: true`.
- `--strict` fails the build on any unresolved cross-reference.
- `--dry-run` renders into a temporary directory, compares the result with the existing `site/`, and reports what would change.
  It writes nothing.
- `--set KEY.PATH=VALUE` overrides one config value for this run.
  The key must be one that `bartleby config schema` lists, or sit under an open mapping such as `markwright`, `plugins`, or `theme.tokens`; an unknown key is an error that names the closest known key.
  A string key takes the text as typed, and every other key parses the value as YAML and checks its type, so `--set site.title=Yes` sets the title to the text `Yes` and `--set dev_server.port=notaport` is an error.
  The flag repeats.
  An error that comes from an override names `--set` as its source, as in `error [config_error] --set: theme.features: unknown feature 'bogus' ...`.
- `--base-url URL` overrides `site.url` for this run, and wins over a `--set site.url=...`.
  Canonical and absolute URLs use it.
  The value must be an absolute `http` or `https` URL with a host.

Output goes to `site/` next to `bartleby.yml`, or to the directory named by `output_dir`.
The new output replaces the old one only when the whole build succeeds.
On success, the command prints a summary line such as `Built 62 pages (46 static files) into site/`.
Each warning, such as an unresolved cross-reference without `--strict`, prints on stderr as `WARNING: <message>`.
A dry run prints `dry run: A added, M modified, U unchanged, D deleted`, followed by one line per changed path.

With `--output json`, a successful build prints one object:

```
{"duration_ms": 412, "errors": [], "output_dir": "site/", "pages": 62, "static_files": 46, "status": "success", "warnings": [{"message": "crossref: index.md -> gone.md: link target not found: gone.md"}]}
```

`warnings` holds every warning the build logged, in the order it logged them, `--quiet` included.
`errors` is always empty here, because a build with an error fails with an [error object](#error-output) instead.
A dry run's object has no `warnings` key; its warnings are on stderr only.

## `bartleby validate`

Check the config and every page, drafts included, without writing `site/`.

```
bartleby validate [--set KEY.PATH=VALUE] [--base-url URL]
```

The checks run in this order:

1. The config loads.
2. The pages go through the same phases as in `build`, [plugin hooks](plugin-hooks.md#hooks-outside-a-build) included, so each check reads a page as the hooks left it.
   Metadata matches each content type's schema and names known authors (`E001`), after `on_files`, so a field an `on_files` hook supplies passes and one it removes is reported.
   Each page can be given a URL (`E002`).
   Each `template:` override in front matter loads (`E003`), after `on_env`, so a template an `on_env` hook adds passes.
3. When there is no `E001` or `E002` error, every page body, drafts included, renders the way `build` renders it.
   A page that fails to render is an `E005` error, such as one that calls an unknown shortcode.
   Two pages with the same output URL are an `E002` error, found just before the bodies render.
   Anything else that stops a build before it writes a page, such as a missing `content/` directory, is an `E005` error too.
4. When every page renders, each link to a `.md` file that is not a page is an `E004` error.
   A published page's link to a draft is one too, as in `build --strict`; a draft may link to another draft.

When an error keeps a later check from running, the output ends with a `note:` line that says which one.
A mistake in the config, a hook, or the authors file, a `nav` target that does not exist included, stops the command with its own [error](#error-output) instead of a report.

`--set KEY.PATH=VALUE` validates the config with one value overridden.
`--base-url URL` validates with `site.url` overridden.
On success, it prints `validation passed (N files checked)`.
On failure, it prints `validation failed (N files checked)`, then one line per error in the form `<file>:<line> [<code>] <field>: <message>`.
The line is where the file sets the front matter key or writes the link.
`:<line>` is left out when the file holds no such line, as with a required key that is missing or a link that a hook wrote.
A target that a page links to more than once is one error, at the first link.

A directive that markwright cannot apply is a warning with the code `W001`, and never fails the command.
Each one prints on stderr, as in a [build](errors.md#render-warnings-from-markwright), and `markwright.warn: false` turns them off.

With `--output json`, the command prints one object:

```
{"errors": [{"code": "E004", "field": "", "file": "index.md", "line": 7, "message": "link target not found: gone.md (fix: ...)"}], "files_checked": 3, "valid": false, "warnings": []}
```

`line` is `null` where text mode leaves it out.
`warnings` holds the markwright warnings in the same shape as `errors`.
`note` is present only when a check did not run.

## `bartleby lint`

Check content quality and accessibility.

```
bartleby lint [--check-external] [--rules IDS] [--skip IDS] [--list-rules]
```

The command renders every published page the way `build` does, without writing `site/`, and runs every rule below over the result.
Each finding prints as `<severity> [<rule>] <file>:<line>: <message> (fix: <hint>)`, with the line counted in the Markdown source and left out when the rule has no line to point at.
With `--output json`, each issue carries `severity`, `rule`, `file`, `line`, `message`, `hint`, and `fixable`, and `summary` counts errors, warnings, and info.

| Rule | Severity | Meaning |
|------|----------|---------|
| `broken-crossref` | error | A .md link resolves to no page. |
| `missing-description` | warning | A page has no description in its front matter. |
| `orphaned-page` | warning | A page is not in the navigation, no other page links to it, and no reachable listing shows it. A hidden page is never reported. |
| `broken-external` | error | An external link is unreachable. Only checked with `--check-external`. |
| `image-missing-alt` | error | An image has no alt attribute. |
| `image-alt-is-filename` | warning | An image's alt text is its file name or a bare word such as "image" or "screenshot". |
| `heading-level-skip` | warning | A heading is more than one level below the one before it, counted from the title (h1). |
| `heading-empty` | error | A heading has no text. |
| `link-empty` | error | A link has no text, no aria-label, and no image with alt text inside it. |
| `link-generic-text` | warning | A link's text is only a stock phrase such as "here", "click here", or "read more". |
| `link-raw-url-text` | warning | A link's text is a URL longer than 40 characters. |
| `duplicate-id` | error | The same id appears more than once on a page, so its anchor reaches only the first. |
| `table-missing-header` | warning | A table has no thead and no th cells in its first row. |
| `iframe-missing-title` | error | An iframe has no title attribute. |
| `emphasis-as-heading` | warning | A paragraph is only a short bold or italic run followed by a list or paragraph. |
| `language-invalid` | error | site.language is not a BCP 47 language tag. |

The accessibility rules (from `image-missing-alt` down) check what an author writes; the bundled themes and the Markdown pipeline already pass an axe-core audit.
An `alt=""` image is decorative and passes.
`heading-level-skip` counts from the page title, which the theme renders as the h1, so a body that starts at `###` is reported.
`duplicate-id` names the heading when two headings share an anchor.
`language-invalid` checks `site.language` once per run and reports it against `bartleby.yml`.
`bartleby lint --list-rules` prints this table with each rule's fix, in text or as JSON under a `rules` key, and needs no `bartleby.yml`.

`--rules IDS` runs only the comma-separated rules named, and `--skip IDS` runs every rule but those; an unknown id is a usage error.
`--check-external` probes each external URL with a HEAD request.
The check is off by default, so a plain `lint` never touches the network.
When there are no findings, the command prints `lint: no issues`.
The command exits 1 only when it finds errors; warnings print and exit 0.
See [Check Accessibility Before You Publish](../../guides/posts/check-accessibility-before-you-publish.md) for a walk through each finding.

## `bartleby serve`

Run the development server.

```
bartleby serve [--host HOST] [--port PORT] [--events] [--set KEY.PATH=VALUE] [--base-url URL]
```

- `--host` defaults to `dev_server.host` from the config, which defaults to `127.0.0.1`.
  An IPv6 address such as `::1` binds an IPv6 socket, and the printed URL puts it in brackets.
- `--port` defaults to `dev_server.port`, which defaults to `8000`.
  It must be 0 to 65535; 0 picks a free port, and anything else is a usage error.
- `--events` prints one JSON object per line on stdout: a `ready` object once, then objects for each burst of changes and its rebuild.
  `--output json` prints the same lines.
  See [the event stream](#the-event-stream).
- `--set KEY.PATH=VALUE` overrides one config value for the whole session, rebuilds included.
- `--base-url URL` overrides `site.url` for the whole session.
- `--quiet` hides the startup lines, the `Rebuilt` lines, and the output directory line in text mode.
  Errors still print, and so does every JSON line.

The server always includes drafts.
Every change triggers a full rebuild, because Bartleby has no incremental build.
Changes that land within 100 ms of each other (an editor's save is several filesystem events) are one rebuild and one reload.
A failed rebuild keeps serving the last good output, and in text mode prints each error to stderr as `error: <path>: <message>`.
A rebuild that fails in code, such as a hook that raises or a hook file with a syntax error, is reported the same way with the exception's type and message, then prints the traceback on stderr.
Its error line and traceback reach stderr in every mode, `--quiet` and `--output json` included.
The next good edit rebuilds.
A successful rebuild prints `Rebuilt N pages in X ms` on stdout.

The watcher covers these paths, and a change anywhere else starts no rebuild:

- `bartleby.yml`, and the directories `content/`, `templates/`, `overrides/`, `static/`, `hooks/`, `data/`, `shortcodes/`, and `partials/`.
- The file [`authors_file`](configuration.md#authors_file) names, `.authors.yml` by default.
- The directories of the selected theme, unless it is a bundled one.
- Every directory under [`markwright.icons.packs`](configuration.md#markwright).

The last three may sit inside the project or outside it.
A directory that holds the project or the output, and any path inside the output, is not watched, since each build would start another.
The watch follows them when `bartleby.yml` changes, when a directory is replaced, and when a symlink points somewhere else.
When `bartleby.yml` itself fails to load, as it does when it names an icon directory that does not exist, save the file again after you create the directory.
Deleting or moving a whole directory out of the project rebuilds too.
Changing `output_dir` in `bartleby.yml` while serving moves the output and the serving to the new directory, and text mode prints one line saying so.

Once the initial build finishes and the server is listening, the command prints the build summary, the address, and how to stop:

```
Built 9 pages (46 static files) into site/
Serving at http://127.0.0.1:8000/
Press Ctrl+C to stop
```

The address carries the host and port the server actually bound.

### The Event Stream

With `--events` or `--output json`, the command prints these objects in place of the text above, one per line, and flushes each line as it writes it.

| `type` | When | Fields |
|--------|------|--------|
| `ready` | Once, after the first build, when the server is listening | `url`, `pages`, `static_files`, `output_dir`, `stop_hint` |
| `change` | A watched file changed | `path`, relative to the project, or absolute for a file outside it |
| `rebuild` | The rebuild after a burst of changes succeeded | `status`, always `ok`, and `output_dir`, the directory it wrote |
| `error` | The rebuild after a burst of changes failed | `errors`, a list of messages |

```
{"type": "ready", "url": "http://127.0.0.1:8000/", "pages": 9, "static_files": 12, "output_dir": "site/", "stop_hint": "Press Ctrl+C to stop"}
```

One or more `change` objects, one per path in the burst, are always followed by one `rebuild` or one `error`.
`output_dir` in `ready` and `rebuild` is relative to the project when the directory sits under it and absolute otherwise.
When the first build fails, the command exits `1` with no `ready` line: `--output json` prints the [error object](#error-output) on stdout, and `--events` alone prints the error as text on stderr.

## `bartleby render`

Print one page's body as the build renders it, without writing `site/`.

```
bartleby render PATH [--format {html,markdown,metadata}]
```

`PATH` is the page's source path relative to `content/`, as `content list` shows it.
`--format` defaults to `html`.
`markdown` prints the source after shortcodes and `on_page_markdown` hooks run, and `metadata` prints the path and then one `key: value` line per front matter key, in sorted order.
In those lines a list is joined with commas and a mapping is compact JSON.
In every format, `metadata` in the JSON output holds every front matter key: the standard fields the page sets, `title`, `draft`, and `hidden` always, the taxonomy terms, and the custom keys.
With `--output json`, every format also returns the URL, word count, and reading time, and `html` returns the page's broken cross-references under `warnings`.

The command renders every page, drafts included, through the build's own phases and prints the one you name, so the HTML is the body that `build` puts in the page.
A published page's link to a draft stays unresolved, as in `build`, and a draft may link to another draft.
[Plugin hooks](plugin-hooks.md#hooks-outside-a-build) run, and an error on any page fails the command with the code `build_error`.
A `PATH` that names no page is a usage error whose hint names one that exists and points at `bartleby content list`.

## `bartleby schema`

Print a schema for agents.

```
bartleby schema TARGET
```

`TARGET` is a content type name, `authors`, or `taxonomies`.
A disabled content type prints `enabled: false` under its first line, and its JSON carries `"enabled": false`.
Any other `TARGET` is a usage error whose hint lists the content types you defined, plus `authors` and `taxonomies`.
See [Agent output formats](agent-surface.md#bartleby-schema) for the output shapes.

## `bartleby content`

Query the site's published content.

```
bartleby content list [--type TYPE] [--sort {date,title,path}] [--limit N]
bartleby content get PATH
```

`list` returns the path, title, date, content type, URL, and the `draft` and `hidden` flags of each published page.
A hidden page is in the list, marked `hidden: true`.
`--type` keeps one content type; a name that `bartleby.yml` does not define is a usage error whose hint lists the ones it does.
`--sort` defaults to `date`, newest first.
`get` returns one page's metadata, with `draft` and `hidden`, its raw Markdown body, and its word count.
`PATH` is the source path, as `list` shows it.
A `PATH` that names no page is a usage error whose hint names the closest path, when one is close, and points at `bartleby content list`.

## `bartleby export`

Export published content for other tools.
A hidden page is published but left out, as in `content-index.json`.

```
bartleby export [--format {jsonl,json,csv}] [--type TYPE]
                [--include-content] [--include-html] [--file FILE]
```

- `--format` defaults to `jsonl`.
- `--type` limits the export to one content type.
- `--include-content` adds each page's Markdown body.
- `--include-html` adds an `html` field with each page's rendered body.
  The export runs the build's own render phase to get it, so the field holds the same HTML the built page embeds.
  It writes no `site/` output.
  Plugin hooks run too: see [hooks outside a build](plugin-hooks.md#hooks-outside-a-build).
- `--file` writes to a file and prints `wrote FILE`. Without it, the export goes to stdout.
  A file that cannot be written, such as one under a directory that does not exist, is a usage error.

## `bartleby generate-skill`

Generate agent skills from the site's content types, authors, and taxonomy terms.

```
bartleby generate-skill [--force]
```

The command writes `bartleby-write.md`, `bartleby-review.md`, and `bartleby-ops.md` to `ai.skills.output_dir`, which defaults to `.claude/skills`.
The output is deterministic, so `--force` changes nothing.
See [Agent output formats](agent-surface.md#generated-skills) for what each skill contains.

## `bartleby config`

Inspect and edit `bartleby.yml`.
The four actions share the key paths that [the option reference](configuration.md#option-reference) lists.
[Configure Bartleby from the Command Line](../../guides/posts/configure-from-the-command-line.md) walks through them.

### `bartleby config show`

```
bartleby config show [--set KEY.PATH=VALUE] [--base-url URL]
```

Print every resolved config value with its source, sorted by key path.
Values are the parsed ones the build uses.

```
ai.llms_txt                               = true  (default)
site.feed.limit                           = 25  (file)
site.title                                = "Zed"  (--set)
```

The source label is one of three:

| Label | Meaning |
|-------|---------|
| `default` | The key is absent from `bartleby.yml`, and the schema default applies. |
| `file` | The key is written in `bartleby.yml`. |
| `--set` | A `--set` override supplied it. `--base-url` is an override of `site.url`, so it reads `--set` too. |

With `--output json`, the command returns `status` and `values`, a list sorted by `path` of objects with `path`, `value`, and `source`.

### `bartleby config get`

```
bartleby config get KEY [--set KEY.PATH=VALUE] [--base-url URL]
```

Print one resolved value, such as `site.title`.
A string prints bare; any other value prints as JSON.
An unknown key exits with code `2`, names the key, and points at `config show` and `config schema`.

### `bartleby config set`

```
bartleby config set KEY VALUE
```

Write one value into `bartleby.yml`, keeping its comments, key order, byte order mark, and line endings.
`KEY` must be one that `config schema` lists, a section such as `content_types.blog`, or a key under an open mapping (`markwright`, `theme.tokens`, `theme.icon_packs`, `ai.robots`); any other key is an error that names the closest known key.
A string key stores `VALUE` as typed, so `Yes` and `Hello: World` stay text, and an empty value unsets the key.
Every other key parses `VALUE` as YAML, so `9000` is an integer, and a value of the wrong type is an error that names the expected one.
A token name keeps its dots: `config set theme.tokens.color.primary red` writes the one key `color.primary`.
The command validates the edited config before it writes, the `markwright` section included, so a rejected value leaves the file untouched.
The write replaces the file in one step, and a read-only file or an unwritable directory is a `config_error`, as are a repeated key or a tab indent in the file.
On success, it prints `Set KEY to VALUE in bartleby.yml`, or says the value is already set.

### `bartleby config schema`

```
bartleby config schema
```

List every key `bartleby.yml` accepts, one per line, with its type, default, allowed values, and description.
The command reads no project file.
With `--output json`, it returns `status` and `fields`, one object per key with `path`, `type`, `default`, `choices`, `repeatable`, `required`, and `description`.
The configuration reference is checked against this list by a test.

## `bartleby enable`

```
bartleby enable SHAPE NAME
```

Add a content type to `bartleby.yml`.
`SHAPE` is the kind of content type; `blog` is the only one.
`NAME` is the type's name, such as `tutorials`, and the new block uses `NAME/posts` as its path.
The block carries `feeds: [rss, atom]`, and the command adds the `tags` taxonomy when the site lacks it.
When `bartleby.yml` has an explicit `nav` with no entry for the type, the command appends `- NAME: NAME/` (the name as a title, so `field-notes` becomes `Field Notes`) so the listing is reachable; a site without `nav` builds its navigation from the content tree.
The command creates no content directory.
A site may enable the same shape under several names.
If the name is already defined and enabled, the command changes nothing and says so.
If it is defined but disabled, the command sets `enabled: true` on it and leaves every other key as it was.
It prints `Added blog content type 'NAME' to bartleby.yml` or `Re-enabled content type 'NAME' in bartleby.yml`.
With `--output json`, the result has `status`, `action`, `shape`, `name`, `file`, `enabled`, and `changed`.
See [Enable Content Types](../../guides/posts/enable-content-types.md).

## `bartleby disable`

```
bartleby disable NAME
```

Stop building the content type `NAME` by setting `enabled: false` on it.
The command takes no shape, because the block is already in `bartleby.yml`.
The block and any `nav` entry stay in `bartleby.yml`; the next build warns about a `nav` entry that links to the disabled type.
The build skips the type's pages, listing, and feeds, and the type drops out of the site feed.
A name that `bartleby.yml` does not define exits with code `2`.
With `--output json`, the result has `status`, `action`, `name`, `file`, `enabled`, and `changed`, and no `shape`.
To turn the type back on, run `bartleby enable SHAPE NAME` again.

## `bartleby theme`

Work with the active theme.

### `bartleby theme compile`

```
bartleby theme compile [--refresh]
```

Recompile the theme's CSS with the Tailwind standalone tool.
The result includes your design tokens and project templates.
`--refresh` downloads the Tailwind binary again.
The build uses the compiled style sheet at `.bartleby/theme.css` when the file is current.

### `bartleby theme eject`

```
bartleby theme eject [--to DIR] [--force]
```

Copy the active theme chain, flattened, into one directory you can edit.
`--to` defaults to `themes/<theme-name>` in the project.
`--force` overwrites files in an existing destination.
The command prints the `theme:` block to add to `bartleby.yml`.

### `bartleby theme inspect`

```
bartleby theme inspect
```

List every theme file with the layer that provides it.
The first line names the theme and its chain, such as `Theme scrivener (chain: scrivener -> base)`.
A file that your `overrides/` directory replaces gets a `[shadowed by overrides/...]` note.
With `--output json`, the command returns `status`, `theme`, `chain`, and `files`.
See [Themes](themes.md#bartleby-theme-inspect) for the fields of each file.

## Exit Codes

| Code | Meaning |
|------|---------|
| `0` | The command succeeded. |
| `1` | The command ran and found a problem: a build, config, author, theme, content, plugin, or internal error, a failed `validate`, or a `lint` error. |
| `2` | Usage error: no `bartleby.yml` at the resolved path, an unknown content type, a missing page, an existing target directory, or an invalid argument. |

## Error Output

With `--output text`, errors go to stderr in the form `error [code] message`.
With `--output json`, an error is a JSON object on stdout with `error` and `code` keys, and a `file` key when one applies.
An invalid argument follows the same rule: `--output json` anywhere on the command line prints the object with the code `usage_error` and no usage text, and text mode prints the command's usage block and then the message.
`bartleby`, `new`, `content`, `theme`, and `config` with no command after them exit `1` and print the help; with `--output json` the help goes to stderr and the error object to stdout.
The codes are `usage_error`, `build_error`, `config_error`, `author_error`, `content_error`, `theme_error`, `theme_compile_error`, `agent_surface_error`, `plugin_error`, and `internal_error`.
`plugin_error` (an exception in a hook) and `internal_error` (any exception without a code of its own) print the message and then the full Python traceback on stderr in both formats.
Each message follows one shape, described in [Error messages](errors.md).

A `build_error` holds every page error the build collected, in the order text mode prints them:

```
{"code": "build_error", "error": "unknown shortcode ... (fix: ...)", "errors": [{"file": "a.md", "message": "unknown shortcode ... (fix: ...)"}, {"file": "b.md", "message": "..."}], "file": "a.md"}
```

`error` and `file` repeat the first entry of `errors`.
No other code has an `errors` key.
