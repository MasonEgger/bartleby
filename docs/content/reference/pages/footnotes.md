---
title: "Footnotes"
description: "Numbered footnotes with a tooltip preview: the [^name] syntax, the markup, and the tooltip script."
tags:
  - markdown
---

A footnote is a numbered reference in the text that links to a note at the end of the page.
The reader can also read the note in a tooltip without leaving the paragraph.

## Syntax

A bracketed caret and a name mark the reference, and a line that starts with the same marker and a colon defines the note.
The definition can sit anywhere on the page.
The notes are numbered in the order their definitions appear, so write the definitions in the order of their references to keep the numbers rising through the text.

````
Bartleby builds the site in one pass.[^pass]

[^pass]: There is no incremental build; every run rebuilds every page.
````

Bartleby builds the site in one pass.[^pass]

[^pass]: There is no incremental build; every run rebuilds every page.

Indent the lines after the first by four spaces to give a note more than one paragraph.
The extension is Python-Markdown's `footnotes`.

## Markup

```html
<p>Bartleby builds the site in one pass.<sup id="fnref:pass"><a class="footnote-ref" href="#fn:pass">1</a></sup></p>
...
<div class="footnote">
<hr>
<ol>
<li id="fn:pass">
<p>There is no incremental build; every run rebuilds every page.&#160;<a class="footnote-backref" href="#fnref:pass" title="Jump back to footnote 1 in the text">&#8617;</a></p>
</li>
</ol>
</div>
```

A theme styles `a.footnote-ref` for the number, `div.footnote` for the note list at the end of the page, and `a.footnote-backref` for the link back.
The tooltip is the shared `div.tooltip` described in [Tooltips](tooltips.md#markup).

## Assets

`tooltips.js` and the shared positioner `floating.js` load from the `base` theme only on a page with a footnote reference, an abbreviation, or a titled link.
Hovering over or focusing a reference shows its note in the tooltip.
The back link's own title never shows a tooltip.
Without the script, the reference is a plain link to the note.

## Accessibility

The reference is a link, so a keyboard user reaches the note by Tab and Enter as well as through the tooltip, and the back link returns to the place in the text.
Escape hides the tooltip, and the pointer can rest on it without it closing.
Write a note that reads on its own, since it is read out of the paragraph's context.
