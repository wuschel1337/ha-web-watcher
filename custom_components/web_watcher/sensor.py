"""Sensor je Watch: Zustand = Zeitpunkt der letzten Änderung."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from . import WebWatcherConfigEntry
from .const import DOMAIN, SOURCE_LABELS, VERSION
from .coordinator import WebWatcherCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WebWatcherConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([WebWatcherSensor(entry.runtime_data, entry)])


class WebWatcherSensor(CoordinatorEntity[WebWatcherCoordinator], SensorEntity):
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_has_entity_name = True
    _attr_name = None
    # Listen nicht in die Datenbank schreiben
    _unrecorded_attributes = frozenset({"neueste", "verlauf", "letzte_aenderung"})

    def __init__(self, coordinator: WebWatcherCoordinator, entry: WebWatcherConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = entry.entry_id
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Web-Watcher",
            model=SOURCE_LABELS.get(entry.data["source"], "Webseite"),
            sw_version=VERSION,
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=entry.data["url"],
        )

    @property
    def _data(self) -> dict[str, Any]:
        return self.coordinator.data or {}

    @property
    def available(self) -> bool:
        # Bleibt verfügbar, auch wenn ein Abruf scheitert (Fehler steht im Attribut).
        return self.coordinator.data is not None

    @property
    def icon(self) -> str:
        return self._data.get("icon", "mdi:web")

    @property
    def native_value(self) -> datetime | None:
        value = self._data.get("last_change")
        return dt_util.parse_datetime(value) if value else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        d = self._data
        last = (d.get("history") or [None])[0]
        changed = dt_util.parse_datetime(d["last_change"]) if d.get("last_change") else None
        return {
            "kategorie": d.get("category"),
            "url": d.get("url"),
            "quelle": SOURCE_LABELS.get(d.get("source", ""), d.get("source")),
            "zuletzt_neu": last,
            "letzte_aenderung": d.get("last_batch", []),
            "letzte_aenderung_anzahl": d.get("last_batch_count", 0),
            "neueste": d.get("latest", []),
            "verlauf": d.get("history", []),
            "eintraege": d.get("item_count", 0),
            "letzte_pruefung": d.get("last_check"),
            "fehler": d.get("error"),
            # Zum Sortieren (neueste oben), 0 = noch keine Änderung
            "sortierung": int(changed.timestamp()) if changed else 0,
        }
