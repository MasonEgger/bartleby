---
title: "Buttons"
description: "Links drawn as buttons: the [button ...] line, the md-button class, the markup, and the theme hooks."
tags:
  - markdown
---

A button is a link drawn as a button.
Bartleby styles two spellings: markwright's `[button ...]` line and the `md-button` class set through an attribute list.

## Syntax

A `[button URL TEXT]` line is a button.
Add `primary` before the URL to fill it with the accent color.

````
[button primary #markup Jump to the Markup]

[button cli.md Read the CLI Reference]
````

[button primary #markup Jump to the Markup]

[button cli.md Read the CLI Reference]

The line must stand alone, and each button needs a line of its own: two `[button ...]` shortcodes on one line render as one button whose text holds the second.
A `.md` URL is a cross-reference, rewritten to the page's output URL like any Markdown link.
The extension is `markwright.button`; see [markwright's button documentation](https://masonegger.github.io/markwright/extensions/button/) for the full grammar.

An attribute list adds the `md-button` class to any link, and `md-button--primary` fills it.

````
[Read the CLI Reference](cli.md){ .md-button }
````

[Read the CLI Reference](cli.md){ .md-button }

## Markup

```html
<p><a class="mw-button mw-button-primary" href="#markup">Jump to the Markup</a></p>
<p><a class="mw-button" href="/reference/pages/cli/">Read the CLI Reference</a></p>
<p><a class="md-button" href="/reference/pages/cli/">Read the CLI Reference</a></p>
```

A theme styles `a.mw-button` and `a.md-button` as the outlined button, and `mw-button-primary` and `md-button--primary` as the filled one.
The button is a plain `a` element with no inline style.

## Assets

Buttons load no script.

## Accessibility

A button is a link, so it reads as a link and follows the link's address.
Give it text that names where it goes, since "Read more" alone fails the `link-generic-text` lint rule.
The focus ring is the theme's, pinned at a 3:1 contrast in both bundled themes.
