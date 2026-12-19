"""Einrichtung über die Oberfläche: Name, URL, Kategorie – Rest wird erkannt."""

from __future__ import annotations

import re
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .const import (
    DEFAULT_CATEGORY,
    CONF_CATEGORY,
    CONF_INTERVAL,
    CONF_NAME,
    CONF_PATTERN,
    CONF_PRERELEASE,
    CONF_SOURCE,
    CONF_URL,
    DOMAIN,
)
from .coordinator import entry_option
from .sources import FetchState, SourceError, detect_source, fetch_items


def _category_selector(categories: list[str]) -> SelectSelector:
    """Freie Eingabe; Vorschläge sind nur die bereits vergebenen Kategorien."""
    return SelectSelector(
        SelectSelectorConfig(
            options=categories,
            custom_value=True,
            sort=True,
            mode=SelectSelectorMode.DROPDOWN,
        )
    )


INTERVAL_SELECTOR = NumberSelector(
    NumberSelectorConfig(min=0, max=1440, step=1, unit_of_measurement="min", mode=NumberSelectorMode.BOX)
)


def _used_categories(hass) -> list[str]:
    """Kategorien, die in dieser Installation schon vergeben sind."""
    used = {
        str(entry_option(e, CONF_CATEGORY, "")).strip()
        for e in hass.config_entries.async_entries(DOMAIN)
    }
    used.add(DEFAULT_CATEGORY)
    return sorted(c for c in used if c)


def _schema(defaults: dict[str, Any], with_url: bool, categories: list[str]) -> vol.Schema:
    fields: dict[Any, Any] = {
        vol.Required(CONF_NAME, default=defaults.get(CONF_NAME, "")): str,
    }
    if with_url:
        fields[vol.Required(CONF_URL, default=defaults.get(CONF_URL, ""))] = TextSelector(
            TextSelectorConfig(type=TextSelectorType.URL)
        )
    fields[
        vol.Required(CONF_CATEGORY, default=defaults.get(CONF_CATEGORY, DEFAULT_CATEGORY))
    ] = _category_selector(categories)
    fields[vol.Optional(CONF_INTERVAL, default=defaults.get(CONF_INTERVAL, 0))] = INTERVAL_SELECTOR
    fields[
        vol.Optional(CONF_PATTERN, description={"suggested_value": defaults.get(CONF_PATTERN)})
    ] = str
    fields[vol.Optional(CONF_PRERELEASE, default=defaults.get(CONF_PRERELEASE, False))] = (
        BooleanSelector()
    )
    return vol.Schema(fields)


async def _validate(
    hass, url: str, pattern: str | None, prerelease: bool
) -> tuple[str, int]:
    if pattern:
        try:
            re.compile(pattern)
        except re.error as err:
            raise ValueError("bad_pattern") from err
    source = detect_source(url, pattern)
    items = await fetch_items(
        async_get_clientsession(hass), source, url, pattern, FetchState(), prerelease
    )
    return source, len(items)


class WebWatcherConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        placeholders = {"error": ""}
        if user_input is not None:
            url = user_input[CONF_URL].strip()
            pattern = (user_input.get(CONF_PATTERN) or "").strip() or None
            if not url.startswith(("http://", "https://")):
                url = "https://" + url
            await self.async_set_unique_id(url.rstrip("/").lower())
            self._abort_if_unique_id_configured()
            try:
                source, _count = await _validate(
                    self.hass, url, pattern, bool(user_input.get(CONF_PRERELEASE))
                )
            except ValueError:
                errors[CONF_PATTERN] = "bad_pattern"
            except SourceError as err:
                errors["base"] = "fetch_failed"
                placeholders["error"] = str(err)
            else:
                return self.async_create_entry(
                    title=user_input[CONF_NAME].strip(),
                    data={
                        CONF_NAME: user_input[CONF_NAME].strip(),
                        CONF_URL: url,
                        CONF_CATEGORY: user_input[CONF_CATEGORY],
                        CONF_INTERVAL: int(user_input.get(CONF_INTERVAL) or 0),
                        CONF_PATTERN: pattern,
                        CONF_PRERELEASE: bool(user_input.get(CONF_PRERELEASE)),
                        CONF_SOURCE: source,
                    },
                )
        return self.async_show_form(
            step_id="user",
            data_schema=_schema(user_input or {}, with_url=True, categories=_used_categories(self.hass)),
            errors=errors,
            description_placeholders=placeholders,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return WebWatcherOptionsFlow()


class WebWatcherOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self.config_entry
        errors: dict[str, str] = {}
        if user_input is not None:
            pattern = (user_input.get(CONF_PATTERN) or "").strip() or None
            if pattern:
                try:
                    re.compile(pattern)
                except re.error:
                    errors[CONF_PATTERN] = "bad_pattern"
            if not errors:
                name = user_input[CONF_NAME].strip()
                if name and name != entry.title:
                    self.hass.config_entries.async_update_entry(entry, title=name)
                return self.async_create_entry(
                    data={
                        CONF_NAME: name,
                        CONF_CATEGORY: user_input[CONF_CATEGORY],
                        CONF_INTERVAL: int(user_input.get(CONF_INTERVAL) or 0),
                        CONF_PATTERN: pattern,
                        CONF_PRERELEASE: bool(user_input.get(CONF_PRERELEASE)),
                    }
                )
        defaults = {
            CONF_NAME: entry_option(entry, CONF_NAME, entry.title),
            CONF_CATEGORY: entry_option(entry, CONF_CATEGORY, DEFAULT_CATEGORY),
            CONF_INTERVAL: entry_option(entry, CONF_INTERVAL, 0),
            CONF_PATTERN: entry_option(entry, CONF_PATTERN),
            CONF_PRERELEASE: entry_option(entry, CONF_PRERELEASE, False),
        }
        return self.async_show_form(
            step_id="init",
            data_schema=_schema(defaults, with_url=False, categories=_used_categories(self.hass)),
            errors=errors,
        )
