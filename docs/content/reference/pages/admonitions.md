---
title: "Admonitions"
description: "Callouts and collapsible sections: the !!! and ??? syntax, the markup, and the theme hooks."
tags:
  - markdown
---

An admonition is a callout box with a type, such as a note or a warning.
A collapsible admonition is the same box drawn as a `details` element that the reader opens and closes.

## Syntax

`!!!` starts a callout, followed by the type and an optional title in double quotes.
Indent the body by four spaces.

````
!!! warning "Check Before You Deploy"

    Set `site.url` in `bartleby.yml` first.
````

!!! warning "Check Before You Deploy"

    Set `site.url` in `bartleby.yml` first.

`???` starts a collapsible section that is closed, and `???+` starts one that is open.

````
??? note "Click to Expand"

    This text was hidden until you opened it.

???+ tip "Open by Default"

    This one starts open.
````

??? note "Click to Expand"

    This text was hidden until you opened it.

???+ tip "Open by Default"

    This one starts open.

Without a title, the box is titled with its type word.
An empty title, `""`, draws the box with no title line.

The two bundled themes style these types: `note`, `abstract`, `info`, `tip`, `success`, `question`, `warning`, `failure`, `danger`, `bug`, `example`, and `quote`.
Any other word is a valid type and renders with the `info` icon and the default look.

The extensions are Python-Markdown's `admonition` and `pymdownx.details`.

## Markup

```html
<div class="admonition warning">
<p class="admonition-title"><svg aria-hidden="true" class="admonition-icon" focusable="false" viewBox="0 0 16 16">...</svg><span class="visually-hidden">Warning: </span>Check Before You Deploy</p>
<p>Set <code>site.url</code> in <code>bartleby.yml</code> first.</p>
</div>

<details class="note">
<summary><svg aria-hidden="true" class="admonition-icon" focusable="false" viewBox="0 0 16 16">...</svg><span class="visually-hidden">Note: </span>Click to Expand</summary>
<p>This text was hidden until you opened it.</p>
</details>
```

A theme styles `.admonition` and `details` by the type class beside them, `.admonition-title` and `summary` for the title line, and `.admonition-icon` for the icon.
`???+` adds the `open` attribute to `details`.
The icon and the hidden type word come from Bartleby's accessibility pass; see [Markdown Extensions](markdown-extensions.md#accessibility-pass) for the icon each type gets and how a theme replaces one.

## Assets

Admonitions load no script.
The box, the tint, and the icon are the theme's CSS and an inline SVG.

## Accessibility

The icon is hidden from assistive technology, and a custom title is preceded by hidden text that reads the type word, as in "Warning: Check Before You Deploy", so a screen reader user hears the type whatever the title says.
The type is shown by the icon and the title, never by the tint alone.
Pick the type that matches what the box says, since it is read aloud.
A box with an empty title has no title line, so neither the icon nor the type word is there; keep that form for a box whose type the reader does not need.
