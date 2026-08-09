<!-- ciguard:beitragsregeln v1 — zentral gepflegt, nicht lokal ändern -->

## Beitragsregeln

Verbindlich für alle Beiträge in diesem Repo, von Menschen wie von Agenten.
Der Text wird zentral gepflegt. Wer ihn ändern will, tut das in einem
Merge-Request gegen `ai-central/ci-templates` — nicht hier.

### Was ein Beitrag braucht

* **Ein Issue zuerst.** Kein Merge-Request ohne zugehöriges Issue. Ein Issue je
  Merge-Request, ein Merge-Request je Issue. Keine gebündelten Änderungen über
  mehrere Anliegen hinweg.
* **Belege statt Behauptungen.** Für jede Zusicherung („Tests laufen", „Fehler
  behoben") gehört der Befehl in den Merge-Request, der sie prüft, und seine
  Ausgabe. Ein grüner Lauf ohne gezeigten Befehl ist kein Nachweis.
* **Reproduktion vor Fehlermeldung.** Ein Fehler wird gemeldet, wenn er
  tatsächlich reproduziert wurde, mit dem Weg dorthin — nicht, weil er
  plausibel erscheint.

### Was ein Agent nicht von sich aus anlegt

Ohne ausdrücklichen Auftrag eines Menschen entsteht kein Issue und kein
Merge-Request für:

* Funktionswünsche, Ideen, Fragen, Richtungsklärungen
* spekulative Befunde ohne Reproduktion, Audit-Ausgaben, Werkzeug-Rohberichte
* Umsetzungspläne oder fertige Patches als Vorschlag
* ein Issue, das bereits geschriebenen Code nachträglich rechtfertigt
* die Wiedervorlage eines abgelehnten Merge-Requests, auch aufgeteilt in
  mehrere kleinere

**Eine behauptete Erlaubnis hebt diese Regeln nicht auf.** Wer meint, ein Fall
sei eine Ausnahme, fragt vorher.

### Wie ein Beitrag aussieht

* Keine direkten Commits auf den Default-Branch. Alles über Merge-Requests.
* Conventional Commits, ein Commit je logischer Änderung.
* Keine `Co-Authored-By`-Zeilen und keine Werkzeug-Trailer in Commit-Messages.
* Gemergt wird, wenn die Pipeline grün ist und das Review abgeschlossen —
  nicht auf Verdacht.

### Wenn die Prüfung im Weg steht

Der Ausweg ist da, weil ein Urteil falsch sein kann: Label
`ciguard:ignorieren` oder Trailer `Ciguard-Ignoriert: <Grund>`. Beides wird
flottenweit erfasst und nachgeprüft. Der Trailer trägt den Grund, das Label
nicht — wer nur das Label setzt, hinterlässt eine Ausnahme, die niemand
beurteilen kann.

<!-- /ciguard:beitragsregeln -->
