"""Quellen: erkennt den Seitentyp und liefert die aktuellen Einträge.

Jeder Eintrag ist ein dict mit:
  key       eindeutiger Schlüssel (Grundlage für "neu")
  title     Anzeigename
  url       Link zum Eintrag
  info      Zusatz (Preis, Datum, Version …), optional
  in_stock  True/False/None (nur Shops)
  date      ISO-Datum der Veröffentlichung, optional
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
import hashlib
import html
from html.parser import HTMLParser
import re
from typing import Any
from urllib.parse import parse_qs, quote, urljoin, urlparse

import aiohttp

from .const import (
    SOURCE_GITEA,
    SOURCE_GITHUB,
    SOURCE_LINKS,
    SOURCE_PAGE,
    SOURCE_TRIBE,
    SOURCE_WOO,
)

TIMEOUT = aiohttp.ClientTimeout(total=30)
BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
HEADERS_HTML = {
    "User-Agent": BROWSER_UA,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "de-DE,de;q=0.9,en;q=0.6",
}
HEADERS_JSON = {
    "User-Agent": BROWSER_UA,
    "Accept": "application/json",
    "Accept-Language": "de-DE,de;q=0.9",
}


# Ändert sich, was eine Quelle abruft (z. B. mehr Artikel), wird der Stand neu
# angelegt, ohne die zusätzlich gefundenen Einträge als "neu" zu melden.
SOURCE_SCHEMA = {SOURCE_WOO: "woo-100"}
# Stand ohne gespeichertes Schema (vor 2026.12.7): Shops holten 40 Artikel
LEGACY_SCHEMA = {SOURCE_WOO: "woo-40"}


def source_schema(source: str) -> str:
    return SOURCE_SCHEMA.get(source, "v1")


def legacy_schema(source: str) -> str:
    return LEGACY_SCHEMA.get(source, "v1")


class SourceError(Exception):
    """Abruf oder Auswertung fehlgeschlagen."""


@dataclass
class FetchState:
    """Merkt sich ETag und letzte Antwort (GitHub: 304 kostet kein Kontingent)."""

    etag: str | None = None
    items: list[dict[str, Any]] = field(default_factory=list)


def _clean(text: str | None) -> str:
    text = html.unescape(text or "")
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _first_part(text: str) -> str:
    """Nur den Hauptnamen: alles vor dem ersten ' – ' bzw. ' - '."""
    return re.split(r"\s+[–-]\s+", text, maxsplit=1)[0].strip()


ROLLING_TAGS = {"latest", "nightly", "continuous", "rolling"}


def _release_short(title: str, tag: str, published: str | None) -> str:
    if tag and tag.lower() not in ROLLING_TAGS and re.search(r"\d", tag):
        return tag
    if title.strip().lower() in ROLLING_TAGS or not title:
        return f"Stand {_de_date(published, short=True)}"
    return title


def _de_date(value: str | None, with_time: bool = False, short: bool = False) -> str:
    if not value:
        return ""
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00").replace(" ", "T"))
    except ValueError:
        return value
    if short:
        return dt.strftime("%d.%m.%y")
    return dt.strftime("%d.%m.%Y %H:%M" if with_time else "%d.%m.%Y")


def detect_source(url: str, pattern: str | None) -> str:
    """Seitentyp aus der URL ableiten."""
    p = urlparse(url)
    host = p.netloc.lower()
    path = p.path.lower()
    query = parse_qs(p.query)
    if host in ("github.com", "www.github.com"):
        return SOURCE_GITHUB
    if "/releases" in path:
        return SOURCE_GITEA
    if query.get("post_type") == ["product"] or any(
        s in path for s in ("/produkt-kategorie/", "/product-category/")
    ):
        return SOURCE_WOO
    if re.search(r"/(events|veranstaltungen)(/|$)", path):
        return SOURCE_TRIBE
    if pattern:
        return SOURCE_LINKS
    return SOURCE_PAGE


# ---------------------------------------------------------------- GitHub


def _github_repo(url: str) -> tuple[str, str]:
    parts = [s for s in urlparse(url).path.split("/") if s]
    if len(parts) < 2:
        raise SourceError("GitHub-URL ohne Besitzer/Repository")
    return parts[0], parts[1].removesuffix(".git")


async def _github_get(
    session: aiohttp.ClientSession, api: str, state: FetchState | None
) -> Any | None:
    headers = {
        "User-Agent": "ha-web-watcher",
        "Accept": "application/vnd.github+json",
    }
    if state and state.etag:
        headers["If-None-Match"] = state.etag
    async with session.get(api, headers=headers, timeout=TIMEOUT) as resp:
        if resp.status == 304:
            return None
        if resp.status == 403 and resp.headers.get("X-RateLimit-Remaining") == "0":
            raise SourceError("GitHub-Abrufkontingent erschöpft, nächster Versuch später")
        if resp.status != 200:
            raise SourceError(f"GitHub antwortet mit HTTP {resp.status}")
        if state is not None:
            state.etag = resp.headers.get("ETag")
        return await resp.json(content_type=None)


async def fetch_github(
    session: aiohttp.ClientSession, url: str, state: FetchState, prerelease: bool
) -> list[dict[str, Any]]:
    owner, repo = _github_repo(url)
    base = f"https://api.github.com/repos/{owner}/{repo}"
    data = await _github_get(session, f"{base}/releases?per_page=10", state)
    if data is None:
        return state.items
    items: list[dict[str, Any]] = []
    for rel in data:
        if rel.get("draft") or (rel.get("prerelease") and not prerelease):
            continue
        published = rel.get("published_at") or rel.get("created_at")
        tag = rel.get("tag_name") or ""
        title = _clean(rel.get("name")) or tag
        info = tag if tag and tag not in title else ""
        if rel.get("prerelease"):
            info = (info + " · Vorabversion").strip(" ·")
        items.append(
            {
                # Release-ID + Datum: erkennt auch "rolling" Releases (Tag "latest")
                "key": f"r{rel['id']}@{published}",
                "title": title,
                "short": _release_short(title, tag, published),
                "url": rel.get("html_url") or f"https://github.com/{owner}/{repo}/releases",
                "info": info,
                "date": published,
            }
        )
    if not data:
        # Projekte ohne Releases: Tags beobachten
        tags = await _github_get(session, f"{base}/tags?per_page=10", None) or []
        items = [
            {
                "key": f"t{t['name']}@{t.get('commit', {}).get('sha', '')}",
                "title": t["name"],
                "short": t["name"],
                "url": f"https://github.com/{owner}/{repo}/releases/tag/{t['name']}",
                "info": "Tag",
                "date": None,
            }
            for t in tags
        ]
    state.items = items
    return items


# ---------------------------------------------------------------- Gitea / Forgejo


async def fetch_gitea(
    session: aiohttp.ClientSession, url: str, prerelease: bool
) -> list[dict[str, Any]]:
    p = urlparse(url)
    parts = [s for s in p.path.split("/") if s]
    if len(parts) < 2:
        raise SourceError("Releases-URL ohne Besitzer/Repository")
    api = f"{p.scheme}://{p.netloc}/api/v1/repos/{parts[0]}/{parts[1]}/releases?limit=10"
    async with session.get(api, headers=HEADERS_JSON, timeout=TIMEOUT) as resp:
        if resp.status != 200:
            raise SourceError(f"Releases-API antwortet mit HTTP {resp.status}")
        data = await resp.json(content_type=None)
    items = []
    for rel in data:
        if rel.get("draft") or (rel.get("prerelease") and not prerelease):
            continue
        published = rel.get("published_at") or rel.get("created_at")
        tag = rel.get("tag_name") or ""
        title = _clean(rel.get("name")) or tag
        info = tag if tag and tag not in title else ""
        if rel.get("prerelease"):
            info = (info + " · Vorabversion").strip(" ·")
        items.append(
            {
                "key": f"r{rel['id']}@{published}",
                "title": title,
                "short": _release_short(title, tag, published),
                "url": rel.get("html_url") or url,
                "info": info,
                "date": published,
            }
        )
    return items


# ---------------------------------------------------------------- WooCommerce


def _woo_api(url: str) -> str:
    p = urlparse(url)
    query = parse_qs(p.query)
    api = f"{p.scheme}://{p.netloc}/wp-json/wc/store/v1/products?per_page=100&orderby=date&order=desc"
    if query.get("s"):
        return f"{api}&search={quote(query['s'][0])}"
    parts = [s for s in p.path.split("/") if s]
    if not parts:
        raise SourceError("Shop-URL ohne Suche oder Kategorie")
    return f"{api}&category={parts[-1]}"


def _woo_price(prices: dict[str, Any] | None) -> str:
    if not prices or prices.get("price") in (None, ""):
        return ""
    try:
        unit = int(prices.get("currency_minor_unit", 2))
        value = int(prices["price"]) / (10**unit)
    except (TypeError, ValueError):
        return ""
    text = f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{text} {prices.get('currency_symbol') or '€'}"


WOO_STATUS = (
    (re.compile(r"\s*[–-]\s*leider (bereits )?ausgebucht\s*!?\s*$", re.I), "ausgebucht"),
    (re.compile(r"\s*[–-]\s*nur noch wenige Pl(ä|ae)tze frei\s*!?\s*$", re.I), "wenige Plätze"),
    (re.compile(r"\s*[–-]\s*nur noch (\d+) Pl(ä|ae)tze frei\s*!?\s*$", re.I), None),
)


def _woo_short(name: str) -> tuple[str, str]:
    """'2027-01-09 Whisky & Wild – Dinner – leider bereits ausgebucht !'
    -> ('09.01.27 – Whisky & Wild – Dinner', 'ausgebucht');
    sonst nur der Hauptname ohne Zusätze."""
    status = ""
    for regex, label in WOO_STATUS:
        m = regex.search(name)
        if m:
            status = label or f"noch {m[1]} Plätze"
            name = name[: m.start()]
            break
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})\s+(.*)$", name)
    if m:
        return f"{m[3]}.{m[2]}.{m[1][2:]} – {m[4]}", status
    return _first_part(name), status


def _woo_item(prod: dict[str, Any], url: str) -> dict[str, Any]:
    title = _clean(prod.get("name"))
    short, status = _woo_short(title)
    price = _woo_price(prod.get("prices"))
    if price.startswith("0,00"):
        price = ""
    return {
        "key": f"p{prod['id']}",
        "title": title,
        "short": short,
        "url": prod.get("permalink") or url,
        "info": " · ".join(p for p in (price, status) if p),
        "in_stock": bool(prod.get("is_in_stock")),
        "date": None,
    }


async def fetch_woo(session: aiohttp.ClientSession, url: str) -> list[dict[str, Any]]:
    async with session.get(_woo_api(url), headers=HEADERS_JSON, timeout=TIMEOUT) as resp:
        if resp.status != 200:
            raise SourceError(f"Shop-API antwortet mit HTTP {resp.status}")
        data = await resp.json(content_type=None)
    if not isinstance(data, list):
        raise SourceError("Shop-API liefert keine Produktliste")
    return [_woo_item(prod, url) for prod in data]


# ---------------------------------------------------------------- The Events Calendar


async def fetch_events(session: aiohttp.ClientSession, url: str) -> list[dict[str, Any]]:
    p = urlparse(url)
    api = f"{p.scheme}://{p.netloc}/wp-json/tribe/events/v1/events?per_page=50"
    async with session.get(api, headers=HEADERS_JSON, timeout=TIMEOUT) as resp:
        if resp.status != 200:
            raise SourceError(f"Veranstaltungs-API antwortet mit HTTP {resp.status}")
        data = await resp.json(content_type=None)
    events = data.get("events") if isinstance(data, dict) else None
    if events is None:
        raise SourceError("Veranstaltungs-API liefert keine Termine")
    items = []
    for ev in events:
        start = ev.get("start_date")
        title = _clean(ev.get("title"))
        info = _de_date(start, with_time=True)[-5:] + " Uhr" if start and not ev.get("all_day") else ""
        cost = _clean(ev.get("cost"))
        if cost:
            info = f"{info} · {cost}" if info else cost
        items.append(
            {
                "key": f"e{ev['id']}",
                "title": title,
                "short": f"{_de_date(start, short=True)} – {_first_part(title)}" if start else _first_part(title),
                "url": ev.get("url") or url,
                "info": info,
                "date": None,
            }
        )
    return items


# ---------------------------------------------------------------- HTML


class _LinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str]] = []
        self._href: str | None = None
        self._text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "a":
            self._href = dict(attrs).get("href")
            self._text = []
        elif self._href and tag == "img":
            alt = dict(attrs).get("alt")
            if alt:
                self._text.append(alt)

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._href is not None:
            self.links.append((self._href, " ".join(self._text)))
            self._href = None


async def _get_html(session: aiohttp.ClientSession, url: str) -> str:
    async with session.get(url, headers=HEADERS_HTML, timeout=TIMEOUT) as resp:
        if resp.status != 200:
            raise SourceError(f"Seite antwortet mit HTTP {resp.status}")
        return await resp.text(errors="replace")


def _title_from_url(link: str) -> str:
    slug = [s for s in urlparse(link).path.split("/") if s]
    slug_text = slug[-1] if slug else link
    slug_text = re.sub(r"-[A-Z0-9]{8,}$", "", slug_text)  # Artikelnummer am Ende
    return slug_text.replace("-", " ").strip().capitalize()


async def fetch_links(
    session: aiohttp.ClientSession, url: str, pattern: str
) -> list[dict[str, Any]]:
    parser = _LinkParser()
    parser.feed(await _get_html(session, url))
    regex = re.compile(pattern)
    found: dict[str, dict[str, Any]] = {}
    for href, text in parser.links:
        if not href:
            continue
        absolute = urljoin(url, href).split("#")[0].split("?")[0]
        if not regex.search(absolute):
            continue
        title = _clean(text)
        entry = found.get(absolute)
        if entry is None:
            found[absolute] = {
                "key": absolute,
                "title": title or _title_from_url(absolute),
                "url": absolute,
                "info": "",
                "date": None,
            }
        elif title and len(title) > len(entry["title"]) and len(title) < 120:
            entry["title"] = title
    if not found:
        raise SourceError("Keine passenden Links gefunden (Muster prüfen)")
    return list(found.values())


async def fetch_page(session: aiohttp.ClientSession, url: str) -> list[dict[str, Any]]:
    text = await _get_html(session, url)
    text = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", text)
    text = _clean(text)
    digest = hashlib.sha256(text.encode()).hexdigest()[:16]
    return [
        {
            "key": f"h{digest}",
            "title": "Seite geändert",
            "url": url,
            "info": "",
            "date": None,
            "page_hash": True,
        }
    ]


# ---------------------------------------------------------------- Verteiler


async def fetch_items(
    session: aiohttp.ClientSession,
    source: str,
    url: str,
    pattern: str | None,
    state: FetchState,
    prerelease: bool = False,
) -> list[dict[str, Any]]:
    try:
        if source == SOURCE_GITHUB:
            return await fetch_github(session, url, state, prerelease)
        if source == SOURCE_GITEA:
            return await fetch_gitea(session, url, prerelease)
        if source == SOURCE_WOO:
            return await fetch_woo(session, url)
        if source == SOURCE_TRIBE:
            return await fetch_events(session, url)
        if source == SOURCE_LINKS:
            return await fetch_links(session, url, pattern or ".")
        return await fetch_page(session, url)
    except SourceError:
        raise
    except (aiohttp.ClientError, TimeoutError) as err:
        raise SourceError(f"Verbindungsfehler: {err.__class__.__name__}") from err
    except (ValueError, KeyError, TypeError) as err:
        raise SourceError(f"Antwort nicht lesbar: {err}") from err
