import os

SITE_NAME = "jath.cl"
DEFAULT_LANG = "es"
SUPPORTED_LANGS = ["es", "en"]
AUTHOR = "jath"
PORT = int(os.environ.get("PORT", 5003))

NAV_LINKS = {
    "es": [("Blog", "/"), ("Temas", "/tags/"), ("Sobre mí", "/pages/es/about")],
    "en": [("Blog", "/en/"), ("Topics", "/tags/"), ("About", "/pages/en/about")],
}

UI_STRINGS = {
    "es": {
        "read_more": "Leer →",
        "back_to_blog": "← Volver",
        "toggle_theme": "☀ / ☾",
        "switch_lang": "English",
        "not_found": "Página no encontrada.",
        "not_found_detail": "Este artículo no existe o fue movido.",
        "posted_on": "Publicado el",
        "by": "por",
        "tags": "Etiquetas",
        "reading_time": "min de lectura",
        "all_tags": "Todos los temas",
        "no_posts": "Sin publicaciones aún.",
        "series_prev": "← Anterior",
        "series_next": "Siguiente →",
        "series_part": "Parte",
        "toc_label": "En este artículo",
        "tag_posts": "Artículos sobre",
        "rss_title": "jath.cl — Blog técnico",
        "rss_description": "Artículos técnicos sobre tecnología y software.",
    },
    "en": {
        "read_more": "Read →",
        "back_to_blog": "← Back",
        "toggle_theme": "☀ / ☾",
        "switch_lang": "Español",
        "not_found": "Page not found.",
        "not_found_detail": "This post does not exist or was moved.",
        "posted_on": "Published on",
        "by": "by",
        "tags": "Tags",
        "reading_time": "min read",
        "all_tags": "All topics",
        "no_posts": "No posts yet.",
        "series_prev": "← Previous",
        "series_next": "Next →",
        "series_part": "Part",
        "toc_label": "In this article",
        "tag_posts": "Posts tagged",
        "rss_title": "jath.cl — Technical Blog",
        "rss_description": "Technical articles about technology and software.",
    },
}
