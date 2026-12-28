# ADR 0001: Beobachter als Automation, nicht als Dauerprozess

Datum: 2026-12-23

## Kontext

Der Agent soll durchgehend laufen, Issues erkennen und Läufe überwachen. Auf dem Pi
gibt es 4 GB RAM, und die Factory-Läufe und No-Mistakes-Server brauchen davon schon
genug. Ein dauerhaft laufender Agent-Prozess würde zusätzlich Speicher halten und
nach einem Neustart weg sein.

## Entscheidung

Der Beobachter läuft als opencode-Automation im Takt von 15 Minuten rund um die Uhr.
Jeder Tick ist ein eigener Prozess (`bin/factory-watch`), der seinen Zustand in
`~/.local/state/factory-watch/state.json` liest und zurück schreibt.

## Alternativen

- Dauerhaft laufende Agenten-Sitzung: sofort reaktiv, aber dauerhaft Speicher belegt
  und nach einem Absturz weg.
- systemd-Dienst wie `opencode-wache`: mehr Betrieb auf dem Pi, mehr Logs, aber
  ebenfalls kein Dauerprozess nötig.
- In die Software Factory integriert: koppelt die Überwachung an den beobachteten Code.

## Folgen

- Nach einem Neustart läuft alles weiter, weil der Zustand auf der Platte liegt.
- Reaktionen dauern bis zu 15 Minuten. Für Läufe, die Stunden dauern, ist das genug.
- Der Tick muss idempotent sein: ein doppelt gestarteter Tick darf keinen zweiten Lauf
  für dasselbe Issue starten.

## Nachtrag 28.12.2026

Der Takt ist auf eine Stunde geändert (Cron `0 * * * *`), damit der Agentenschritt
nicht viermal pro Stunde läuft.
