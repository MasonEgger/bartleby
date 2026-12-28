---
title: "Grids"
description: "Card grids and block grids: the [grid ...] and [card] syntax, the grid cards class, the markup, and the theme hooks."
tags:
  - markdown
---

A grid lays content out in columns, and a card is a ruled box inside one.
Bartleby styles markwright's `[grid ...]` directives and the `grid cards` class names.

## Syntax

A `[grid cards]` line turns the list after it into a grid of cards.
`[grid]` makes a grid with no card boxes.

````
[grid cards]

- Admonitions call out a note or a warning.
- Annotations put a note beside a line of code.
- Diagrams draw a flowchart from a few lines of text.
````

[grid cards]

- Admonitions call out a note or a warning.
- Annotations put a note beside a line of code.
- Diagrams draw a flowchart from a few lines of text.

A `[grid N]` line and a `[/grid]` line wrap any blocks in a grid of N columns, from 1 to 6.
Each `[card]` and `[/card]` pair inside it is one card.

````
[grid 3]

[card]

Write a page in Markdown under `content/`.

[/card]

[card]

Run `bartleby build` to render the site.

[/card]

[card]

Upload the `site/` folder to any static host.

[/card]

[/grid]
````

[grid 3]

[card]

Write a page in Markdown under `content/`.

[/card]

[card]

Run `bartleby build` to render the site.

[/card]

[card]

Upload the `site/` folder to any static host.

[/card]

[/grid]

A grid with no count fits as many columns as the width allows.
`cards` and a count combine, as in `[grid cards 2]`.
The extension is `markwright.grid`; see [markwright's grid documentation](https://masonegger.github.io/markwright/extensions/grid/) for nesting and escaping a directive.

An HTML block with `class="grid cards"` is a grid too, and each of its direct children is one card.
Both bundled themes keep that class name styled for pages written for it, though a `[grid ...]` directive is the spelling markwright documents.

## Markup

```html
<ul class="mw-grid mw-grid-cards">
<li>Admonitions call out a note or a warning.</li>
...
</ul>

<div class="mw-grid mw-grid-cols-3">
<div class="mw-card">
<p>Write a page in Markdown under <code>content/</code>.</p>
</div>
...
</div>
```

A theme styles `.mw-grid` as a CSS grid, `.mw-grid-cols-1` to `.mw-grid-cols-6` for a fixed count, and `.mw-card` and the items of `.mw-grid-cards` as cards.
Both bundled themes stack every grid into one column at phone width, drop a list grid's bullets, and draw a card as a ruled box with no colored edge.

## Assets

Grids load no script.

## Accessibility

A list grid stays a list, so a screen reader announces its item count.
The cards read in source order, left to right and then down, which is also the order on a phone, so write them in the order they make sense.
