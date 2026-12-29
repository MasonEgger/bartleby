---
title: "Template Context"
description: "Every variable available inside a Jinja2 template."
tags:
  - templates
---

Bartleby builds one context for each page and unpacks it into the template render.
The keys below are always present.

## Top-Level Keys

### `site`

The site config, as a dict.

```jinja2
{{ site.title }}
{{ site.url }}
{{ site.description }}
{{ site.author }}
{{ site.default_image }}
{{ site.language }}
{{ site.twitter }}
```

### `page`

The page being rendered.
It is the `Page` object itself, so every attribute is reachable in a template.

| Attribute | Type | Notes |
|-----------|------|-------|
| `title` | string | The page title |
| `description` | string or null | |
| `date` | date or null | |
| `content` | string | Rendered HTML body |
| `url` | string | The output URL, with a trailing `/` |
| `readtime` | int or null | Set when the content type has `readtime: true` |
| `excerpt` | string | The excerpt as plain text, with the Markdown syntax removed. Feeds and `llms.txt` use it. Empty when the content type has no `excerpt_separator`. |
| `excerpt_html` | string | The same excerpt rendered to HTML. Listing templates use it. |
| `authors` | list | `Author` objects with `key`, `name`, `description`, `avatar`, and `url`. An unknown key stays a plain string. |
| `taxonomies` | dict of lists | For example `{"tags": ["python"]}` |
| `taxonomy_links` | dict of lists | The same terms as links. Each entry has `term` and `url`, for example `{"tags": [{"term": "python", "url": "/blog/tags/python/"}]}`. A post in a content type links to that type's term page, which lists its siblings. A page outside any content type links to the global term page. `url` is null when the term has no page, so check it before building an anchor. |
| `custom_metadata` | dict | Front matter fields that are neither standard nor taxonomy names |
| `rejected_fields` | dict | A `date`, `draft`, or `hidden` value Bartleby could not use, as written. Always empty in a template, because metadata validation fails the build first. |
| `toc` | list | Table of contents entries from the Markdown render |
| `asset_usage` | dict of bools | Which bundled assets the page needs, read from its rendered HTML. The table below lists the flags. |
| `previous`, `next` | Page or null | Neighbors in navigation order |
| `content_type_name` | string or null | The page's content type |
| `draft` | bool | The draft flag |
| `hidden` | bool | The hidden flag. A hidden page is built at its URL and left off every list. |
| `source_path` | path | The source file, relative to `content/`. Generated pages use a path that starts with `__generated__`. |
| `abs_source_path` | path | The source file's absolute path |
| `generated` | bool | `true` for a listing or taxonomy page that the build created, `false` for a page read from `content/` |
| `raw_content` | string | The Markdown body after the front matter, before shortcodes run |
| `rendered_content` | string | Rendered HTML body. `content` is the same value. |
| `output_url` | string | The output URL. `url` is the same value. |
| `author_keys` | list of strings | The `authors` front matter keys, before Bartleby resolves them into `authors` |
| `taxonomy_values` | dict of lists | The taxonomy terms from front matter. `taxonomies` is the same value. |
| `template_override` | string or null | The `template` front matter value |
| `url_override` | string or null | The `url` front matter value |
| `url_base_override` | string or null | The `url_base` front matter value |
| `slug_override` | string or null | The `slug` front matter value |

`asset_usage` holds these flags.
Each is `true` when the rendered body holds the markup in its row, and the `base` layout loads the bundled files only then.
A code span or a code sample that shows the markup does not count.

| Flag | Markup That Sets It | Bundled Files It Loads |
|------|---------------------|------------------------|
| `uses_math` | Math, as `<span class="arithmatex">` or `<div class="arithmatex">` | KaTeX: `css/katex.min.css`, `js/katex.min.js`, `js/katex-auto-render.min.js`, and `js/math.js` |
| `uses_tables` | A `<table>` other than a numbered code block's `<table class="highlighttable">` | The table sorter: `js/tablesort.min.js` and `js/tables.js` |
| `uses_tooltips` | An `<abbr>` with a `title`, a footnote reference (`<a class="footnote-ref">`), or an `<a>` with its own `title` | The tooltips: `js/floating.js` and `js/tooltips.js` |
| `uses_code_lines` | A numbered code block, whose line numbers are a `<span>` with `data-linenos` | The line selection script: `js/code_lines.js` |
| `uses_tabs` | A content tab set, a `<div>` whose class starts with `tabbed-set` | The linked tabs script: `js/linked_tabs.js` |
| `uses_annotations` | An annotation list, `<ol class="mw-annotations">` | The annotation popover: `js/floating.js` and `js/annotations.js` |
| `uses_mermaid` | A diagram, `<pre class="mermaid">` | Mermaid: `js/mermaid.min.js` and `js/mermaid_init.js` |
| `uses_lightbox` | A lightbox link, `<a class="mw-lightbox">` | The image dialog: `js/lightbox.js` and `partials/lightbox.html` |

To read a custom field:

