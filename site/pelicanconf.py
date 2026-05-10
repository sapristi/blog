AUTHOR = "Mathias Millet"
SITENAME = "Blog"
SITEURL = ""
THEME = "theme"

PATH = "content"
TIMEZONE = "Europe/Paris"
DEFAULT_LANG = "en"
DEFAULT_CATEGORY = "misc"
DEFAULT_PAGINATION = 10
RELATIVE_URLS = True

STATIC_PATHS = ["images"]

MARKDOWN = {
    "extension_configs": {
        "markdown.extensions.codehilite": {"css_class": "highlight"},
        "markdown.extensions.extra": {},
        "markdown.extensions.meta": {},
        "markdown.extensions.toc": {"permalink": False, "toc_depth": "1-3"},
    },
    "output_format": "html5",
}

PLUGIN_PATHS = ["plugins"]
PLUGINS = ["image_gallery", "neighbors"]
