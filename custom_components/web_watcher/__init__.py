"""Web-Watcher: meldet neue Einträge auf Webseiten (Releases, Shop-Artikel, Termine)."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .coordinator import WebWatcherCoordinator

PLATFORMS = [Platform.SENSOR]

type WebWatcherConfigEntry = ConfigEntry[WebWatcherCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: WebWatcherConfigEntry) -> bool:
    coordinator = WebWatcherCoordinator(hass, entry)
    await coordinator.async_load()
    # Erster Abruf ohne Abbruch: ein Fehler beim Start legt nichts lahm.
    await coordinator.async_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def _async_reload(hass: HomeAssistant, entry: WebWatcherConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: WebWatcherConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: WebWatcherConfigEntry) -> None:
    """Gespeicherten Stand mitentfernen."""
    coordinator = WebWatcherCoordinator(hass, entry)
    await coordinator.async_remove_store()
