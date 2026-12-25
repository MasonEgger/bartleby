---
title: Feature Tour
description: Every Markdown feature Bartleby renders, each shown as its source followed by the result.
---

Each section below shows the Markdown you write in a code block, then the result it produces right after it.
Copy a source block into any page under `content/` to use it.
When you no longer need this page, delete `content/tour/` and its entry in the `nav` section of `bartleby.yml`.

## Admonitions

### Callouts

`!!!` starts a callout.
The word after it picks the style: `note`, `tip`, `warning`, `danger`, and more.
The type is announced to screen readers and shown as an icon, so a custom title never hides it.

````
!!! warning "Check Before You Deploy"

    Set `site.url` in `bartleby.yml` first.
````

!!! warning "Check Before You Deploy"

    Set `site.url` in `bartleby.yml` first.

### Collapsible Sections

`???` starts a section that is closed until the reader opens it.
`???+` starts one that is open.

````
??? note "Click to expand"

    This text was hidden until you opened it.

???+ tip "Open by default"

    This one starts open.
````

??? note "Click to expand"

    This text was hidden until you opened it.

???+ tip "Open by default"

    This one starts open.

## Annotations

Put `[annotate]` on its own line before a block, write `(1)` where a note belongs, and follow the block with a numbered list.
Each marker becomes a numbered button that opens its note beside it.
Click it, tap it, or press Enter on it; Escape closes the note.

### In Prose

````
[annotate]
A build writes the whole site (1) into one folder.

1. The folder is `site/` unless `output_dir` names another.
````

[annotate]
A build writes the whole site (1) into one folder.

1. The folder is `site/` unless `output_dir` names another.

### In a Code Block

In a code comment, `(1)!` replaces the whole comment with the marker, so the Copy button never copies it.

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

## Buttons

### Button Lines

A `[button URL TEXT]` line is a link drawn as a button.
Add `primary` before the URL to fill it with the accent color.
Put each button on its own line.

