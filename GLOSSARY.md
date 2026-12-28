# Glossar: factory-watch

Die Begriffe, wie dieses Projekt sie meint. Keine Umsetzungsdetails.

## Issue
Ein offener Eintrag im Ziel-Repo (hier `Chris-1995/agent-everywhere`). Ein Issue ist
die Arbeitseinheit, die der Beobachter einreiht.

## Pickbar
Ein Issue, das der Beobachter ohne Rückfrage an die Factory geben darf: klarer
Umfang, umsetzbar, und keine Entscheidung mehr offen. Ein nicht pickbares Issue
bekommt das Label `factory:not-ready` und wird nur gemeldet.

## Refined
Ein Issue ist refined, wenn Umfang und Umsetzung entschieden sind, zum Beispiel
durch eine Wayfinder-Map oder eine Grill-Runde mit den Matt-Pocock-Skills. Ein
refinedes Issue enthält keine offenen Fragen mehr.

## Queue
Die sortierte Menge pickbarer Issues. Ordnung: Bugs zuerst, dann `priority: high`,
dann nach Issue-Nummer.

## Lauf
Eine Ausführung der Software Factory zu genau einem Issue. Ein Lauf hat einen
Thread-Namen und einen Status in seinem `run.json`.

## Thread
Der Verzeichnisname eines Laufs unter `~/.local/state/software-factory/runs/`.

## Hängend (needs_human)
Ein Lauf, der ohne eine Entscheidung nicht weiterkommt, etwa wegen eines Konflikts,
roter Checks oder des Größen-Gates.

## Einbahnstraße
Eine Änderung, deren Rücknahme teuer wäre: Auth, Datenmigration, DB-Schema,
`.github/workflows`, Release und Play-Upload, das Bridge-Protokoll. Hier läuft No
Mistakes immer, unabhängig von der Größe.

## Featur-Gruppe
Zusammengehörige Arbeit, deren Abschluss einen Deploy auslöst. Maßstab ist die
Wayfinder-Map: alle Map-Tickets und die Build-Queue geschlossen. Ist keine Map
erkennbar, gilt: Queue leer.

## Tick
Ein Lauf der Automation, einmal pro Stunde. Jeder Tick ist ein eigener Prozess; der
Zustand zwischen Ticks liegt in `~/.local/state/factory-watch/state.json`.

## AAB
Das Android App Bundle aus dem Release-Build des `android`-Workflows.

## Deploy
Ein AAB in den internen Test-Track der Play Console laden und den Test-Link melden.

## Stillstand
Kein Lauf aktiv und kein pickbares Issue in der Queue.

## Entscheidungsbedarf
Ein hängender Lauf oder eine Frage, die nur der Besitzer beantworten kann.
