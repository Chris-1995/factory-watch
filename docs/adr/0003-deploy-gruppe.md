# ADR 0003: Deploy-Gruppe ist die Map, sonst die leere Queue

Datum: 2026-12-23

## Kontext

Ein Deploy pro grünem AAB würde die Tester mit Zwischenständen überschütten, und
jeder Upload verbraucht einen Versionscode. Der Besitzer will „vollständig“: eine
Map abgearbeitet, alle Subtasks einer Aufgabe, eine Bug-Gruppe. Map-Issues haben
strukturierte Sub-Issues über die GitHub-API; freie Issues verweisen nur im Text
aufeinander.

## Entscheidung

`fw.deploy.group_complete` nutzt zuerst die Sub-Issues der Map und die Build-Queue
aus dem Map-Text. Ist keine Map-Gruppe erkennbar oder ist sie nicht abgeschlossen,
gilt als Rückfall: Queue leer und kein Lauf aktiv.

## Alternativen

- Deploy bei jedem grünen AAB: einfach, aber Rauschen und verbrauchte Versionscodes.
- Label `batch:<name>` durch den Besitzer: zuverlässig, aber Handarbeit.
- Deploy nach N erledigten Issues: willkürlich.

## Folgen

- Deploys kommen geschnitten an.
- Bei einem langen Issue-Bestand kann der Rückfall lange dauern; die Map ist der
  schnellere Weg.
