---
title: "Code Blocks"
description: "Fenced code with labels, environments, prompts, line numbers, and line selection: the syntax, the markup, and the theme hooks."
tags:
  - markdown
---

A code block is a fenced block of text colored by Pygments.
markwright's fence directives add labels, environment tints, and line prefixes, and `pymdownx.highlight` adds line numbers a reader can select.

## Syntax

Three backticks and an optional language name open a block.
A directive on the first lines inside the fence changes it: `[label TEXT]` puts a title above the block, `[secondary_label TEXT]` puts one inside it, and `[environment NAME]` tints it.

````
```python
[label app.py]
from flask import Flask

app = Flask(__name__)
```
````

```python
[label app.py]
from flask import Flask

app = Flask(__name__)
```

The environment names are `local`, `second`, `third`, `fourth`, and `fifth`.
Directives stack, and flags in the info string prefix every line: `line_numbers` numbers the lines, `command` adds a `$` prompt, `super_user` adds a `#` prompt, and `custom_prefix(TEXT)` adds your own.

````
```command
[environment local]
[label server.sh]
ssh root@192.168.1.1
apt update && apt upgrade -y
```
````

```command
[environment local]
[label server.sh]
ssh root@192.168.1.1
apt update && apt upgrade -y
```

The `linenums` option of `pymdownx.highlight` numbers a block with links instead.
Click a line number to select the line, shift-click another to select a range, and copy the address to share the selection.

````
```python linenums="1"
def greet(name):
    message = f"Hello, {name}!"
    print(message)
```
````

```python linenums="1"
def greet(name):
    message = f"Hello, {name}!"
    print(message)
```

A language name after `#!` colors inline code: `` `#!python print("hello")` `` renders as `#!python print("hello")`.
The `<^>` highlight markers work inside a code block too; see [Formatting](formatting.md#highlighted-text).

The fence directives are `markwright.fence`; see [markwright's fence documentation](https://masonegger.github.io/markwright/extensions/fence/) for every directive and flag.
`markwright.fence.allowed_environments` limits the environment names, and a name outside it is a build warning; see [Error Messages](errors.md#render-warnings-from-markwright).

## Markup

```html
<div class="code-label" title="server.sh">server.sh</div>
<div class="highlight"><pre class="prefixed command environment-local"><span class="visually-hidden">Environment local. </span><span></span><code><ol><li data-prefix="$"><span id="__span-2-1"><a id="__codelineno-2-1" name="__codelineno-2-1"></a>ssh root@192.168.1.1
</span></li></ol></code></pre></div>
```

A theme styles `div.code-label` above the block, `div.secondary-code-label` inside it, `pre.environment-NAME` for the tint and the corner tag, and `pre.prefixed li[data-prefix]` for the prompts.
A block numbered with `linenums` is a plain `pre > code` whose lines each start with an `a` link to `#__codelineno-B-N` holding `span.linenos`; a selected line's span carries `is-selected` and `aria-current`.
Pygments' token classes, such as `.k` and `.s2`, carry the colors.

## Assets

`code_lines.js` loads from the `base` theme only on a page with a block numbered through `linenums`, since only that block carries `data-linenos`.
It reads a line or a range from `#__codelineno-B-N` or `#__codelineno-B-N:M` and writes the address back on a click.
With the `content.code.copy` theme feature on, each block gets a Copy button.

## Accessibility

Each environment block starts with hidden text, "Environment NAME.", so the tint is never the only cue.
Each line number link is labeled "Line N".
A label is the block's visible title, so give a block in a list of commands a `[label ...]` that says what it holds.