````
[button primary #content-tabs Jump to Content Tabs]

[button ../index.md Go to the home page]
````

[button primary #content-tabs Jump to Content Tabs]

[button ../index.md Go to the home page]

### Attribute Lists

Curly braces after an element add a class or an ID.
The theme styles the `md-button` class, so this link renders as a button.

````
[Back to the home page](../index.md){ .md-button #tour-button }
````

[Back to the home page](../index.md){ .md-button #tour-button }

## Code Blocks

### Labels

Add a label above a code block with `[label TEXT]` as the first line inside the fence.

````
```python
[label app.py]
from flask import Flask

app = Flask(__name__)
```
````

```python
[label app.py]
from flask import Flask

app = Flask(__name__)
```

### Secondary Labels

Add a second label inside the block with `[secondary_label TEXT]`.
It works well for showing output.

````
```
[secondary_label Output]
Hello, world!
```
````

```
[secondary_label Output]
Hello, world!
```

### Environments

Tint a block with `[environment NAME]` to tell server environments apart.
The names are `local`, `second`, `third`, `fourth`, and `fifth`.
The name also shows as a tag in the block's corner, and `[label NAME]` gives the block a title that says what it is.

````
```
[environment local]
ssh user@local-server
```
````

```
[environment local]
ssh user@local-server
```

````
```
[environment third]
ssh user@production-server
```
````

```
[environment third]
ssh user@production-server
```

### Line Numbers and Prompts

Flags in the info string prefix every line.
`line_numbers` numbers the lines, `command` adds a `$` prompt, `super_user` adds a `#` prompt, and `custom_prefix(TEXT)` adds your own.

````
```line_numbers,python
from flask import Flask

app = Flask(__name__)

@app.route("/")
def hello():
    return "Hello!"
```
````

```line_numbers,python
from flask import Flask

app = Flask(__name__)

@app.route("/")
def hello():
    return "Hello!"
```

````
```command
sudo apt update
sudo apt install nginx
```
````

```command
sudo apt update
sudo apt install nginx
```

````
```custom_prefix(mysql>)
SELECT * FROM users;
```
````

```custom_prefix(mysql>)
SELECT * FROM users;
```

### Selecting Lines

A block numbered with `pymdownx.highlight`'s own `linenums` option links every line.
Click a line number to select that line, shift-click another to select a range, and copy the address to share it.

````
```python linenums="1"
def greet(name):
    message = f"Hello, {name}!"
    print(message)
```
````

```python linenums="1"
def greet(name):
    message = f"Hello, {name}!"
    print(message)
```

### Directives Combined

Flags and directives stack.

````
```command
[environment local]
[label server.sh]
ssh root@192.168.1.1
apt update && apt upgrade -y
```
````

```command
[environment local]
[label server.sh]
ssh root@192.168.1.1
apt update && apt upgrade -y
```

### Highlight Markers

Wrap text in `<^>` markers to highlight it.
The markers work in prose, in inline code, and inside code blocks.
A backslash in front of a marker prints it literally, which is how the sources here show the syntax.

````
This sentence has a \<^>highlighted phrase\<^> in it.

Check the `config.\<^>timeout\<^>` value.

```python
def greet(name):
    print(f"Hello, \<^>{name}\<^>!")
```
````

This sentence has a <^>highlighted phrase<^> in it.

Check the `config.<^>timeout<^>` value.

```python
def greet(name):
    print(f"Hello, <^>{name}<^>!")
```

### Inline Code Highlighting

A language name and a colon turn inline code into highlighted code.

````
The `#!python print("hello")` call writes a line.
````

The `#!python print("hello")` call writes a line.

## Content Tabs

Two spellings make a tab set.
Tabs that share a label switch together: pick Python in one set and the other set follows.

### Equals Signs

Each `===` line starts a tab.
Indent the tab's content by four spaces.

````
=== "Python"

    ```python
    print("Hello")
    ```

=== "Bash"

    ```bash
    echo "Hello"
    ```
````

=== "Python"

    ```python
    print("Hello")
    ```

=== "Bash"

    ```bash
    echo "Hello"
    ```

### Tab Directives

Each `[tab NAME]` line starts a tab and `[/tab]` ends it, so the content needs no indent.

````
[tab Python]

```python
print("Hello")
```

[/tab]

[tab Output]

```
Hello
```

[/tab]
````

[tab Python]

```python
print("Hello")
```

[/tab]

[tab Output]

```
Hello
```

[/tab]

## Data Tables

Pipes and dashes draw a table.
A colon in the dash row sets alignment.
Click a column header, or focus it and press Enter, to sort the rows by that column.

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

## Diagrams

A fence tagged `mermaid` draws a diagram in the browser, in colors that follow the light and dark modes.
The `accTitle:` and `accDescr:` lines give the diagram a name and a description for screen readers.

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

## Footnotes

A bracketed caret marks a note, and a matching line defines it.
Hover over the number, or focus it, to read the note without leaving the paragraph.

````
Bartleby builds the site in one pass.[^pass]

[^pass]: There is no incremental build; every run rebuilds every page.
````

Bartleby builds the site in one pass.[^pass]

[^pass]: There is no incremental build; every run rebuilds every page.

## Formatting

### Marked Text

Two equals signs mark text.

````
This is ==marked text==.
````

This is ==marked text==.

### Inserted Text and Superscript

Two carets insert text.
One caret sets a superscript.

````
This is ^^inserted text^^ and x^2^.
````

This is ^^inserted text^^ and x^2^.

### Deleted Text and Subscript

Two tildes delete text.
One tilde sets a subscript.

````
This is ~~deleted text~~ and H~2~O.
````

This is ~~deleted text~~ and H~2~O.

### Keyboard Keys

Two plus signs around a key combination draw the keys.

````
Press ++ctrl+alt+delete++ to open the task manager.
````

Press ++ctrl+alt+delete++ to open the task manager.

### Critic Markup

Critic Markup shows proposed edits inline: additions, deletions, substitutions, comments, and highlights.

Critic Markup runs before a code fence can protect its text, so this source is written as escaped HTML to print the markers.
On your own pages, type the plain markers.

<pre><code>Proposed edit: {&#43;+added text+&#43;}, {&#45;-removed text-&#45;}, and {~&#126;old~&gt;new~&#126;}.
{&#61;=Highlighted text=&#61;}{&gt;&gt;A comment about it.&lt;&lt;}</code></pre>

Proposed edit: {++added text++}, {--removed text--}, and {~~old~>new~~}.
{==Highlighted text==}{>>A comment about it.<<}

### Smart Symbols

Common character sequences become typographic symbols.

````
(c) 2026, (tm), (r), 1/2, 3/4, +/-, =/=, -->, <--, <-->
````

(c) 2026, (tm), (r), 1/2, 3/4, +/-, =/=, -->, <--, <-->

## Grids

### List Grids

A `[grid cards]` line turns the list after it into a grid of cards.
Use `[grid]` for a grid with no card borders.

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

### Block Grids

A `[grid N]` line and a `[/grid]` line wrap any blocks in a grid of N columns, from 1 to 6.
Each `[card]` and `[/card]` pair inside it is one card.
On a phone the columns stack into one.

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

## Icons and Emoji

### Icons

Wrap a pack name and an icon name in colons.
Bartleby ships the full Octicons and Lucide sets, and the icon is drawn inline in the text color, so the page loads no icon font.
Octicon names end in their size, as in `:octicons-rocket-16:`, and Lucide names have no size, as in `:lucide-feather:`.
A class in curly braces after the icon sets its size: `.lg`, `.xl`, or `.xxl`.

````
Ship it :octicons-rocket-16:{ .lg }
Write it down :lucide-feather:{ .xl }
````

Ship it :octicons-rocket-16:{ .lg }
Write it down :lucide-feather:{ .xl }

### Emoji

Wrap a shortcode in colons.
The result is the character itself, so the page loads no image for it.

````
:smile: :tada: :rocket:
````

:smile: :tada: :rocket:

## Images

### Alignment

`align=left` or `align=right` in curly braces after an image floats it beside the text.
On a phone the image drops below the text and centers.

````
![The second slide](slide-2.svg){ align=left width="200" }

This paragraph wraps around the image on its right side.
The next heading starts below the image.
````

![The second slide](slide-2.svg){ align=left width="200" }

This paragraph wraps around the image on its right side.
The next heading starts below the image.

### Figures with Captions

A `caption` block wraps the paragraph above it in a figure.

````
![A blue slide](slide-1.svg)

/// caption
A figure with a caption.
///
````

![A blue slide](slide-1.svg)

/// caption
A figure with a caption.
///

### Lightbox

A `[lightbox URL ALT TEXT]` line shows the image and opens it full size in a viewer when the reader clicks it or presses Enter on it.
Escape, the Close button, or a click outside the image closes the viewer.

````
[lightbox slide-3.svg The third slide]
````

[lightbox slide-3.svg The third slide]

### Slideshow

List one or more image URLs.
Relative paths work, so images that sit next to the page travel with it.

````
[slideshow slide-1.svg slide-2.svg slide-3.svg]
````

[slideshow slide-1.svg slide-2.svg slide-3.svg]

### Image Compare

Two image URLs make a slider that wipes between them.

````
[compare before.svg after.svg]
````

[compare before.svg after.svg]

## Lists

### Bulleted and Numbered Lists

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

### Definition Lists

A term on one line and a colon on the next define it.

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

### Task Lists

Square brackets after a list dash draw a checkbox.

````
- [x] Run `bartleby serve`
- [x] Edit the home page
- [ ] Add a page of your own
````

- [x] Run `bartleby serve`
- [x] Edit the home page
- [ ] Add a page of your own

## Math

Dollar signs wrap math.
One pair is inline, two pairs set a block.
Bartleby bundles KaTeX and loads it only on a page that has math, so the math typesets with no request to another site.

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

## Tooltips

A tooltip shows on hover and on keyboard focus, and Escape hides it.

### Link Titles

Text in quotes after a link's address becomes its tooltip.

````
Start again from [the home page](../index.md "The first page of the site").
````

Start again from [the home page](../index.md "The first page of the site").

### Abbreviations

An asterisk line defines an abbreviation, and every use of it on the page shows its meaning.

````
The HTML spec is maintained by the WHATWG.

*[HTML]: HyperText Markup Language
````

The HTML spec is maintained by the WHATWG.

*[HTML]: HyperText Markup Language

## Embeds

Embeds sit on a line of their own.
They load live, as soon as the page opens.
See the README for how to hold one back until the reader clicks it.

### YouTube

The video ID, then an optional height and width in pixels.

````
[youtube jNQXAC9IVRw]
````

[youtube jNQXAC9IVRw]

### CodePen

The user name, the pen's hash, then flags such as `dark`, `css`, or a height.

````
[codepen MattCowley vwPzeX]
````

[codepen MattCowley vwPzeX]

### Twitter

A tweet URL, then flags such as `dark`, `left`, or a width.

````
[twitter https://twitter.com/jack/status/20]
````

[twitter https://twitter.com/jack/status/20]

### Instagram

A post URL, then flags such as `caption`, `left`, or a width.

````
[instagram https://www.instagram.com/p/CkQuv3_LRgS]
````

[instagram https://www.instagram.com/p/CkQuv3_LRgS]

## Not Shown Here

`pymdownx.snippets` includes the text of another file with a `--8<--` line.
It needs a file to include, so this page leaves it out.
