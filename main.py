import os
import re
from html.parser import HTMLParser
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement, tostring
from email.utils import formatdate
from datetime import datetime

import frontmatter as fm
import mistune
from pygments import highlight as pygments_highlight
from pygments.lexers import get_lexer_by_name, TextLexer
from pygments.formatters import HtmlFormatter
from pygments.util import ClassNotFound
from fasthtml.common import *

from config import SITE_NAME, PORT, NAV_LINKS, UI_STRINGS, AUTHOR

# ── Syntax-highlighting Markdown renderer ────────────────────────────────────

class TechnicalRenderer(mistune.HTMLRenderer):
    def block_code(self, code: str, info: str = None, **attrs) -> str:
        lang_clean = (info or "").strip().split()[0] if info else ""
        try:
            lexer = get_lexer_by_name(lang_clean) if lang_clean else TextLexer()
        except ClassNotFound:
            lexer = TextLexer()
        formatter = HtmlFormatter(cssclass="highlight", nowrap=False)
        highlighted = pygments_highlight(code, lexer, formatter)
        label = f'<span class="code-lang">{lang_clean}</span>' if lang_clean else ""
        copy_btn = '<button class="copy-btn" onclick="copyCode(this)" aria-label="Copy code">copy</button>'
        return f'<div class="code-block">{label}{copy_btn}{highlighted}</div>\n'

    def heading(self, text: str, level: int, **attrs) -> str:
        # Strip any HTML tags to produce a clean anchor slug
        plain = re.sub(r"<[^>]+>", "", text)
        anchor = _slugify(plain)
        return f'<h{level} id="{anchor}">{text}</h{level}>\n'


_md_renderer = TechnicalRenderer()
md = mistune.create_markdown(
    renderer=_md_renderer,
    plugins=["table", "strikethrough", "task_lists"],
)

# ── Pygments CSS (generated once at import time) ──────────────────────────────

_dark_css = HtmlFormatter(style="monokai", cssclass="highlight").get_style_defs(".highlight")
_light_css = HtmlFormatter(style="friendly", cssclass="highlight").get_style_defs(".highlight")

PYGMENTS_CSS = (
    f"[data-theme='dark'] .highlight {{ background: var(--code-bg); }}\n"
    f"[data-theme='dark'] {_dark_css}\n"
    f"[data-theme='light'] {_light_css}\n"
)

_pygments_path = Path("static/pygments.css")
_pygments_path.parent.mkdir(exist_ok=True)
_pygments_path.write_text(PYGMENTS_CSS)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    return re.sub(r"[\s_]+", "-", text)


class _TagStripper(HTMLParser):
    def __init__(self):
        super().__init__()
        self._parts: list[str] = []

    def handle_data(self, data: str):
        self._parts.append(data)

    def get_text(self) -> str:
        return " ".join(self._parts)


def _strip_html(html: str) -> str:
    p = _TagStripper()
    p.feed(html)
    return p.get_text()


def reading_time(html: str) -> int:
    words = len(_strip_html(html).split())
    return max(1, round(words / 200))


def build_toc(html: str) -> list[dict]:
    """Extract h2/h3 headings with their id anchors for ToC generation."""
    toc = []
    for m in re.finditer(r'<h([23])[^>]*id="([^"]+)"[^>]*>(.*?)</h\1>', html, re.DOTALL):
        level = int(m.group(1))
        anchor = m.group(2)
        text = re.sub(r"<[^>]+>", "", m.group(3)).strip()
        toc.append({"level": level, "anchor": anchor, "text": text})
    return toc


# ── Post loading ──────────────────────────────────────────────────────────────

def load_posts(lang: str) -> list[dict]:
    base = Path("posts") / lang
    if not base.exists():
        return []
    posts = []
    seen_slugs: dict[str, str] = {}

    for path in base.glob("*.md"):
        post = fm.load(str(path))
        if not post.get("published", False):
            continue

        title = post.get("title", path.stem)
        slug = post.get("slug") or _slugify(title)

        if slug in seen_slugs:
            raise ValueError(
                f"Slug collision: '{slug}' from '{path}' conflicts with '{seen_slugs[slug]}'"
            )
        seen_slugs[slug] = str(path)

        raw_date = post.get("date")
        content_html = md(post.content)

        posts.append({
            "slug": slug,
            "title": title,
            "date": raw_date,
            "date_str": _format_date(raw_date, lang),
            "author": post.get("author", AUTHOR),
            "description": post.get("description", ""),
            "tags": post.get("tags", []),
            "series": post.get("series", ""),
            "series_part": post.get("series_part", None),
            "toc_enabled": post.get("toc", True),
            "content_html": content_html,
            "reading_time": reading_time(content_html),
            "toc": build_toc(content_html),
            "lang": lang,
        })

    return sorted(posts, key=lambda p: p["date"] or datetime.min, reverse=True)


