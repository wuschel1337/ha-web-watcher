# Changelog

## 2026.12.8
- Kategorie ist jetzt ein freies Feld. Vorgeschlagen werden nur Kategorien, die in der eigenen Installation schon vergeben sind; es gibt keine fest eingebaute Liste mehr.
- Das Symbol eines Sensors ist standardmäßig `mdi:web` und lässt sich wie gewohnt in den Entitätseinstellungen von Home Assistant ändern.

## 2026.12.7
- Fehlerbehebung: Ändert sich der Abrufumfang (z. B. 40 → 100 Shop-Artikel), wird der Stand neu angelegt statt die zusätzlich gefundenen Einträge als „neu“ zu melden. Falsche Einträge aus 2026.12.6 werden dabei verworfen.
- Fehlerbehebung: Änderungen, die beim Hochfahren erkannt werden, werden erst gemeldet, wenn Home Assistant vollständig läuft (vorher konnten Automationen sie verpassen).
- Shops: „leider ausgebucht“ / „nur noch wenige Plätze frei“ / „nur noch N Plätze frei“ wandern aus dem Namen in den Zusatz; Preis 0,00 € wird ausgeblendet.

## 2026.12.6
- Shops: bis zu 100 Artikel je Abruf (vorher 40) – große Kategorien werden vollständig erfasst.

## 2026.12.5
- Bis zu 50 Einträge je Änderung in Meldung und Attribut `letzte_aenderung` (vorher 10).
- Attribut `neueste` mit den 10 neuesten Einträgen (vorher 5).

## 2026.12.4
- Neues Attribut `sortierung` (Zeitstempel der letzten Änderung) zum Sortieren in Karten.

## 2026.12.3
- Kurznamen je Eintrag (`short`): Shop-Artikel ohne Zusätze, datierte Artikel und Termine als „TT.MM.JJ – Name“, Releases als Versionsnummer.
- Releases melden „von → auf“ (`prev`).
- Neues Attribut `letzte_aenderung` mit allen Einträgen der letzten Änderung.
- Termine: Uhrzeit und Preis als Zusatz statt des vollen Datums.

## 2026.12.2
- Neu: Schalter „Vorabversionen melden“ (Beta/Nightly) je Watch, Standard aus – rollende Nightly-Builds lösen keine Meldung mehr aus.
- „Letzte Änderung“ zeigt bis zur ersten Meldung das Datum des neuesten Eintrags.

## 2026.12.1
- Erste Version: GitHub, Gitea/Forgejo, WooCommerce, The Events Calendar, Link-Muster, Seitentext.
