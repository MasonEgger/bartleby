---
title: "Data Tables"
description: "Pipe tables with alignment and sorting: the syntax, the markup, and the bundled tablesort."
tags:
  - markdown
---

A data table is a grid of rows and columns drawn with pipes and dashes.
Every table with a header row sorts by any column.

## Syntax

The first row is the header, and the dash row under it separates it from the body.
A colon in the dash row sets alignment: on the left, on both sides, or on the right.

````
| Flag | Prompt | Use it for |
| :--- | :----: | ---------: |
| `command` | `$` | shell commands |
| `super_user` | `#` | commands run as root |
| `custom_prefix(TEXT)` | your text | other consoles |
````

| Flag | Prompt | Use it for |
| :--- | :----: | ---------: |
| `command` | `$` | shell commands |
| `super_user` | `#` | commands run as root |
| `custom_prefix(TEXT)` | your text | other consoles |

Click a column header, or focus it and press Enter or Space, to sort the rows by that column; a second press reverses the order.
The extension is Python-Markdown's `tables`.

## Markup

```html
<table tabindex="0">
<thead>
<tr>
<th style="text-align: left;">Flag</th>
<th style="text-align: center;">Prompt</th>
<th style="text-align: right;">Use it for</th>
</tr>
</thead>
<tbody>
<tr>
<td style="text-align: left;"><code>command</code></td>
...
</tr>
</tbody>
</table>
```

Bartleby's accessibility pass adds `tabindex="0"`.
When the script runs, each header it can sort carries the `sortable` class, `tabindex="0"`, and `aria-sort`.
Both bundled themes draw the sort state on `th.sortable` as a shape glyph read from `aria-sort`: an idle glyph in muted text, then an ascending or a descending one.

## Assets

tablesort 5.2.1 (`tablesort.min.js`) and its init script `tables.js` load from the `base` theme only on a page with a data table.
A numbered code block in the `table` style is a `table.highlighttable`; it does not count as a data table and never sorts.
`tables.js` attaches tablesort to each table with a `thead`, makes each header focusable and operable by Enter or Space, and seeds `aria-sort="none"` on the headers.

## Accessibility

The table is focusable, so a keyboard user can scroll a wide table sideways.
The sort direction is read from `aria-sort` and drawn as a glyph, never by color alone.
Give every table a header row: the `table-missing-header` lint rule warns on a table without one, and a table without a `thead` does not sort.