_MONTHS_ES = [
    "", "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]


def _format_date(raw, lang: str) -> str:
    if not raw:
        return ""
    if hasattr(raw, "strftime"):
        if lang == "es":
            return f"{raw.day} de {_MONTHS_ES[raw.month]} de {raw.year}"
        return raw.strftime("%B %d, %Y")
    return str(raw)


# Build post indexes at startup
POST_INDEX: dict[str, dict[str, dict]] = {
    "es": {p["slug"]: p for p in load_posts("es")},
    "en": {p["slug"]: p for p in load_posts("en")},
}


def get_post(slug: str, lang: str) -> dict | None:
    return POST_INDEX[lang].get(slug)


def get_all_posts(lang: str) -> list[dict]:
    return sorted(POST_INDEX[lang].values(), key=lambda p: p["date"] or datetime.min, reverse=True)


# Tag index: tag -> list of posts across all languages
TAG_INDEX: dict[str, list[dict]] = {}
for _lang in ("es", "en"):
    for _post in POST_INDEX[_lang].values():
        for _tag in _post["tags"]:
            TAG_INDEX.setdefault(_tag, []).append(_post)
for _tag in TAG_INDEX:
    TAG_INDEX[_tag].sort(key=lambda p: p["date"] or datetime.min, reverse=True)


# Series index: series_name -> posts sorted by series_part
SERIES_INDEX: dict[str, list[dict]] = {}
for _lang in ("es", "en"):
    for _post in POST_INDEX[_lang].values():
        if _post["series"]:
            SERIES_INDEX.setdefault(_post["series"], []).append(_post)
for _s in SERIES_INDEX:
    SERIES_INDEX[_s].sort(key=lambda p: p["series_part"] or 0)


def get_series_neighbors(post: dict) -> tuple[dict | None, dict | None]:
    """Return (prev_post, next_post) within the same series."""
    if not post["series"]:
        return None, None
    members = SERIES_INDEX.get(post["series"], [])
    for i, p in enumerate(members):
        if p["slug"] == post["slug"] and p["lang"] == post["lang"]:
            prev_p = members[i - 1] if i > 0 else None
            next_p = members[i + 1] if i < len(members) - 1 else None
            return prev_p, next_p
    return None, None


def load_page(path_str: str) -> str:
    path = Path(path_str)
    if not path.exists():
        return ""
    post = fm.load(str(path))
    return md(post.content)


# ── App setup ─────────────────────────────────────────────────────────────────

theme_init = Script("""
(function(){
  var m = document.cookie.match(/(?:^|;\\s*)theme=([^;]+)/);
  if (m) document.documentElement.setAttribute('data-theme', m[1]);
})();
""")

copy_script = Script("""
function copyCode(btn) {
  var block = btn.closest('.code-block').querySelector('.highlight pre');
  var text = block ? block.innerText : '';
  navigator.clipboard.writeText(text).then(function() {
    btn.textContent = 'copied!';
    setTimeout(function(){ btn.textContent = 'copy'; }, 1500);
  });
}
""")

pico_css = Link(rel="stylesheet", href="https://cdn.jsdelivr.net/npm/@picocss/pico@2/css/pico.classless.min.css")
pygments_css = Link(rel="stylesheet", href="/static/pygments.css")
custom_css = Link(rel="stylesheet", href="/static/custom.css")
inter_font = Link(
    rel="stylesheet",
    href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap",
)

DEV = os.environ.get("RAILWAY_ENVIRONMENT") is None

app = FastHTML(
    hdrs=(theme_init, inter_font, pico_css, pygments_css, custom_css, copy_script),
    htmlkw={"data-theme": "dark"},
)


# ── Components ────────────────────────────────────────────────────────────────

def _lang_toggle_href(path: str, current_lang: str) -> str:
    other = "en" if current_lang == "es" else "es"
    # /posts/es/slug  -> /posts/en/slug
    # /              -> /en/
    # /en/           -> /
    # /pages/es/about -> /pages/en/about
    if path in ("/", "/en/"):
        return "/en/" if other == "en" else "/"
    parts = path.split("/")
    for i, part in enumerate(parts):
        if part in ("es", "en"):
            parts[i] = other
            return "/".join(parts)
    return "/en/" if other == "en" else "/"


def nav_bar(lang: str, current_path: str):
    s = UI_STRINGS[lang]
    links = [Li(A(label, href=href)) for label, href in NAV_LINKS[lang]]
    lang_btn = A(s["switch_lang"], href=_lang_toggle_href(current_path, lang), cls="lang-btn")
    theme_btn = Button(
        s["toggle_theme"],
        cls="theme-btn",
        hx_post="/set-theme",
        hx_swap="none",
        hx_vals="js:{current_theme: document.documentElement.getAttribute('data-theme')}",
        onclick=(
            "var h=document.documentElement,"
            "n=h.getAttribute('data-theme')==='dark'?'light':'dark';"
            "h.setAttribute('data-theme',n);"
        ),
    )
    return Nav(
        Div(
            A(SITE_NAME, href="/" if lang == "es" else "/en/", cls="nav-brand"),
            Ul(*links, cls="nav-links"),
            Div(lang_btn, theme_btn, cls="nav-controls"),
            cls="nav-inner",
        ),
        cls="site-nav",
    )


def site_footer():
    return Footer(
        P(f"© {SITE_NAME}"),
        cls="site-footer",
    )


def _og_tags(title: str, description: str, url: str):
    base_url = f"https://{SITE_NAME}"
    return (
        Meta(property="og:type", content="article"),
        Meta(property="og:title", content=f"{title} | {SITE_NAME}"),
        Meta(property="og:description", content=description),
        Meta(property="og:url", content=f"{base_url}{url}"),
        Meta(name="description", content=description),
        Link(rel="alternate", type="application/rss+xml", title=f"{SITE_NAME} ES", href="/feed.xml"),
        Link(rel="alternate", type="application/rss+xml", title=f"{SITE_NAME} EN", href="/feed/en.xml"),
    )


def page_shell(title: str, lang: str, current_path: str, description: str = "", *content):
    return (
        Title(f"{title} | {SITE_NAME}"),
        *_og_tags(title, description, current_path),
        nav_bar(lang, current_path),
        Main(*content, cls="container"),
        site_footer(),
    )


def tag_badge(tag: str):
    return A(tag, href=f"/tags/{tag}", cls="tag")


def reading_time_badge(minutes: int, lang: str):
    s = UI_STRINGS[lang]
    return Span(f"{minutes} {s['reading_time']}", cls="reading-time")


def post_card(post: dict, lang: str):
    s = UI_STRINGS[lang]
    href = f"/posts/{lang}/{post['slug']}"
    tags = [tag_badge(t) for t in post.get("tags", [])]
    return Article(
        H2(A(post["title"], href=href)),
        P(
            Span(post["date_str"], cls="post-date"),
            Span(" · "),
            reading_time_badge(post["reading_time"], lang),
            cls="post-meta",
        ),
        P(post["description"], cls="post-description") if post.get("description") else "",
        Div(*tags, cls="post-tags") if tags else "",
        A(s["read_more"], href=href, cls="read-more"),
        cls="post-card",
    )


def toc_nav(toc: list[dict], lang: str):
    if not toc:
        return ""
    s = UI_STRINGS[lang]
    items = []
    for entry in toc:
        cls = "toc-h2" if entry["level"] == 2 else "toc-h3"
        items.append(Li(A(entry["text"], href=f"#{entry['anchor']}"), cls=cls))
    return Nav(
        P(s["toc_label"], cls="toc-label"),
        Ul(*items, cls="toc-list"),
        cls="toc-nav",
    )


def series_nav(prev_post: dict | None, next_post: dict | None, lang: str):
    s = UI_STRINGS[lang]
    items = []
    if prev_post:
        href = f"/posts/{prev_post['lang']}/{prev_post['slug']}"
        items.append(A(f"{s['series_prev']} {prev_post['title']}", href=href, cls="series-prev"))
    if next_post:
        href = f"/posts/{next_post['lang']}/{next_post['slug']}"
        items.append(A(f"{next_post['title']} {s['series_next']}", href=href, cls="series-next"))
    if not items:
        return ""
    return Nav(*items, cls="series-nav")


def post_page_content(post: dict, lang: str):
    s = UI_STRINGS[lang]
    back_href = "/" if lang == "es" else "/en/"
    tags = [tag_badge(t) for t in post.get("tags", [])]
    prev_p, next_p = get_series_neighbors(post)

    show_toc = post["toc_enabled"] and len(post["toc"]) >= 3
    toc_el = toc_nav(post["toc"], lang) if show_toc else ""

    series_label = ""
    if post["series"] and post["series_part"]:
        series_label = Span(
            f"{s['series_part']} {post['series_part']}: {post['series']}",
            cls="series-label",
        )

    return (
        Header(
            series_label,
            H1(post["title"]),
            P(
                Span(post["date_str"], cls="post-date"),
                Span(" · "),
                reading_time_badge(post["reading_time"], lang),
                cls="post-meta",
            ),
            Div(*tags, cls="post-tags") if tags else "",
            cls="post-header",
        ),
        Div(
            toc_el,
            Div(NotStr(post["content_html"]), cls="post-body"),
            cls="post-layout",
        ),
        series_nav(prev_p, next_p, lang) if (prev_p or next_p) else "",
        Div(
            A(s["back_to_blog"], href=back_href, cls="back-link"),
            cls="post-footer",
        ),
    )


def not_found_page(lang: str):
    s = UI_STRINGS[lang]
    back_href = "/" if lang == "es" else "/en/"
    return Div(
        H1("404"),
        P(s["not_found"]),
        P(s["not_found_detail"], cls="post-meta"),
        A(s["back_to_blog"], href=back_href, cls="back-link"),
        cls="not-found",
    )


def blog_index_content(posts: list[dict], lang: str):
    s = UI_STRINGS[lang]
    cards = [post_card(p, lang) for p in posts]
    return (
        Div(
            H1(SITE_NAME),
            P(s["rss_description"], cls="page-subtitle"),
            cls="page-header",
        ),
        Div(*cards, cls="post-list") if cards else P(s["no_posts"], cls="post-meta"),
    )


# ── RSS helpers ───────────────────────────────────────────────────────────────

def _build_rss(lang: str) -> str:
    s = UI_STRINGS[lang]
    base = f"https://{SITE_NAME}"
    root = Element("rss", version="2.0")
    root.set("xmlns:atom", "http://www.w3.org/2005/Atom")
    channel = SubElement(root, "channel")
    SubElement(channel, "title").text = s["rss_title"]
    SubElement(channel, "link").text = base
    SubElement(channel, "description").text = s["rss_description"]
    SubElement(channel, "language").text = lang
    atom_link = SubElement(channel, "atom:link")
    feed_path = "/feed.xml" if lang == "es" else "/feed/en.xml"
    atom_link.set("href", f"{base}{feed_path}")
    atom_link.set("rel", "self")
    atom_link.set("type", "application/rss+xml")

    for post in get_all_posts(lang)[:20]:
        item = SubElement(channel, "item")
        SubElement(item, "title").text = post["title"]
        SubElement(item, "link").text = f"{base}/posts/{lang}/{post['slug']}"
        SubElement(item, "guid").text = f"{base}/posts/{lang}/{post['slug']}"
        SubElement(item, "description").text = post.get("description", "")
        raw = post["date"]
        if hasattr(raw, "timetuple"):
            import time
            SubElement(item, "pubDate").text = formatdate(time.mktime(raw.timetuple()))

    return '<?xml version="1.0" encoding="UTF-8"?>\n' + tostring(root, encoding="unicode")


# ── Routes — Spanish (default) ───────────────────────────────────────────────

@app.get("/")
@app.get("/posts/es/")
def blog_index_es(req):
    posts = get_all_posts("es")
    return page_shell("Blog", "es", "/", UI_STRINGS["es"]["rss_description"],
                      *blog_index_content(posts, "es"))


@app.get("/posts/es/{slug}")
def blog_post_es(req, slug: str):
    post = get_post(slug, "es")
    if not post:
        return page_shell("No encontrado", "es", f"/posts/es/{slug}", "",
                          not_found_page("es"))
    return page_shell(post["title"], "es", f"/posts/es/{slug}",
                      post.get("description", ""), *post_page_content(post, "es"))


@app.get("/pages/es/about")
def about_es(req):
    html = load_page("pages/es/about.md")
    return page_shell("Sobre mí", "es", "/pages/es/about", "",
                      Div(NotStr(html), cls="about-body"))


# ── Routes — English ──────────────────────────────────────────────────────────

@app.get("/en/")
@app.get("/posts/en/")
def blog_index_en(req):
    posts = get_all_posts("en")
    return page_shell("Blog", "en", "/en/", UI_STRINGS["en"]["rss_description"],
                      *blog_index_content(posts, "en"))


@app.get("/posts/en/{slug}")
def blog_post_en(req, slug: str):
    post = get_post(slug, "en")
    if not post:
        return page_shell("Not Found", "en", f"/posts/en/{slug}", "",
                          not_found_page("en"))
    return page_shell(post["title"], "en", f"/posts/en/{slug}",
                      post.get("description", ""), *post_page_content(post, "en"))


@app.get("/pages/en/about")
def about_en(req):
    html = load_page("pages/en/about.md")
    return page_shell("About", "en", "/pages/en/about", "",
                      Div(NotStr(html), cls="about-body"))


# ── Routes — Tags ─────────────────────────────────────────────────────────────

@app.get("/tags/")
def tags_index(req):
    sorted_tags = sorted(TAG_INDEX.items(), key=lambda kv: len(kv[1]), reverse=True)
    items = [
        Li(
            A(tag, href=f"/tags/{tag}", cls="tag"),
            Span(f" ({len(posts)})", cls="tag-count"),
        )
        for tag, posts in sorted_tags
    ]
    # Detect lang from Accept-Language or default es
    lang = "es"
    s = UI_STRINGS[lang]
    return page_shell(s["all_tags"], lang, "/tags/", "",
        Div(
            H1(s["all_tags"]),
            Ul(*items, cls="tag-cloud"),
            cls="tags-page",
        )
    )


@app.get("/tags/{tag}")
def tag_view(req, tag: str):
    posts = TAG_INDEX.get(tag, [])
    lang = "es"
    s = UI_STRINGS[lang]
    es_posts = [p for p in posts if p["lang"] == "es"]
    en_posts = [p for p in posts if p["lang"] == "en"]

    sections = []
    if es_posts:
        sections.append(H2("Español"))
        sections.extend([post_card(p, "es") for p in es_posts])
    if en_posts:
        sections.append(H2("English"))
        sections.extend([post_card(p, "en") for p in en_posts])

    content = Div(
        H1(f"{s['tag_posts']} #{tag}"),
        Div(*sections, cls="post-list") if sections else P(s["no_posts"], cls="post-meta"),
        cls="tags-page",
    )
    return page_shell(f"#{tag}", lang, f"/tags/{tag}", "", content)


# ── Routes — RSS ──────────────────────────────────────────────────────────────

@app.get("/feed.xml")
def rss_es(req):
    return Response(_build_rss("es"), media_type="application/rss+xml; charset=utf-8")


@app.get("/feed/en.xml")
def rss_en(req):
    return Response(_build_rss("en"), media_type="application/rss+xml; charset=utf-8")


# ── Theme toggle ──────────────────────────────────────────────────────────────

@app.post("/set-theme")
async def set_theme(req):
    form = await req.form()
    current = form.get("current_theme", "dark")
    new_theme = "light" if current == "dark" else "dark"
    resp = Response(status_code=204)
    resp.set_cookie("theme", new_theme, max_age=60 * 60 * 24 * 365, samesite="lax", path="/")
    return resp


# ── Static files ──────────────────────────────────────────────────────────────

@app.get("/static/{fname:path}")
async def static_files(fname: str):
    return FileResponse(f"static/{fname}")


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    dev = os.environ.get("RAILWAY_ENVIRONMENT") is None
    serve(port=PORT, reload=dev)
