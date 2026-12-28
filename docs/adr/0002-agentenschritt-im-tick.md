# ADR 0002: Der Tick hat einen Agentenschritt

Datum: 2026-12-27

## Kontext

Der Tick war ein reines Shell-Kommando (`bin/factory-watch`). Er erkennt feste Fälle
(`failed`, `needs_human`, stale Läufe, grüne Checks) und stößt feste Befehle an.
Was danach übrig bleibt, sind Stopps, die eine Entscheidung brauchen: Größen-Stopps
mit grünem Review, CI-Fehler nach dem Rundenlimit, PR-Konflikte, ein fehlgeschlagenes
Gate. Dafür hat der Tick nichts getan, die Läufe standen tagelang auf `needs_human`.

## Entscheidung

Die Automation `factory-watch` bekommt einen Agentenschritt. Sie schickt alle 15
Minuten einen Prompt an einen Subagenten (`general`, Modell
`opencode-go/deepseek-v4.1-flash`). Der Agent lädt den Skill `factory-watch`, ruft
zuerst `bin/factory-watch` auf und löst danach die steckengebliebenen Läufe nach der
Tabelle im Skill: Policy-Stopp mergen, Konflikt fortsetzen, CI-Fehler neu starten,
`failed` retry, Modell prüfen.

## Folgen

- Der feste Teil bleibt deterministisch und getestet; der Agent entscheidet nur, was
  feste Regeln nicht abdecken.
- Jeder Tick kostet einen Agentenlauf. Der Timeout bleibt 10 Minuten, angestoßene
  Läufe starten detached per `systemd-run --user`.
- Der Agent soll nach derselben Tabelle entscheiden wie ein Mensch und nur bei
  fachlichen Zweifeln stehen lassen.

## Nachtrag 28.12.2026

Der Takt ist auf eine Stunde geändert (Cron `0 * * * *`). Der Agentenschritt läuft
weiterhin einmal pro Tick.
