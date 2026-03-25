# jath.cl — Blog Requirements & Developer Guide

## Stack

| Layer | Tool |
|---|---|
| Framework | FastHTML (Python 3.13) |
| Styling | PicoCSS v2 classless + custom technical theme |
| Markdown | Mistune 3.x + TechnicalRenderer |
| Syntax highlighting | Pygments (server-side, no JS) |
| Frontmatter | python-frontmatter |
| Package manager | uv |
| Server | Uvicorn (via FastHTML `serve()`) |

---

## Running the Blog

```bash
uv run python main.py
# Runs at http://localhost:5003 with live reload
```

---

## Project Structure

```
jath.cl/
├── main.py              # App: routes, components, post loader, renderers
├── config.py            # Site constants, nav links, i18n strings (es/en)
├── posts/
│   ├── es/              # Spanish posts (DEFAULT — served at /)
│   └── en/              # English posts (served at /en/)
├── pages/
│   ├── es/about.md
│   └── en/about.md
├── static/
│   ├── custom.css       # Technical theme on top of PicoCSS
│   └── pygments.css     # Auto-generated on startup (syntax highlight CSS)
├── pyproject.toml
├── Procfile             # Railway deployment
└── REQUIREMENTS.md      # This file
```

---

## URL Structure

| URL | Description |
|---|---|
| `/` | Spanish blog index (default language) |
| `/en/` | English blog index |
| `/posts/es/{slug}` | Spanish post |
| `/posts/en/{slug}` | English post |
| `/tags/` | All tags with post counts |
| `/tags/{tag}` | Posts filtered by tag (both languages) |
| `/pages/es/about` | Spanish about page |
| `/pages/en/about` | English about page |
| `/feed.xml` | RSS feed (Spanish) |
| `/feed/en.xml` | RSS feed (English) |
| `/set-theme` | POST — sets dark/light cookie |
| `/static/{path}` | Static file serving |

---

## Adding a Blog Post

1. Create a `.md` file in `posts/es/` or `posts/en/`
2. Filename convention: `YYYYMMDD-slug.md` (for filesystem sorting; not used as slug)
3. Add frontmatter:

```yaml
---
title: "Your Post Title"
date: 2026-04-01
author: jath
published: true
slug: your-post-slug          # optional — derived from title if absent
description: "Short excerpt shown on the index card."
tags:
  - python
  - devops
series: "series-name"         # optional — groups into a series
series_part: 1                # optional — position within series
toc: true                     # optional — generate ToC (default: true)
---

Post content here...
```

4. Restart the server — the post index is built at startup.

### Frontmatter Fields

| Field | Required | Description |
|---|---|---|
| `title` | Yes | Shown in card, page header, and `<title>` |
| `date` | Yes | `YYYY-MM-DD` — used for sorting |
| `published` | Yes | `true` to make visible |
| `author` | No | Defaults to `jath` |
| `slug` | No | URL segment — derived from `title` if absent |
| `description` | No | Excerpt on index card, og:description |
| `tags` | No | List of topic strings |
| `series` | No | Groups post into a named series |
| `series_part` | No | Integer position in series |
| `toc` | No | Generate table of contents (default `true`) |

> **Note:** slugs must be unique per language. The server raises `ValueError` on startup on collision.

---

## Syntax Highlighting

Code blocks are highlighted server-side by Pygments. No JavaScript required.

Use fenced code blocks with a language identifier:

````markdown
```python
def hello():
    return "world"
```
````

Supported languages: any Pygments lexer name (`python`, `bash`, `yaml`, `go`, `rust`, `sql`, etc.).

`static/pygments.css` is generated automatically at startup. Dark mode uses the `monokai` style; light mode uses `friendly`.

---

## Series

Posts with the same `series` value are linked together. On each post page, prev/next navigation shows automatically.

```yaml
series: "kubernetes-internals"
series_part: 1
```

Posts are ordered by `series_part`. The series name is displayed as a label above the post title.

---

## Table of Contents

The ToC is generated from `h2` and `h3` headings in the post. It appears as a sticky sidebar on desktop, and collapses to a top section on mobile.

- ToC only appears if there are **3 or more headings** (h2/h3).
- Disable per-post with `toc: false` in frontmatter.
- Headings automatically receive `id` attributes for anchor links.

---

## Dark / Light Mode

- **Default:** dark
- **Toggle:** `☀ / ☾` button in nav — switches instantly via `onclick`, no page reload
- **Persistence:** 1-year cookie; inline script in `<head>` reads it before first paint

---

## Bilingual Support

- Spanish (`es`) is the default — served at `/`, `/posts/es/{slug}`
- English (`en`) at `/en/`, `/posts/en/{slug}`
- The lang toggle in the nav mirrors the current page in the other language
- Each language has its own independent post index
- Tags page (`/tags/`) aggregates posts from both languages

---

## Adding a Static Page

1. Create `pages/es/my-page.md` and `pages/en/my-page.md`
2. Add routes to `main.py`:

```python
@app.get("/pages/es/my-page")
def my_page_es(req):
    html = load_page("pages/es/my-page.md")
    return page_shell("Mi Página", "es", "/pages/es/my-page", "",
                      Div(NotStr(html), cls="about-body"))
```

3. Add nav links in `config.py`:

```python
NAV_LINKS = {
    "es": [..., ("Mi Página", "/pages/es/my-page")],
    "en": [..., ("My Page",   "/pages/en/my-page")],
}
```

---

## RSS

- Spanish feed: `/feed.xml` — last 20 posts
- English feed: `/feed/en.xml` — last 20 posts
- Both feeds include `<atom:link>` self-reference
- `<link>` tags in `<head>` point to both feeds for autodiscovery

---

## Deployment (Railway)

```
web: uvicorn main:app --host 0.0.0.0 --port $PORT
```

The `PORT` environment variable is read in `config.py`. Defaults to `5003` in development.
