---
title: "Front Matter Fields"
description: "Standard fields, taxonomy values, and the custom metadata schema."
tags:
  - front matter
  - configuration
---

Every Markdown file may begin with a YAML front matter block.
Bartleby recognizes the fields below by name.
Anything else goes to `page.custom_metadata`, where a content type's `metadata` schema can validate it.
See [Front matter](../../concepts/front-matter.md) for how the three groups work together.

## Standard Fields

| Field | Type | Default | Purpose |
|-------|------|---------|---------|
| `title` | string | filename without extension | Page title. An empty title fails validation. |
| `description` | string or null | `None` | Meta description, Open Graph description, and Twitter card text |
| `date` | date | `None` | Publication date. It drives feeds, taxonomy sort order, and JSON-LD `datePublished`. Write it as `YYYY-MM-DD`; any other value fails validation. |
| `draft` | bool | `false` | When `true`, `bartleby build` skips the page unless you pass `--include-drafts`. A value that is not a boolean, such as the quoted `"true"`, fails validation. |
| `hidden` | bool | `false` | When `true`, the page is built at its URL and left off every list. A value that is not a boolean fails validation. |
| `template` | string or null | `None` | Template to use for this page |
| `url` | string or null | `None` | Replace the generated URL with a custom path |
| `url_base` | string or null | `None` | Replace only the URL base prefix. `url_format` still applies. |
| `slug` | string or null | `None` | Replace the last segment of the page's URL (the directory name for an `index.md`), and fill `{slug}` in `url_format`. |
| `authors` | list of strings | `[]` | Author keys from `.authors.yml` |

A `date`, `draft`, or `hidden` key with no value reads as an absent key.

A command that reads pages without validating them (`content`, `export` without `--include-html`, `schema taxonomies`, and `generate-skill`) prints a warning for a `date`, `draft`, or `hidden` it cannot use.
It then treats the page as having no date, as a draft, or as hidden, so a page with an unreadable `draft` value is never published and one with an unreadable `hidden` value is left off every list.

## Taxonomy Values

Any front matter key that matches a taxonomy declared in `bartleby.yml` becomes a list of taxonomy values.
Bartleby coerces every value to a string.

```yaml
tags:
  - python
  - temporal
categories:
  - devops
```

## Custom Metadata

Anything that is not a standard field or a taxonomy name goes to `page.custom_metadata`.
Bartleby keeps these YAML values:

| YAML value | In `page.custom_metadata` |
|------------|---------------------------|
| String, integer, float, boolean | The value as written |
| Date or timestamp | A date |
| List | A list of strings |
| Mapping | A mapping with string keys, nested to any depth |
| Null (`subtitle: null` or a bare `subtitle:`) | Nothing. The key is absent, so a `required` field reports it as missing. |

`content-index.json` carries the same fields with their JSON types.

A content type's `metadata` schema can constrain these fields:

```yaml
content_types:
  tutorials:
    path: tutorials/posts
    metadata:
      difficulty:
        type: string
        required: true
        choices:
          - beginner
          - intermediate
          - advanced
      last_verified:
        type: date
      featured:
        type: boolean
      view_count:
        type: integer
```

Each field takes `type` (required), `required` (default `false`), and `choices`.
The supported `type` values are:

| Type | Accepts |
|------|---------|
| `string` | Any string. Quote a value that YAML reads as a number, such as `version: "1.2"`. |
| `integer` | A whole number. A float such as `4.5` is rejected. Booleans are rejected, even though Python treats `bool` as an `int`. |
| `boolean` | `true` or `false` |
| `date` | An ISO date string or a YAML date |
| `list` | Any YAML list |

Validation runs before rendering.
Each error names the file, the field, and the problem.
The [validation guide](../../guides/posts/validate-metadata.md) shows real error output.
