# ADR 0002: Pickbarkeit deterministisch prüfen, Urteil austauschbar halten

Datum: 2026-12-23

## Kontext

Ob ein Issue „implementierbar und ohne offene Entscheidung“ ist, verlangt ein
Urteil. Ein Modellaufruf pro Issue und Tick wäre teuer und schwer zu prüfen, und ein
falsches Ja startet Arbeit an einem unfertigen Ticket.

## Entscheidung

`fw.readiness.judge` ist eine reine Funktion mit expliziten Regeln: Zuweisung,
Ausschluss-Labels, offene Checkboxen, Überschriften wie „Open questions“, TBD/TODO,
offene Blocker, zu dünner Rumpf. Jede Ablehnung trägt ihren Grund.

Das Urteil ist die einzige Stelle, die später ein Agent übernehmen kann: gleiche
Schnittstelle, gleicher Rückgabetyp, gleiche Tests.

## Folgen

- Jede Ablehnung ist nachvollziehbar und im Tagesbericht lesbar.
- Ein Issue kann an einer Formulierung scheitern, die ein Mensch als geklärt liest.
  Dann schärft man den Text oder entfernt das Label.
- Ein Modell-Urteil kann später ohne Umbau der Queue danebengesetzt werden.
