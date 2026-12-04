# Web-Watcher für Home Assistant

Meldet neue Einträge auf Webseiten – ohne Container, direkt in Home Assistant.
Pro Seite eine URL in der Oberfläche eintragen; der Typ wird erkannt:

| URL | Erkennt |
|---|---|
| `github.com/<owner>/<repo>` | neue Releases (auch „rolling“ Releases mit festem Tag), sonst neue Tags |
| `…/<owner>/<repo>/releases` (Gitea/Forgejo) | neue Releases |
| WooCommerce-Suche (`?s=…&post_type=product`) oder `/produkt-kategorie/…` | neue Artikel, „wieder verfügbar“ |
| `…/events/` (The Events Calendar) | neue Termine |
| beliebige Seite + Link-Muster (Regex) | neue passende Links |
| beliebige Seite ohne Muster | Seitentext geändert |

Die überwachten URLs liegen nur in der eigenen Home-Assistant-Installation, nicht in diesem Repository.

## Ergebnis

* Sensor je Watch, Zustand = Zeitpunkt der letzten Änderung, Attribute `kategorie`, `url`, `zuletzt_neu`, `neueste`, `verlauf`, `fehler`.
* Event `web_watcher_change` mit `name`, `category`, `url`, `count`, `changes` (`title`, `url`, `info`, `type`).
* Der Stand wird gespeichert: Neustarts lösen keine Meldungen aus, der erste Abruf legt nur den Grundstand an.
* Abruffehler machen den Sensor nicht unverfügbar und lösen nichts aus (Attribut `fehler`).

## Installation

Marketplace/HACS → benutzerdefiniertes Repository (Integration) → installieren → Neustart →
Einstellungen → Geräte & Dienste → Integration hinzufügen → „Web-Watcher“.

Versionen: `JJJJ.MM.N`.
