---
title: "Plugin Hook Events"
description: "Every event, its signature, and where it fires in the build."
tags:
  - hooks
  - plugins
---

This page lists the hook events Bartleby dispatches.
Define a module-level function named `on_<event>` in `hooks/*.py`, or in a module that an installed plugin exposes, to register a handler.
See [Plugins and hooks](../../concepts/plugins-and-hooks.md) for how Bartleby finds handlers.

Every event except `on_serve` fires during `bartleby build`.
Step numbers refer to the [build pipeline](build-pipeline.md).

## Hooks Outside a Build

`bartleby export --include-html`, `lint`, `render`, and `validate` run the build's load and body-render phases, so some hooks fire during those commands.
These eleven fire, in the same order as in a build: `on_startup`, `on_config`, `on_pre_build`, `on_files`, `on_nav`, `on_env`, `on_pre_page`, `on_page_read_source`, `on_page_markdown`, `on_page_content`, and `on_shutdown`.
`on_startup` receives the command's name (`"export"`, `"lint"`, `"render"`, or `"validate"`) instead of `"build"`.
`render` and `validate` pass drafts to every handler, as `build --include-drafts` does.
A handler with side effects, such as writing a file or calling a service, runs during that command.
`on_shutdown` fires exactly once at the end, so a handler that opens a resource in `on_startup` can release it there.
If the command fails after the config and the hooks load, `on_build_error` fires first, then `on_shutdown`, each once.

`on_page_context`, `on_post_page`, `on_post_build`, and `on_serve` never fire during these commands.
`validate` checks metadata after `on_files` and `template:` overrides after `on_env`.
While the site has a metadata or URL error it renders no page, so it fires `on_startup`, `on_config`, `on_pre_build`, `on_files`, and `on_env`, then `on_build_error` and `on_shutdown`; `on_nav` and the per-page events do not fire.
`bartleby export` without `--include-html` only reads content and fires no hooks.

## Hook Output

What a hook prints goes to stderr in every output mode, so stdout holds only the command's result.
That covers `print` and `sys.stdout.write` in a handler and in a hook file's top level while it loads, so `bartleby --output json build` still prints one JSON object on stdout.
A child process the hook starts is not redirected: it writes to the stdout Bartleby was started with.

## Return Values

Events fall into three kinds:

- Threaded events pass a value, such as the config or the HTML, through every handler.
  A handler that returns `None` leaves the value unchanged.
  Any other return value replaces it for the next handler.
- Notification events ignore the return value.
- Query events (only `on_page_read_source`) stop at the first handler that returns something other than `None`.

## When a Hook Fails

An exception inside a handler stops the command with exit code 1 and the code `plugin_error`.
The message names the hook file, the event, and the exception, and the full Python traceback follows on stderr:

```text
error [plugin_error] hooks/seo.py: on_page_content: KeyError: 'x' (fix: correct the hook's code at the line the traceback on stderr shows)
Traceback (most recent call last):
  ...
```

With `--output json`, stdout also gets the error object.
A hook that calls `sys.exit()` fails the same way, with `SystemExit` as the exception.
The failed build leaves the previous output in place, except when `on_post_build` or `on_shutdown` fails, because the new output is already there.

- `on_build_error` and then `on_shutdown` still fire, each once, and `on_build_error` receives a `PluginError` from `bartleby.plugins`.
  The original exception is its `__cause__`.
- A failure inside `on_build_error` or `on_shutdown` fires neither of them again.
- A failure inside `on_serve` stops the dev server and fires neither.
- A hook file or an installed plugin that fails to load is a `plugin_error` with `import` in place of the event.
  No event fires, because no handler is registered yet.
- A handler that raises one of Bartleby's own errors on purpose, such as `BuildError` or `ConfigError`, keeps that error and its code, with no traceback.
  A `BuildError` needs at least one `PageError`.

During `serve`, a hook that fails in a rebuild prints one error line and the traceback, and the server keeps serving the last good output.

## Lifecycle

### `on_startup`

