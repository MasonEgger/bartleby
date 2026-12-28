---
title: "Formatting"
description: "Inline text formatting: highlighted, marked, inserted, and deleted text, sub and superscripts, keys, Critic Markup, and smart symbols."
tags:
  - markdown
---

Formatting is the inline markup inside a paragraph beyond bold, italic, and code.
Each kind below is its own extension, and all of them load on every build.

## Highlighted Text

Wrap text in `<^>` markers to highlight it.
The markers work in prose, in inline code, and inside code blocks.
A backslash in front of a marker prints it as typed, which is how the source below shows the syntax.

````
This sentence has a \<^>highlighted phrase\<^> in it.

Check the `config.\<^>timeout\<^>` value.
````

This sentence has a <^>highlighted phrase<^> in it.

Check the `config.<^>timeout<^>` value.

The extension is `markwright.highlight`; see [markwright's highlight documentation](https://masonegger.github.io/markwright/extensions/highlight/).

## Marked, Inserted, and Deleted Text

Two equals signs mark text, two carets insert it, and two tildes delete it.
One caret sets a superscript and one tilde a subscript.

````
This is ==marked text==, ^^inserted text^^, and ~~deleted text~~.

The formula x^2^ and the molecule H~2~O.
````

This is ==marked text==, ^^inserted text^^, and ~~deleted text~~.

The formula x^2^ and the molecule H~2~O.

The extensions are `pymdownx.mark`, `pymdownx.caret`, and `pymdownx.tilde`.

## Keyboard Keys

Two plus signs around a key combination draw the keys, joined by `+`.

````
Press ++ctrl+alt+delete++ to open the task manager.
````

Press ++ctrl+alt+delete++ to open the task manager.

The extension is `pymdownx.keys`, and its key names, such as `ctrl`, `cmd`, and `enter`, are the ones pymdownx documents.

## Critic Markup

Critic Markup shows proposed edits inline: additions, deletions, substitutions, comments, and highlights.
It runs before a code fence can protect its text, so the source below is written as escaped HTML; on your own pages, type the plain markers.

<pre><code>Proposed edit: {&#43;+added text+&#43;}, {&#45;-removed text-&#45;}, and {~&#126;old~&gt;new~&#126;}.
{&#61;=Highlighted text=&#61;}{&gt;&gt;A comment about it.&lt;&lt;}</code></pre>

Proposed edit: {++added text++}, {--removed text--}, and {~~old~>new~~}.
{==Highlighted text==}{>>A comment about it.<<}

The extension is `pymdownx.critic`, in its default view mode, which shows the edits.

## Smart Symbols

Common character sequences become typographic symbols.

````
(c) 2026, (tm), (r), 1/2, 3/4, +/-, =/=, -->, <--, <-->
````

(c) 2026, (tm), (r), 1/2, 3/4, +/-, =/=, -->, <--, <-->

The extension is `pymdownx.smartsymbols`.

## Markup

```html
<mark>highlighted phrase</mark>
<mark>marked text</mark>
<ins>inserted text</ins>
<del>deleted text</del>
x<sup>2</sup> H<sub>2</sub>O
<span class="keys"><kbd class="key-control">Ctrl</kbd><span>+</span><kbd class="key-alt">Alt</kbd><span>+</span><kbd class="key-delete">Del</kbd></span>
<ins class="critic">added text</ins>
<del class="critic">removed text</del>
<mark class="critic">Highlighted text</mark><span class="critic comment">A comment about it.</span>
```

Both highlight markers and `==` render as `mark`, so a theme styles them with one rule.
A theme styles `mark`, `ins`, `del`, `kbd` inside `span.keys`, and the `.critic` elements, and both bundled themes give `mark` a translucent tint.
Smart symbols are plain characters and need no style.

## Assets

Formatting loads no script.

## Accessibility

Most screen readers do not announce `mark`, `ins`, or `del` by default, so a highlight, an insertion, or a deletion that changes what a sentence means needs words that say so as well.
Each key is its own `kbd` element and reads as its name.
