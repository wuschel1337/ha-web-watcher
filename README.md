# Web-Watcher

Eine Home-Assistant-Integration, die Webseiten im Blick behält und meldet, wenn dort etwas Neues auftaucht – etwa ein neues Release auf GitHub, ein neuer Artikel in einem Onlineshop oder ein neuer Termin in einem Veranstaltungskalender.

Die Integration läuft direkt in Home Assistant und braucht keinen zusätzlichen Dienst oder Container.

## Funktionsweise

Für jede Seite wird ein eigener Eintrag angelegt. Web-Watcher erkennt anhand der Adresse, um welche Art von Seite es sich handelt, und fragt – wo möglich – die strukturierte Schnittstelle der Seite ab statt den HTML-Text. Dadurch lösen Werbebanner, Cookie-Hinweise oder wechselnde Uhrzeiten keine Fehlalarme aus.

| Seitentyp | Beispiel-Adresse | Was gemeldet wird |
|---|---|---|
| GitHub | `https://github.com/<besitzer>/<repo>` | neue Releases, auch bei fortlaufend aktualisierten Releases mit festem Tag; Projekte ohne Releases werden über ihre Tags beobachtet |
| Gitea / Forgejo | `https://<server>/<besitzer>/<repo>/releases` | neue Releases |
| WooCommerce-Shop | Suchergebnis (`?s=…&post_type=product`) oder Kategorie (`/produkt-kategorie/…`) | neue Artikel sowie Artikel, die wieder lieferbar sind |
| The Events Calendar | `https://<seite>/events/` | neue Termine |
| Beliebige Webseite mit Link-Muster | beliebige Adresse plus regulärer Ausdruck, z. B. `/p/` | neue Links, die zum Muster passen |
| Beliebige Webseite ohne Muster | beliebige Adresse | Änderungen am Seitentext |

Beim ersten Abruf wird nur der aktuelle Stand gespeichert. Gemeldet wird erst, was danach hinzukommt. Der Stand bleibt über Neustarts erhalten, ein Neustart löst also keine Meldungen aus.

## Installation

1. In HACS unter *Benutzerdefinierte Repositories* dieses Repository als Typ *Integration* hinzufügen.
2. *Web-Watcher* installieren und Home Assistant neu starten.
3. Unter *Einstellungen → Geräte & Dienste → Integration hinzufügen* nach *Web-Watcher* suchen.

## Einrichtung

Pro Seite werden abgefragt:

- **Name** – Anzeigename, z. B. für Karten und Benachrichtigungen
- **URL** – die Adresse der Seite
- **Kategorie** – freier Text zum Gruppieren; bereits vergebene Kategorien werden zur Auswahl angeboten
- **Prüfintervall** – in Minuten; `0` wählt einen passenden Wert (Shops 5, Releases und Termine 60, sonstige Seiten 30)
- **Link-Muster** – nur für normale Webseiten
- **Vorabversionen melden** – für Releases; standardmäßig aus, damit Beta- und Nightly-Builds keine Meldung auslösen

Alle Angaben außer der URL lassen sich später über *Konfigurieren* ändern.

## Entitäten

Je Seite entsteht ein Sensor. Sein Zustand ist der Zeitpunkt der letzten Änderung. Die wichtigsten Attribute:

| Attribut | Inhalt |
|---|---|
| `kategorie`, `url`, `quelle` | Grunddaten der Seite |
| `neueste` | die zehn neuesten Einträge |
| `letzte_aenderung` | alle Einträge der letzten Änderung |
| `letzte_aenderung_anzahl` | Anzahl der Einträge der letzten Änderung |
| `zuletzt_neu` | der zuletzt gemeldete Eintrag |
| `verlauf` | die letzten zehn gemeldeten Einträge |
| `sortierung` | Zeitstempel der letzten Änderung als Zahl, zum Sortieren in Karten |
| `fehler` | Fehlermeldung des letzten Abrufs, sonst leer |

Jeder Eintrag enthält `title`, `short` (gekürzter Name), `url` und `info` (z. B. Preis, Uhrzeit oder Version). Bei Releases steht in `prev` zusätzlich die vorherige Version.

Schlägt ein Abruf fehl, bleibt der Sensor verfügbar und behält seinen Stand. Der Fehler steht im Attribut `fehler`.

## Ereignis

Bei jeder Änderung wird das Ereignis `web_watcher_change` ausgelöst. Es enthält `name`, `category`, `url`, `source`, `count` und die Liste `changes`. Ereignisse, die während des Starts von Home Assistant entstehen, werden erst ausgelöst, wenn Home Assistant vollständig läuft.

Beispiel für eine Automation:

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

## Versionen

Versionen folgen dem Schema `JJJJ.MM.N`. Änderungen stehen im [Changelog](CHANGELOG.md).
