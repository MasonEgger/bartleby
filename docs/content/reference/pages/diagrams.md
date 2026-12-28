---
title: "Diagrams"
description: "Mermaid diagrams from a mermaid fence: the syntax, the markup, and the bundled Mermaid."
tags:
  - markdown
---

A diagram is a flowchart, sequence diagram, or another Mermaid chart written as text in a fence.
The bundled Mermaid draws it in the browser in the page's color mode.

## Syntax

Tag a fence with `mermaid` and write the diagram inside.
The `accTitle:` and `accDescr:` lines name and describe the diagram for screen readers.

````
```mermaid
flowchart LR
    accTitle: How a page is built
    accDescr: A Markdown file goes through the renderer and the templates to a web page.
    source[Markdown file] --> renderer[Renderer]
    renderer --> templates[Theme templates]
    templates --> page[Web page]
```
````

```mermaid
flowchart LR
    accTitle: How a page is built
    accDescr: A Markdown file goes through the renderer and the templates to a web page.
    source[Markdown file] --> renderer[Renderer]
    renderer --> templates[Theme templates]
    templates --> page[Web page]
```

Only a closed fence whose info string is exactly `mermaid` is a diagram, and a mermaid fence inside a longer outer fence, like the source above, stays a code listing.
Write the fence at column 0 with a blank line before and after it; a fence in a list item or inside another block is not supported.
The extension is `markwright.mermaid`; see [markwright's mermaid documentation](https://masonegger.github.io/markwright/extensions/mermaid/) for the contract.
The diagram grammar is Mermaid's own, at the bundled version.

## Markup

```html
<pre class="mermaid">flowchart LR
    accTitle: How a page is built
    ...
</pre>
```

The diagram text is HTML-escaped inside `pre.mermaid`, with no `code` element, so the fence directives and Pygments never see it.
When Mermaid draws it, the `pre` holds an `svg`.
Both bundled themes draw `pre.mermaid` as a plain centered figure with none of the code block surface, scale a wide diagram down to the column width, and draw no environment tag on it.

## Assets

Mermaid 13.0.0 (`mermaid.min.js`, about 2.7 MB) and its init script `mermaid_init.js` load from the `base` theme only on a page whose body holds a `pre.mermaid` block, so a page without a diagram fetches neither.
`mermaid_init.js` starts Mermaid with `securityLevel: 'strict'`, draws each block with the `default` theme in light mode and the `dark` theme in dark mode, and draws it again when the reader switches color mode.
Mermaid makes no request to another host.
Without the script, the reader sees the diagram source in a preformatted block.

## Accessibility

Mermaid puts `accTitle:` in the drawn `svg` as its title and `accDescr:` as its description, so give every diagram both lines.
Write the description as the sentence a reader who cannot see the diagram needs, such as the steps of the flow in order.
