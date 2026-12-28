---
title: "Content Tabs"
description: "Tab sets from === lines or [tab NAME] blocks: the syntax, the shared markup, and the linked-tabs script."
tags:
  - markdown
---

A content tab set shows one of several blocks at a time, picked by a row of labels.
Two spellings make the same markup, and sets on one page that share a label switch together.

## Syntax

Each `=== "Name"` line starts a tab of a `pymdownx.tabbed` set.
Indent the tab's content by four spaces.

````
=== "Python"

    ```python
    print("Hello")
    ```

=== "Bash"

    ```bash
    echo "Hello"
    ```
````

=== "Python"

    ```python
    print("Hello")
    ```

=== "Bash"

    ```bash
    echo "Hello"
    ```

Each `[tab NAME]` line starts a tab of a `markwright.tabs` set and `[/tab]` ends it, so the content needs no indent.

````
[tab Python]

```python
print("Hello")
```

[/tab]

[tab Output]

```
Hello
```

[/tab]
````

[tab Python]

```python
print("Hello")
```

[/tab]

[tab Output]

```
Hello
```

[/tab]

Pick Python in either set above and the other set follows, because both have a tab labeled Python.
Consecutive tabs join one set, and the first tab is selected.
See [markwright's tabs documentation](https://masonegger.github.io/markwright/extensions/tabs/) for nesting and escaping a directive, and [Markdown Extensions](markdown-extensions.md#pymdownx) for the `pymdownx.tabbed` options Bartleby sets.

## Markup

Both spellings emit the `pymdownx.tabbed` alternate style; a `[tab NAME]` set adds `mw-tabs` and its own input ids.

```html
<div class="tabbed-set tabbed-alternate mw-tabs" data-tabs="1:2">
<input checked="checked" type="radio" id="mw-tab-1-1" name="mw-tab-1" />
<input type="radio" id="mw-tab-1-2" name="mw-tab-1" />
<div class="tabbed-labels">
<label for="mw-tab-1-1">Python</label>
<label for="mw-tab-1-2">Output</label>
</div>
<div class="tabbed-content">
<div class="tabbed-block">...</div>
<div class="tabbed-block">...</div>
</div>
</div>
```

A theme styles `.tabbed-set`, `.tabbed-labels` and its `label` elements, and `.tabbed-block`, and shows the block whose radio input is checked.
The same rules cover both spellings, so a theme needs no `mw-tabs` rule.

## Assets

`linked_tabs.js` loads from the `base` theme only on a page whose body holds a `tabbed-set`.
Picking a tab picks the tab with the same label text in every other set on the page.
Without the script, each set still switches on its own, since the switching is radio inputs and CSS.

## Accessibility

The tabs are radio inputs with labels, so a keyboard user moves between them with the arrow keys and a screen reader reads each label.
Give each tab a label that names its content, and use the same label for the same content across sets.
