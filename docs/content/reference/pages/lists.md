---
title: "Lists"
description: "Bulleted, numbered, definition, and task lists: the syntax, the markup, and the theme hooks."
tags:
  - markdown
---

A list is a run of items: bulleted, numbered, a definition list of terms, or a task list of checkboxes.

## Bulleted and Numbered Lists

A dash starts a bullet, and a number and a period start a numbered item.
Indent by four spaces to nest a list.

````
- Install Bartleby
- Make a site
    1. Run `bartleby new site mysite`
    2. Run `bartleby serve` inside it
````

- Install Bartleby
- Make a site
    1. Run `bartleby new site mysite`
    2. Run `bartleby serve` inside it

A numbered list always counts from 1, whatever numbers you type, so `3.` as the first item still renders as item 1.

## Definition Lists

A term on one line and a colon on the next define it.
Indent the definition's text by four spaces after the colon.

````
Front matter
:   The YAML block at the top of a page.

Content type
:   A directory of pages that share a listing and a set of options.
````

Front matter
:   The YAML block at the top of a page.

Content type
:   A directory of pages that share a listing and a set of options.

The extension is Python-Markdown's `def_list`.

## Task Lists

Square brackets after a list dash draw a checkbox, checked with an `x`.

````
- [x] Run `bartleby serve`
- [x] Edit the home page
- [ ] Add a page of your own
````

- [x] Run `bartleby serve`
- [x] Edit the home page
- [ ] Add a page of your own

The extension is `pymdownx.tasklist`.

## Markup

```html
<ul>
<li>Install Bartleby</li>
<li>Make a site<ol>
<li>Run <code>bartleby new site mysite</code></li>
</ol>
</li>
</ul>

<dl>
<dt>Front matter</dt>
<dd>The YAML block at the top of a page.</dd>
</dl>

<ul class="task-list">
<li class="task-list-item"><input type="checkbox" aria-label="Run bartleby serve" disabled checked/> Run <code>bartleby serve</code></li>
</ul>
```

A theme styles `ul`, `ol`, `dl`, `dt`, and `dd` inside its prose, and `ul.task-list` and `li.task-list-item` for a task list, which both bundled themes draw without bullets.
The checkboxes are disabled: a reader sees them but cannot change them.

## Assets

Lists load no script.

## Accessibility

Bartleby's accessibility pass names each task checkbox after its item's text, so a screen reader reads "Run bartleby serve, checkbox, checked" rather than an unnamed checkbox.
A nested list stays nested in the markup, so its level is announced.
Use a definition list for terms and their meanings, since a screen reader announces it as one.
