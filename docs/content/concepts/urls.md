---
title: "URL Generation"
description: "Path-based defaults, url_format placeholders, and per-page overrides."
---

Bartleby assigns every page an `output_url` once, early in the build.
Cross-references, the sitemap, feeds, and the search index all read from that field.

## Default: Path-Based

Without any URL config, output URLs mirror the source path under `content/`:

| Source | Output URL |
|--------|------------|
| `content/index.md` | `/` |
| `content/about.md` | `/about/` |
| `content/guide/index.md` | `/guide/` |
| `content/guide/setup.md` | `/guide/setup/` |

URLs always end with a `/`.
Each non-index page lives in its own directory with an `index.html`.

## The `url_format` Option

A content type's `url_format` is a template string with placeholders:

```yaml
content_types:
  blog:
    path: blog/posts
    url_base: blog
    url_format: "{date:%Y/%m/%d}/{slug}"
```

A post dated 2026-03-01 in `my-post.md` lands at `/blog/2026/03/01/my-post/`.
The placeholders are `{slug}`, `{date}`, `{date:FORMAT}`, `{title}`, and `{categories}`.
`{date}` alone is the ISO date, and `FORMAT` is a strftime format.
Any other placeholder, such as `{year}`, is a config error at `content_types.<name>.url_format` when the config loads, and the hint lists the accepted ones.
One placeholder cannot sit inside another: write `{date:%Y}/{slug}`, not `{date:%Y/{slug}}`.
If `url_format` uses `{date}`, every page of the type needs a `date`.
The build fails with one error for each page without one, beside any front matter errors, and `validate` reports the same pages as `E002`:

```text
error [build_error] blog/posts/my-post.md: `content_types.blog.url_format` uses `{date}`, but this page has no date (fix: add a `date` to the page's front matter, or remove `{date}` from `content_types.blog.url_format`)
```

A page that sets `url` in its front matter needs no `date`, since the format is not used for it.

## The `url_base` Option

`url_base` sets the URL prefix.
Without `url_format`, URLs become `/{url_base}/{slug}/`.
With `url_format`, the formatted template follows the base:

| Config | Source | Output URL |
|--------|--------|------------|
| `url_base: blog` | `blog/posts/my-post.md` | `/blog/my-post/` |
| `url_base: blog`, `url_format: "{date:%Y/%m/%d}/{slug}"` | `blog/posts/my-post.md` (2026-03-01) | `/blog/2026/03/01/my-post/` |

## Per-Page Overrides

Front matter can override URL behavior for a single page.
The `url`, `url_base`, and `slug` fields each change a different part of the result.
`url` replaces the whole URL and wins over the other two.
`url_base` replaces the content type's prefix.
`slug` works on every page.
Under `url_base` or `url_format` it is the `{slug}` the URL is built from.
Without either, it replaces the last path segment, and for an `index.md` the directory name; the other pages in that directory keep their URLs:

| Source | Front matter | Output URL |
|--------|--------------|------------|
| `docs/setup.md` | `slug: install` | `/docs/install/` |
| `docs/index.md` | `slug: manual` | `/manual/` |
| `index.md` | `slug: home` | `/home/` |

The [front matter fields reference](../reference/pages/front-matter-fields.md) describes them.
A `.` or `..` in a URL resolves as it does in a browser, so `/x/../about/` is `/about/`, and no page is written outside the output directory.

## Two Pages on One URL

Each page needs an `output_url` of its own.
When two or more pages share one, the build fails with one error per URL that names every page on it, and the previous output stays as it was:

```text
error [build_error] about.md: about.md and team.md have the same output URL, /about/ (fix: set a different `url` in the front matter of one of them)
```

The hint offers `slug` too when the pages' URLs are built from their slugs.
The listings, taxonomy indexes, and term pages Bartleby generates count, so `content/tags/index.md` fails on a site with a `tags` taxonomy.
A draft counts only when drafts are built.
`validate` reports the same error as `E002`, drafts included.

## Slug Rules

The slug is the `slug` in a page's front matter, or the file name without `.md`.
A page bundle is an `index.md` in a directory of its own, and it takes the directory's name:

| Config | Source | Output URL |
|--------|--------|------------|
| `url_base: blog` | `blog/posts/my-trip/index.md` | `/blog/my-trip/` |
| `url_base: blog`, `url_format: "{date:%Y}/{slug}"` | `blog/posts/my-trip/index.md` (2026-03-01) | `/blog/2026/my-trip/` |

An `index.md` directly in the content type's `path` has no directory of its own, so its slug is `index`.

`python-slugify` produces slugs, with one Bartleby-specific change: `&` becomes `and`.
This matches Hugo and Jekyll, where "Tools & Tips" slugifies to `tools-and-tips` and not `tools-tips`.
