---
title: "Tooltips"
description: "Tooltips for titled links, abbreviations, and footnotes: the syntax, the shared tooltip markup, and the tooltip script."
tags:
  - markdown
---

A tooltip is a short text that shows beside a link or a word on hover and on keyboard focus.
Bartleby draws one styled tooltip for a titled link, an abbreviation, and a footnote reference, in place of the browser's own.

## Link Titles

Text in double quotes after a link's address is its title, and the title is the tooltip.

````
Start again from [the home page](../../index.md "The first page of the site").
````

Start again from [the home page](../../index.md "The first page of the site").

## Abbreviations

A line that starts with an asterisk and the term in square brackets defines an abbreviation, and every use of the term on the page shows its meaning.
The definition line can sit anywhere on the page and does not render.

````
The HTML spec is maintained by the WHATWG.

*[HTML]: HyperText Markup Language
*[WHATWG]: Web Hypertext Application Technology Working Group
````

The HTML spec is maintained by the WHATWG.

*[HTML]: HyperText Markup Language
*[WHATWG]: Web Hypertext Application Technology Working Group

The extension is Python-Markdown's `abbr`.
A footnote reference shows its note the same way; see [Footnotes](footnotes.md).

## Markup

```html
<a href="/" title="The first page of the site">the home page</a>
<abbr tabindex="0" title="HyperText Markup Language">HTML</abbr>
<div id="bartleby-tooltip" class="tooltip" role="tooltip">HyperText Markup Language</div>
```

Bartleby's accessibility pass adds `tabindex="0"` to each `abbr` with a title, so a keyboard user can focus it.
The script appends one `div.tooltip` with `role="tooltip"` inside `main` and fills it for whichever trigger is open; a theme styles `.tooltip` and the dotted underline on `abbr`.

## Assets

`tooltips.js` and the shared positioner `floating.js` load from the `base` theme only on a page whose body holds an `abbr`, a footnote reference, or a link with its own `title`.
A `data-title` set through an attribute list does not count as a title.
While the tooltip shows, the script moves the trigger's `title` into `data-bartleby-title`, so the browser draws no second tooltip, and links the trigger to the tooltip with `aria-describedby`; it puts both back when the tooltip hides.
Without the script, the browser shows the title as its own tooltip on hover.

## Accessibility

The tooltip opens on hover and on focus, stays open while the pointer rests on the trigger or on the tooltip, and Escape hides it, which is what WCAG 2.2 success criterion 1.4.13 asks of content on hover or focus.
The trigger is described by the tooltip while it is open, so a screen reader reads the title after the link text or the term.
Keep a title short and never the only place a fact appears, since a touch screen has no hover.
