"""Abruf, Vergleich mit dem gespeicherten Stand und Meldung von Änderungen."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, Event, HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import (
    DEFAULT_CATEGORY,
    DEFAULT_ICON,
    CONF_CATEGORY,
    CONF_INTERVAL,
    CONF_NAME,
    CONF_PATTERN,
    CONF_PRERELEASE,
    CONF_SOURCE,
    CONF_URL,
    DEFAULT_INTERVALS,
    DOMAIN,
    EVENT_CHANGE,
    MAX_BATCH,
    MAX_HISTORY,
    MAX_SEEN,
    MIN_INTERVAL,
    SOURCE_GITEA,
    SOURCE_GITHUB,
    SOURCE_PAGE,
)
from .sources import FetchState, SourceError, fetch_items, legacy_schema, source_schema

_LOGGER = logging.getLogger(__name__)
STORAGE_VERSION = 1


def entry_option(entry: ConfigEntry, key: str, default: Any = None) -> Any:
    """Optionen haben Vorrang vor den Daten der Ersteinrichtung."""
    if key in entry.options:
        return entry.options[key]
    return entry.data.get(key, default)


def interval_minutes(entry: ConfigEntry) -> int:
    value = int(entry_option(entry, CONF_INTERVAL, 0) or 0)
    if value <= 0:
        value = DEFAULT_INTERVALS.get(entry.data[CONF_SOURCE], 30)
    return max(value, MIN_INTERVAL)


class WebWatcherCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Ein Coordinator je überwachter Seite."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {entry.title}",
            update_interval=timedelta(minutes=interval_minutes(entry)),
        )
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}"
        )
        self._fetch_state = FetchState()
        self._stored: dict[str, Any] = {}
        self._error_logged = False

    # ------------------------------------------------------------ Speicher

    async def async_load(self) -> None:
        self._stored = await self._store.async_load() or {}

    def _save(self) -> None:
        self._store.async_delay_save(lambda: self._stored, 5)

    async def async_remove_store(self) -> None:
        await self._store.async_remove()

    # ------------------------------------------------------------ Abruf

    @property
    def _base(self) -> dict[str, Any]:
        entry = self.config_entry
        category = entry_option(entry, CONF_CATEGORY, DEFAULT_CATEGORY)
        return {
            "name": entry_option(entry, CONF_NAME, entry.title),
            "url": entry.data[CONF_URL],
            "category": category,
            "icon": DEFAULT_ICON,
            "source": entry.data[CONF_SOURCE],
        }

    def _snapshot(self, error: str | None = None) -> dict[str, Any]:
        stored = self._stored
        return {
            **self._base,
            "last_change": stored.get("last_change"),
            "history": stored.get("history", []),
            "latest": stored.get("latest", []),
            "last_batch": stored.get("last_batch", []),
            "last_batch_count": stored.get("last_batch_count", 0),
            "item_count": stored.get("item_count", 0),
            "last_check": stored.get("last_check"),
            "last_success": stored.get("last_success"),
            "error": error,
        }

    async def _async_update_data(self) -> dict[str, Any]:
        entry = self.config_entry
        session = async_get_clientsession(self.hass)
        now = dt_util.utcnow().isoformat()
        self._stored["last_check"] = now
        try:
            items = await fetch_items(
                session,
                entry.data[CONF_SOURCE],
                entry.data[CONF_URL],
                entry_option(entry, CONF_PATTERN),
                self._fetch_state,
                bool(entry_option(entry, CONF_PRERELEASE, False)),
            )
        except SourceError as err:
            # Kein Ausfall der Entität, kein Alarm – nur vermerken.
            if not self._error_logged:
                _LOGGER.warning("%s: %s", entry.title, err)
                self._error_logged = True
            self._save()
            return self._snapshot(str(err))

        if self._error_logged:
            _LOGGER.info("%s: Abruf klappt wieder", entry.title)
            self._error_logged = False

        previous = (self._stored.get("latest") or [{}])[0]
        schema = source_schema(entry.data[CONF_SOURCE])
        stored_schema = self._stored.get("schema") or (
            legacy_schema(entry.data[CONF_SOURCE]) if "seen" in self._stored else schema
        )
        if stored_schema != schema:
            # Abrufumfang geändert: Stand neu anlegen, nichts melden,
            # falsche "Neuheiten" aus dem Umstieg verwerfen.
            _LOGGER.info("%s: Abrufumfang geändert, Stand wird neu angelegt", entry.title)
            for key in ("last_batch", "last_batch_count", "history", "last_change"):
                self._stored.pop(key, None)
            self._compare(items)  # merkt alle Einträge vor, Ergebnis wird verworfen
            changes = []
        else:
            changes = self._compare(items)
        self._stored["schema"] = schema
        if changes and entry.data[CONF_SOURCE] in (SOURCE_GITHUB, SOURCE_GITEA):
            # "von -> auf": vorheriger neuester Eintrag
            old_short = previous.get("short") or previous.get("title")
            if old_short and old_short != changes[0].get("short"):
                changes[0]["prev"] = old_short
        self._stored["last_success"] = now
        self._stored["item_count"] = len(items)
        self._stored["latest"] = [_slim(i) for i in items[:10]]
        if changes:
            self._stored["last_change"] = now
            self._stored["last_batch"] = [
                {**_slim(c), "type": c["type"]} for c in changes[:MAX_BATCH]
            ]
            self._stored["last_batch_count"] = len(changes)
            history = [
                {**_slim(c), "type": c["type"], "time": now} for c in changes
            ] + self._stored.get("history", [])
            self._stored["history"] = history[:MAX_HISTORY]
        self._save()

        if changes:
            self._fire(
                {
                    **self._base,
                    "entry_id": entry.entry_id,
                    "count": len(changes),
                    "changes": [
                        {**_slim(c), "type": c["type"]} for c in changes[:MAX_BATCH]
                    ],
                }
            )
        return self._snapshot()

    def _fire(self, data: dict[str, Any]) -> None:
        """Erst melden, wenn HA vollständig läuft – sonst verpassen Automationen
        beim Hochfahren das Ereignis."""
        if self.hass.state is CoreState.running:
            self.hass.bus.async_fire(EVENT_CHANGE, data)
            return

        def _later(_event: Event) -> None:
            self.hass.bus.async_fire(EVENT_CHANGE, data)

        self.hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, _later)

    def _compare(self, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Neue Einträge und 'wieder verfügbar' ermitteln."""
        stored = self._stored
        first_run = "seen" not in stored
        seen: list[str] = stored.get("seen", [])
        seen_set = set(seen)
        stock: dict[str, bool] = stored.get("stock", {})
        changes: list[dict[str, Any]] = []

        for item in items:
            key = item["key"]
            if key not in seen_set:
                seen.append(key)
                seen_set.add(key)
                if not first_run:
                    is_page = item.get("page_hash") or self._base["source"] == SOURCE_PAGE
                    changes.append({**item, "type": "geändert" if is_page else "neu"})
            elif (
                not first_run
                and item.get("in_stock") is True
                and stock.get(key) is False
            ):
                changes.append({**item, "type": "wieder verfügbar"})
            if item.get("in_stock") is not None:
                stock[key] = bool(item["in_stock"])

        if not stored.get("history"):
            # Noch keine Meldung: "letzte Änderung" = Datum des neuesten Eintrags
            dates = [i["date"] for i in items if i.get("date")]
            parsed = [d for d in (dt_util.parse_datetime(x) for x in dates) if d]
            if parsed:
                stored["last_change"] = dt_util.as_utc(max(parsed)).isoformat()

        stored["seen"] = seen[-MAX_SEEN:]
        current = {i["key"] for i in items}
        stored["stock"] = {k: v for k, v in stock.items() if k in current}
        return changes


def _slim(item: dict[str, Any]) -> dict[str, Any]:
    slim = {
        "title": item.get("title", ""),
        "short": item.get("short") or item.get("title", ""),
        "url": item.get("url", ""),
        "info": item.get("info", ""),
    }
    if item.get("prev"):
        slim["prev"] = item["prev"]
    return slim