```jinja2
{% if page.custom_metadata.difficulty %}
<span class="difficulty difficulty-{{ page.custom_metadata.difficulty }}">
  {{ page.custom_metadata.difficulty }}
</span>
{% endif %}
```

### `nav`

The resolved navigation, a list of `NavItem` objects.
Each item has `title`, `url`, `children`, `page`, `is_section`, `index_url`, and `external`.
`external` is true when the entry's target is a URL with a scheme, such as `https://example.org/x`, and `url` is then that URL as written.

```jinja2
{% for item in nav %}
  {% if item.url %}<a href="{{ item.url }}">{{ item.title }}</a>
  {% else %}<span>{{ item.title }}</span>{% endif %}
{% endfor %}
```

### `pages`

Every page in the build, including generated taxonomy and listing pages.

### `taxonomies`

A mapping with two scopes:

```python
{
  "global": {"tags": TaxonomyData, "categories": TaxonomyData, ...},
  "by_content_type": {"blog": {"tags": TaxonomyData}, ...},
}
```

Each `TaxonomyData` has `name`, `terms` (a dict keyed by the slugified term, before `slug_format` is applied), and `content_type` (`None` for the global scope).
Each term is a `TaxonomyTerm` with `name` (the first spelling in source-path order), `slug`, `pages` (the pages that carry the term), and `count`.

### `config`

The full parsed `BartlebyConfig`.
Templates read theme settings from `config.theme`, which has `name`, `features`, `tokens`, `color_mode`, `icon_packs`, `logo`, and `favicon`.
`color_mode` holds only `default`, and `logo` and `favicon` are root-relative URLs or `None`.
The bundled themes render them, so a custom header can include `partials/logo.html` to show the logo.
They read the AI toggles from `config.ai`.

### `build`

```python
{
  "date": datetime.date,        # build date
  "bartleby_version": str,      # the running Bartleby version
}
```

`date` is the build date, and `bartleby_version` is the version of the running Bartleby.

### `data`

Files from `data/`, keyed by file stem.
See [Customization seams](../../concepts/customization-seams.md).

### `extra_css` and `extra_js`

Lists of the paths from `config.extra_css` and `config.extra_js`.
Templates render `<link>` and `<script>` tags from them:

```jinja2
{% for css in extra_css %}
<link rel="stylesheet" href="/{{ css.lstrip('/') }}">
{% endfor %}
```

### `seo`

A prebuilt SEO payload:

```python
{
  "og": {"og:title": ..., "og:description": ..., "og:type": ..., ...},
  "twitter": {"twitter:card": ..., "twitter:title": ..., ...},
  "canonical": "https://example.com/page-url/",
}
```

The `partials/seo_meta.html` partial in the `base` theme loops over these values to emit the `<meta>` tags.

### `feed_links`

A list of `{type, href, title}` dicts, one for each feed that applies to the page.
The base layout renders them as `<link rel="alternate">` tags.

### `markdown_url`

The root-relative URL of the page's Markdown variant, such as `/blog/posts/first/index.md`, or `None` when the page has no variant.
The `base` layout renders `<link rel="alternate" type="text/markdown">` only when this value is set, so the link and the file always agree.

### `jsonld`

The page's JSON-LD block as a serialized string.
The `partials/jsonld.html` partial in the `base` theme prints it inside a `<script type="application/ld+json">` tag.

## Listing Pages

A listing page is a generated page, one per content type, or one per pagination page when the type enables pagination.
It renders with the `list` template type.
The context is the one above, and the page's `custom_metadata` carries these keys:

| Key | Type | Notes |
|-----|------|-------|
| `listing_kind` | string | Always `content_type` |
| `posts` | list of Page | The content type's published pages, newest first. With pagination, only the pages on this listing page. |
| `intro_content` | string | The HTML of `content/<type>/index.md`, or an empty string. With pagination, only the first listing page has it. |
| `paginator` | PaginatorPage | Present only when the content type enables pagination |

A `PaginatorPage` has `items`, `page_number`, `total_pages`, `has_next`, `has_prev`, `next_url`, `prev_url`, and `page_range`.
`next_url` and `prev_url` are `None` at the ends of the range.

## Taxonomy Pages

A taxonomy page is a generated page for a taxonomy index or for one term, at the global scope and at each content type's scope.
An index renders with the `taxonomy_index` template type and a term page with the `taxonomy` type.
The page's `custom_metadata` carries these keys:

| Key | Type | Notes |
|-----|------|-------|
| `taxonomy_name` | string | The taxonomy, such as `tags` |
| `taxonomy_kind` | string | `index` or `term` |
| `taxonomy_term` | string | The term name. Term pages only. |
| `posts` | list of Page | The pages that carry the term. Term pages only. |

## Global Functions

### `feature(name)`

Returns `True` when `name` is in the site's `theme.features` list.
Themes use it to switch markup on and off:

```jinja2
{% if feature('search') %}
  {% include "partials/search_trigger.html" %}
{% endif %}
```
