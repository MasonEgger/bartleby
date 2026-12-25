---
title: "Math"
description: "Inline and block math typeset by the bundled KaTeX: the dollar-sign syntax, the markup, and when KaTeX loads."
tags:
  - markdown
---

Math is a TeX expression between dollar signs, typeset in the browser by the KaTeX copy the `base` theme bundles.

## Syntax

One pair of dollar signs sets inline math, and a pair of double dollar signs on their own lines sets a block.

````
The roots are $x = \frac{-b \pm \sqrt{b^2 - 4ac}}{2a}$.

$$
E = mc^2
$$
````

The roots are $x = \frac{-b \pm \sqrt{b^2 - 4ac}}{2a}$.

$$
E = mc^2
$$

`\(...\)` and `\[...\]` work as delimiters too.
The TeX that typesets is what KaTeX 0.16.11 supports.
The extension is `pymdownx.arithmatex` with `generic` on.

## Markup

```html
<p>The roots are <span class="arithmatex">\(x = \frac{-b \pm \sqrt{b^2 - 4ac}}{2a}\)</span>.</p>
<div class="arithmatex">\[
E = mc^2
\]</div>
```

The build writes each expression as TeX inside `span.arithmatex` or `div.arithmatex`, and KaTeX replaces the TeX with its own `.katex` markup in the browser.
A theme styles `.arithmatex`, such as letting a wide block scroll; KaTeX's stylesheet styles the rest.

## Assets

KaTeX 0.16.11 (`katex.min.css`, `katex.min.js`, `katex-auto-render.min.js`, and the woff2 fonts in `css/fonts/`) and the init script `math.js` load from the `base` theme only on a page whose body holds an `arithmatex` element.
They load from the site's own static path, and a page without math fetches none of them.
`math.js` runs KaTeX's auto-render over each `.arithmatex` element with the `\(...\)` and `\[...\]` delimiters.
Without the script, the reader sees the TeX source between its delimiters.

## Accessibility

KaTeX writes MathML beside the drawn expression, so a screen reader that reads MathML reads the math.
Describe a formula that carries the paragraph's point in words as well, for a reader whose screen reader does not.
