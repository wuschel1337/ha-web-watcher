# Web-Watcher für Home Assistant

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz)
[![Version](https://img.shields.io/github/v/release/wuschel1337/ha-web-watcher?label=Version)](https://github.com/wuschel1337/ha-web-watcher/releases)
[![CI](https://github.com/wuschel1337/ha-web-watcher/actions/workflows/ci.yml/badge.svg)](https://github.com/wuschel1337/ha-web-watcher/actions/workflows/ci.yml)
[![Lizenz: MIT](https://img.shields.io/badge/Lizenz-MIT-green.svg)](LICENSE)

Behält Webseiten im Blick und meldet, wenn dort etwas Neues auftaucht, zum Beispiel ein neues Release auf GitHub, ein neuer Artikel in einem Onlineshop oder ein neuer Termin im Veranstaltungskalender. Läuft direkt in Home Assistant, ohne zusätzlichen Dienst.

## Funktionen

- Erkennt die Art der Seite an der Adresse und nutzt, wo möglich, deren Schnittstelle statt des HTML-Textes. Werbebanner oder Cookie-Hinweise lösen so keine Fehlalarme aus.
- Ein Sensor pro Seite mit den neuesten Einträgen als Attribute
- Ereignis `web_watcher_change` für eigene Benachrichtigungen
- Beim ersten Abruf wird nur der Stand gespeichert, gemeldet wird erst, was danach dazukommt
- Neustarts lösen keine Meldungen aus

| Seitentyp | Beispiel-Adresse | Gemeldet wird |
|---|---|---|
| GitHub | `https://github.com/<besitzer>/<repo>` | neue Releases, ohne Releases neue Tags |
| Gitea / Forgejo | `https://<server>/<besitzer>/<repo>/releases` | neue Releases |
| WooCommerce-Shop | Suche (`?s=…&post_type=product`) oder Kategorie | neue und wieder lieferbare Artikel |
| The Events Calendar | `https://<seite>/events/` | neue Termine |
| Beliebige Seite mit Link-Muster | Adresse plus regulärer Ausdruck, z. B. `/p/` | neue passende Links |
| Beliebige Seite | Adresse | Änderungen am Seitentext |

## Voraussetzungen

- Home Assistant ab Version 2026.8
- [HACS](https://hacs.xyz/docs/use/) für die einfache Installation (ohne HACS geht es auch manuell, siehe unten)
- Kein Konto und keine Anmeldung nötig. Die Seiten müssen öffentlich erreichbar sein.

## Installation

### Über HACS (empfohlen)

[![In HACS öffnen](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=wuschel1337&repository=ha-web-watcher&category=integration)

1. Auf den Button klicken oder in HACS oben rechts über ⋮ → *Benutzerdefinierte Repositories* die Adresse `https://github.com/wuschel1337/ha-web-watcher` mit dem Typ *Integration* hinzufügen.
2. *Web-Watcher* installieren.
3. Home Assistant neu starten.

### Manuell

1. Den Ordner `custom_components/web_watcher` nach `config/custom_components/` kopieren.
2. Home Assistant neu starten.

## Einrichtung

[![Integration hinzufügen](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=web_watcher)

Pro Seite einen Eintrag anlegen über *Einstellungen → Geräte & Dienste → Integration hinzufügen → Web-Watcher*.

| Feld | Bedeutung |
|---|---|
| Name | Anzeigename, z. B. für Karten und Benachrichtigungen |
| URL | Adresse der Seite |
| Kategorie | freier Text zum Gruppieren, schon vergebene werden vorgeschlagen |
| Prüfintervall | in Minuten, `0` wählt einen passenden Wert (Shops 5, Releases und Termine 60, sonst 30) |
| Link-Muster | nur für normale Webseiten |
| Vorabversionen melden | nur für Releases, standardmäßig aus |

Bis auf die URL lässt sich alles später unter *Konfigurieren* ändern.

## Nutzung

Der Zustand des Sensors ist der Zeitpunkt der letzten Änderung. Wichtige Attribute:

| Attribut | Inhalt |
|---|---|
| `neueste` | die zehn neuesten Einträge |
| `letzte_aenderung` | alle Einträge der letzten Änderung |
| `verlauf` | die letzten zehn gemeldeten Einträge |
| `sortierung` | Zeitstempel als Zahl, zum Sortieren in Karten |
| `fehler` | Fehler beim letzten Abruf, sonst leer |

Jeder Eintrag hat `title`, `short` (Kurzname), `url` und `info` (z. B. Preis, Uhrzeit oder Version). Releases haben zusätzlich `prev` mit der vorherigen Version.

Beispiel für eine Benachrichtigung:

```yaml
triggers:
  - trigger: event
    event_type: web_watcher_change
actions:
  - action: notify.notify
    data:
      title: "{{ trigger.event.data.name }}"
      message: >
        {% for c in trigger.event.data.changes %}
        {{ c.short }}{{ ' – ' ~ c.info if c.info }}
        {% endfor %}
```

## Probleme

- **Keine Meldung, obwohl sich etwas geändert hat:** Beim ersten Abruf wird nur der Stand gespeichert. Erst Änderungen danach werden gemeldet.
- **Fehler beim Abruf:** Der Sensor bleibt verfügbar und behält seinen Stand, die Ursache steht im Attribut `fehler`.
- **Zu viele Meldungen bei normalen Webseiten:** ein Link-Muster setzen, dann zählen nur passende Links statt des ganzen Textes.

## Hinweise

Versionen folgen dem Schema `JJJJ.MM.N`, Änderungen stehen im [Changelog](CHANGELOG.md). Lizenz: MIT.
