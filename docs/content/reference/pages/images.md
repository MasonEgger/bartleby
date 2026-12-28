---
title: "Images"
description: "Images with alignment, captions, and a lightbox viewer: the syntax, the markup, and the lightbox script."
tags:
  - markdown
---

An image is a Markdown image with alt text.
An attribute list floats it beside the text, a `caption` block wraps it in a figure, and a `[lightbox ...]` line opens it full size in a viewer.

## Alignment

`align=left` or `align=right` in curly braces after an image floats it beside the text that follows.

````
![The second sample slide](/images/slide-2.svg){ align=left width="200" }

This paragraph wraps around the image on its right side.
The next heading starts below the image.
````

![The second sample slide](/images/slide-2.svg){ align=left width="200" }

This paragraph wraps around the image on its right side.
The next heading starts below the image.

On a phone the image drops below the text and centers.
The attributes come from Python-Markdown's `attr_list`.

## Figures with Captions

A `caption` block after an image wraps the paragraph above it in a figure.

````
![The first sample slide](/images/slide-1.svg)

/// caption
A figure with a caption.
///
````

![The first sample slide](/images/slide-1.svg)

/// caption
A figure with a caption.
///

The extension is `pymdownx.blocks.caption`.

## Lightbox

A `[lightbox URL ALT TEXT]` line shows the image and opens it full size when the reader clicks it or presses Enter on it.

````
[lightbox /images/slide-3.svg The third sample slide]
````

[lightbox /images/slide-3.svg The third sample slide]

The line must stand alone, and the URL is one word with no spaces.
Escape, the Close button, or a click outside the image closes the viewer.
The extension is `markwright.lightbox`; see [markwright's lightbox documentation](https://masonegger.github.io/markwright/extensions/lightbox/).

## Markup

```html
<p><img align="left" alt="The second sample slide" src="/images/slide-2.svg" width="200"></p>

<figure>
<p><img alt="The first sample slide" src="/images/slide-1.svg"></p>
<figcaption>
<p>A figure with a caption.</p>
</figcaption>
</figure>

<p><a class="mw-lightbox" href="/images/slide-3.svg"><img src="/images/slide-3.svg" alt="The third sample slide" /></a></p>
```

A theme styles `img[align="left"]` and `img[align="right"]` as floats, `figure` and `figcaption` for a captioned image, and `a.mw-lightbox` for the thumbnail.
The viewer is one `dialog.lightbox` element from the `base` theme's `partials/lightbox.html`, holding `.lightbox-frame`, `button.lightbox-close`, and `img.lightbox-image`, which a theme styles too.

## Assets

`lightbox.js` loads from the `base` theme, and the viewer dialog is placed inside `main`, only on a page whose body holds an `a.mw-lightbox` link.
The script copies the image's address and alt text into the dialog and opens it as a modal.
A click with a modifier key, such as Ctrl, keeps the link's own behavior, and without the script the link opens the image file.
Alignment and captions load no script.

## Accessibility

Every image needs alt text that says what it shows: the `image-missing-alt` lint rule fails an image with none, and `image-alt-is-filename` warns on alt text that is a file name or a bare word such as "image".
For a lightbox, the alt text after the URL is the thumbnail's alt text and the viewer's, so the line needs it even though markwright accepts a line without it.
The viewer is a modal dialog labeled "Image viewer", so the rest of the page is inert while it is open, and closing it returns focus to the thumbnail.
