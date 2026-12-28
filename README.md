# factory-watch

Ein Hintergrund-Beobachter für die Software Factory auf dem Pi.

Einmal pro Stunde sieht er nach der Issue-Liste von `Chris-1995/agent-everywhere` und den
Factory-Läufen. Er baut eine Queue, startet den nächsten pickbaren Lauf, überwacht
hängende Läufe, mergt grüne Ergebnisse, lädt abgeschlossene Features in die Play
Console und meldet sich per Telegram, wenn etwas fertig ist oder auf eine Entscheidung
wartet.

## Was er tut

- **Queue**: offene Issues, Bugs zuerst, dann `priority: high`, dann nach Nummer.
- **Pickbar** ist ein Issue nur mit klarem Umfang, ohne offene Frage und ohne
  Ausschluss-Label. Die Regeln stehen in `src/fw/readiness.py` und im Glossar.
- **Läufe**: genau ein aktiver Factory-Lauf gleichzeitig. Ein Policy-Stopp (Review
  `approve`, CI grün, Gate grün, nur die Größengrenze) wird gemergt; die
  Größengrenze gilt für den Wächter nicht (`max_merges_per_tick`, Standard 1 pro Tick). Andere `needs_human`-Stopps bekommen
  automatisch `retry` oder `continue`; danach wird gemeldet. Ein frischer
  `failed`-Lauf wird einmal von seinem fehlgeschlagenen Knoten neu gestartet, ein
  steckengebliebener Lauf (`stale`) einmal `resume`t; bleibt er danach stehen, steht
  er in der täglichen Meldung.
- **Merge**: ein Lauf mit grünen Checks (`checks_passed`) wird gemergt.
- **Deploy**: wenn die Map abgeschlossen ist (oder die Queue leerläuft), geht das neueste
  Release-AAB in die Play Console, der Test-Link kommt per Telegram.
- **Check**: zu Beginn jedes Ticks läuft `factory check` und gleicht die Run-Dateien
  mit den Checkpoints ab; ein Bericht steht als `check` in der Ausgabe.
- **Meldungen**: Abschluss, Stillstand, Entscheidungsbedarf. Nicht pickbare Issues
  stehen einmal am Tag in einer Zusammenfassung.

## Aufruf

```sh
bin/factory-watch            # ein Tick
bin/factory-watch status     # Queue und Läufe anzeigen
bin/factory-watch explain    # je Issue: pickbar oder Grund
bin/factory-watch --dry-run  # nichts starten, senden oder schreiben
```

Die Automation `factory-watch` in opencode ruft einmal pro Stunde (Cron `0 * * * *`) einen Subagenten
(Modell `opencode-go/deepseek-v4.1-flash`) auf. Der lädt den Skill `factory-watch`,
führt zuerst `bin/factory-watch` aus und löst danach die steckengebliebenen Läufe nach
der Tabelle im Skill (ADR 0002).

## Konfiguration

`~/.config/factory-watch/config.json` überschreibt die Vorgaben aus
`src/fw/config.py`. Alle Pfade sind auf dem Pi voreingestellt.

## Tests

```sh
tests/run
```

Ohne Netz, ohne echte Telegram-Nachrichten, ohne echte Factory-Läufe.

## Dokumentation

- `GLOSSARY.md` – die Begriffe
- `docs/adr/` – die Entscheidungen