Fires at the start of every build and of every command under [Hooks Outside a Build](#hooks-outside-a-build).
The argument is the command name: `"build"`, `"export"`, `"lint"`, `"render"`, or `"validate"`.
Step 3, notification event.

```python
def on_startup(command: str) -> None: ...
```

### `on_shutdown`

Fires at the end of every build, after `on_post_build`, and at the end of every command under [Hooks Outside a Build](#hooks-outside-a-build), where no `on_post_build` precedes it.
When one of them fails, it fires after `on_build_error`.
Step 36, notification event.
The event takes no arguments.

```python
def on_shutdown() -> None: ...
```

## Configuration and Setup

### `on_config`

Fires once, right after the config loads.
Step 3, threaded event.

```python
def on_config(config: BartlebyConfig) -> BartlebyConfig | None: ...
```

### `on_pre_build`

Fires after `on_config` and before authors and content load.
Step 3, notification event.

```python
def on_pre_build(config: BartlebyConfig) -> None: ...
```

### `on_files`

Fires after content discovery and draft filtering.
The first argument is the list of content pages.
Return a modified list to replace the working set.
Generated taxonomy and listing pages are not in the list.
Step 8, threaded event.

```python
def on_files(
    files: list[Page], config: BartlebyConfig
) -> list[Page] | None: ...
```

### `on_nav`

Fires after Bartleby builds the navigation and links previous and next pages.
Step 15, threaded event.

```python
def on_nav(nav: Navigation, config: BartlebyConfig) -> Navigation | None: ...
```

### `on_env`

Fires after Bartleby creates the Jinja2 environment.
Use it to register filters and globals.
Step 16, threaded event.

```python
def on_env(
    env: jinja2.Environment, config: BartlebyConfig
) -> jinja2.Environment | None:
    env.filters["shout"] = lambda text: text.upper() + "!"
    return env
```

## Per-Page Events

These events fire for every page, including the generated listing and taxonomy pages.
The step numbers show where in the build each one runs.

### `on_pre_page`

Fires before Bartleby processes a page.
Step 18, notification event.

```python
def on_pre_page(page: Page, config: BartlebyConfig) -> None: ...
```

### `on_page_read_source`

Fires before shortcodes run.
Return a string to use in place of the page's source.
The first handler that returns a string wins, and later handlers do not run.
Step 18, query event.

```python
def on_page_read_source(page: Page, config: BartlebyConfig) -> str | None: ...
```

### `on_page_markdown`

Fires after shortcodes run and just before Markdown renders.
Most content rewriting belongs here.
Step 18, threaded event.

```python
def on_page_markdown(
    markdown: str, page: Page, config: BartlebyConfig
) -> str | None:
    return markdown.replace("@user", "[@user](/people/user/)")
```

### `on_page_content`

Fires after Markdown renders and before template assembly.
The value is the page's HTML body.
Step 18, threaded event.

```python
def on_page_content(
    html: str, page: Page, config: BartlebyConfig
) -> str | None: ...
```

### `on_page_context`

Fires after Bartleby builds the template context and before the template renders.
Step 20, threaded event.

```python
def on_page_context(
    context: dict[str, object], page: Page, config: BartlebyConfig
) -> dict[str, object] | None: ...
```

### `on_post_page`

Fires after the template renders and before Bartleby writes the file.
Modify the final HTML here.
Step 20, threaded event.

```python
def on_post_page(output: str, page: Page, config: BartlebyConfig) -> str | None:
    return output.replace("BUILD_TIME", str(datetime.datetime.now()))
```

## After the Build

### `on_post_build`

Fires after the new output replaces `site/`.
It also fires at the end of a `--dry-run` build.
Step 36, notification event.

```python
def on_post_build(config: BartlebyConfig) -> None: ...
```

### `on_build_error`

Fires when a build, or a command under [Hooks Outside a Build](#hooks-outside-a-build), fails for any reason after the config and the hooks load.
That covers a missing `content/` directory, metadata validation, Markdown rendering, template rendering, a strict-mode cross-reference failure, a co-located asset collision, an output directory that cannot be replaced, a config or theme error found during the build, a failed hook, and an `internal_error`.
The argument is the error.
A `BuildError` holds every collected page error in `errors`.
Any other exception, such as a `ConfigError` or a `PluginError` (see [When a Hook Fails](#when-a-hook-fails)), has no `errors`, so check the type before you read it.
It fires once per failed run, and `on_shutdown` follows it.
It fires at the step that failed, notification event.

```python
def on_build_error(error: Exception) -> None: ...
```

### `on_serve`

Fires when the dev server starts.
It is the only event that `bartleby build` does not fire.
Notification event.

```python
def on_serve(server: object, config: BartlebyConfig) -> None: ...
```

## Priority Ordering

Use `@event_priority(n)` from `bartleby.plugins` to order handlers within an event.
The handler with the highest priority runs first, and handlers without a priority default to 0.

```python
from bartleby.plugins import event_priority

@event_priority(99)
def on_page_markdown(markdown, page, config):
    return f"<!-- generated {page.title} -->\n{markdown}"
```

The decorator works on module-level functions in `hooks/*.py` and in installed plugin modules.
