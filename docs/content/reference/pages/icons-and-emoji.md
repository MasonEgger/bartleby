---
title: "Icons and Emoji"
description: "Inline Octicons and Lucide icons and emoji shortcodes: the :pack-name: syntax, the size classes, the markup, and the theme hooks."
tags:
  - markdown
---

An icon is an inline SVG from a bundled pack, and an emoji is a Unicode character, both written as a shortcode between colons.
Neither loads a font or an image from another host.

## Icons

Wrap a pack prefix and an icon name in colons.
The `base` theme ships the full Octicons and Lucide sets.
Octicon names end in their size, as in `:octicons-rocket-16:` or `:octicons-rocket-24:`, and Lucide names have none, as in `:lucide-feather:`.
A class in curly braces after the icon sets its size: `.lg`, `.xl`, or `.xxl`, and `.middle` aligns it to the middle of the line.

````
Ship it :octicons-rocket-16:{ .lg }
Write it down :lucide-feather:{ .xl }
````

Ship it :octicons-rocket-16:{ .lg }
Write it down :lucide-feather:{ .xl }

A name the pack does not hold stays as typed.
`theme.icon_packs` switches a pack off, as in `lucide: false`, and `markwright.icons.packs` in `bartleby.yml` adds a prefix of your own or points a bundled one at another directory of SVG files; see [Configuration](configuration.md).
The extension is `markwright.icons`; see [markwright's icons documentation](https://masonegger.github.io/markwright/extensions/icons/).

## Emoji

Wrap an emoji shortcode in colons.

````
:smile: :tada: :rocket:
````

:smile: :tada: :rocket:

The extension is `pymdownx.emoji` on the `twemoji` index with the `to_alt` generator, so the result is the character itself.
See [Markdown Extensions](markdown-extensions.md#pymdownx) to render images instead.

## Markup

```html
<span aria-hidden="true" class="mw-icon lg"><svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16"><path d="..."></path></svg></span>
```

An icon is a `span.mw-icon` around the pack's SVG, with the size class from the attribute list beside it.
A theme sizes `.mw-icon` to the text by default and `.mw-icon.lg`, `.xl`, and `.xxl` larger, and both bundled themes fill an SVG with no `fill` of its own in the text color, so an icon follows the light and dark modes.
An emoji is a plain character with no element around it.

## Assets

Icons and emoji load no script.
Each icon's SVG is inlined into the page at build time.

## Accessibility

An icon is hidden from assistive technology, so it never carries meaning alone.
Put text beside an icon, and inside a link or a button always give the text as well, since a link that holds only an icon has no name and fails the `link-empty` lint rule.
A screen reader reads an emoji by its Unicode name, so use one where that name fits the sentence.
