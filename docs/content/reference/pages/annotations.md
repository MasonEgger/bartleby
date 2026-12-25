---
title: "Annotations"
description: "Numbered notes beside prose or code: the [annotate] syntax, the markup, and the annotations script."
tags:
  - markdown
---

An annotation is a numbered marker inside a block that opens a note beside it.
The notes are an ordered list written after the block.

## Syntax

Put `[annotate]` on its own line before a block, write `(N)` where note N belongs, and follow the block with an ordered list.

````
[annotate]
A build writes the whole site (1) into one folder.

1. The folder is `site/` unless `output_dir` names another.
````

[annotate]
A build writes the whole site (1) into one folder.

1. The folder is `site/` unless `output_dir` names another.

In a code comment, `(N)!` replaces the whole comment with the marker, so the comment text does not show and the Copy button does not copy it.

````
[annotate]

```python
from flask import Flask

app = Flask(__name__)  # (1)!
```

1. `__name__` tells Flask where the app's files are.
````

[annotate]

```python
from flask import Flask

app = Flask(__name__)  # (1)!
```

1. `__name__` tells Flask where the app's files are.

A number with no matching list item is left as written.
The extension is `markwright.annotate`.
See [markwright's annotate documentation](https://masonegger.github.io/markwright/extensions/annotate/) for annotations inside list items, nested annotations, and the rest of the grammar.

## Markup

```html
<p class="mw-annotated">A build writes the whole site <a class="mw-annotation" href="#mw-annotation-1-1">1</a> into one folder.</p>
<ol class="mw-annotations" data-mw-version="1">
<li id="mw-annotation-1-1">The folder is <code>site/</code> unless <code>output_dir</code> names another.</li>
</ol>
```

The annotated block carries `mw-annotated`, each marker is an `a.mw-annotation` link to its note, and the notes are the `ol.mw-annotations` list, with ids in the `mw-annotation-B-N` form (block B, note N).
When the script runs, it adds `js-annotations` to the root element, which tells the theme to hide the note lists on screen.
An open note is a `div.annotation-popover` placed after the annotated block, and its marker carries `is-open`.
Both bundled themes draw the marker as a numbered circle and the popover as a floating card.

## Assets

`annotations.js` and the shared positioner `floating.js` load from the `base` theme only on a page whose body holds an `ol.mw-annotations` list.
A click, a tap, or Enter on a marker opens its note, and a second press closes it.
Escape closes the note and returns focus to the marker, and a press anywhere outside the note closes it.
There is no hover preview.
Without the script, each marker is a plain link that jumps to its note in the list.

## Accessibility

The script names each marker "Annotation N" and sets `aria-expanded` and `aria-controls` on it, and the open note follows the block in the document, so Tab moves from the marker into a link inside the note.
Print and a page without JavaScript keep the note lists visible.
Write each note so it reads on its own, since a screen reader user may reach the list before the block.
