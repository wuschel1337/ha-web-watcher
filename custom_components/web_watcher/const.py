"""Konstanten für Web-Watcher."""

from __future__ import annotations

DOMAIN = "web_watcher"
VERSION = "2026.12.8"

EVENT_CHANGE = "web_watcher_change"

CONF_NAME = "name"
CONF_URL = "url"
CONF_CATEGORY = "category"
CONF_INTERVAL = "interval"
CONF_PATTERN = "pattern"
CONF_SOURCE = "source"
CONF_PRERELEASE = "prerelease"

SOURCE_GITHUB = "github"
SOURCE_GITEA = "gitea"
SOURCE_WOO = "woocommerce"
SOURCE_TRIBE = "events"
SOURCE_LINKS = "links"
SOURCE_PAGE = "page"

SOURCE_LABELS = {
    SOURCE_GITHUB: "GitHub-Releases",
    SOURCE_GITEA: "Gitea/Forgejo-Releases",
    SOURCE_WOO: "Shop (WooCommerce)",
    SOURCE_TRIBE: "Veranstaltungen",
    SOURCE_LINKS: "Links auf der Seite",
    SOURCE_PAGE: "Seiteninhalt",
}

# Standard-Prüfintervall in Minuten je Quelle (0 im Formular = automatisch)
DEFAULT_INTERVALS = {
    SOURCE_GITHUB: 60,
    SOURCE_GITEA: 60,
    SOURCE_WOO: 5,
    SOURCE_TRIBE: 60,
    SOURCE_LINKS: 30,
    SOURCE_PAGE: 30,
}
MIN_INTERVAL = 2

DEFAULT_CATEGORY = "Sonstiges"
DEFAULT_ICON = "mdi:web"

# Gemerkte Einträge pro Watch (älteste fallen raus)
MAX_SEEN = 3000
MAX_HISTORY = 10
# Einträge einer Änderung, die gemeldet/angezeigt werden
MAX_BATCH = 50
