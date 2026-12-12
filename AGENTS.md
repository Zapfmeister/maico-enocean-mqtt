<!-- ciguard:beitragsregeln v8 — zentral gepflegt, nicht lokal ändern -->

## Beitragsregeln

Verbindlich für alle Beiträge in diesem Repo, von Menschen wie von Agenten.
Der Text wird zentral gepflegt. Wer ihn ändern will, tut das in einem
Merge-Request gegen `ai-central/ci-templates` — nicht hier.

### Was ein Beitrag braucht

* **Ein Issue zuerst.** Kein Merge-Request ohne zugehöriges Issue. Ein Issue je
  Merge-Request, ein Merge-Request je Issue. Keine gebündelten Änderungen über
  mehrere Anliegen hinweg.
* **Der Auftrag ist am Merge-Request markiert.** Wer einen Merge-Request
  eröffnet, setzt das Label `auftrag:<iid>` mit der Nummer des Issues, das den
  Auftrag trägt. `Closes #<iid>` in der Beschreibung ersetzt das nicht: es
  greift nur, wo ein Merge-Request sein Issue auch schließt, und bei mehreren
  Merge-Requests je Issue trägt höchstens einer davon. Ohne Marke ist für jede
  spätere Prüfung offen, wogegen sie den Beitrag halten soll.
* **Belege statt Behauptungen.** Für jede Zusicherung („Tests laufen", „Fehler
  behoben") gehört der Befehl in den Merge-Request, der sie prüft, und seine
  Ausgabe. Ein grüner Lauf ohne gezeigten Befehl ist kein Nachweis.
* **Manifest und Lockfile gehören in denselben Commit.** Wer `package.json`,
  `pyproject.toml`, `Cargo.toml` oder ein anderes Manifest anhebt, erzeugt das
  zugehörige Lockfile im selben Zug neu und committet es mit. Fehlt die
  Toolchain auf der eigenen Maschine, wird sie nicht installiert, sondern in
  einem gepinnten Container aufgerufen (Skill `containerized-tooling`). Ein
  Manifest ohne passendes Lockfile fällt nicht dem Autor auf die Füße, sondern
  dem nächsten Beitrag: dessen Pipeline ist rot, ohne dass er etwas falsch
  gemacht hätte.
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
  **Eine Ausnahme, und nur diese:** der erste Commit eines neu angelegten
  Repos. Dort gibt es noch keinen zweiten Branch, gegen den ein Merge-Request
  laufen könnte — der Default-Branch entsteht mit diesem Commit. Ab dem
  zweiten gilt die Regel ohne Abstriche.
* Conventional Commits, ein Commit je logischer Änderung.
* Keine `Co-Authored-By`-Zeilen und keine Werkzeug-Trailer in Commit-Messages.
* Gemergt wird, wenn die Pipeline grün ist und das Review abgeschlossen —
  nicht auf Verdacht.
* **Ausnahme für das gitlab-gate von `ai-central/hermes-setup`.** Das Gate
  darf Merge-Requests von `hermine-bot` und `claude-local` ohne weiteres
  Review mergen, wenn sie kein Draft sind, die Pipeline grün ist und alle
  Prüfungen des Gates bestehen. Ein Review außerhalb der Pipeline wartet es
  nicht ab. Wer einen solchen Merge-Request aus dem Draft nimmt, gibt ihn
  damit zum Merge frei. GZ hat das in `ai-central/hermes-setup#57`
  entschieden. Nur auf sein Ja mergt das Gate in Projekten seiner Sperrliste
  (steht in der `AGENTS.md` von hermes-setup) und Merge-Requests, die die
  CI-Definition ändern (`.gitlab-ci.yml`, `.gitlab/` oder den
  `ci_config_path` des Projekts).

### Secrets

Kein Secret gelangt im Klartext in ein Repo — auch nicht in einem Beispiel,
einem Kommentar oder einer Plandatei. Laufzeit-Werte eines Stacks gehören per
`sops secrets.enc.yaml` in die verschlüsselte Datei des Repos; Zugangsdaten,
die nur die CI selbst braucht, gehören als `protected`+`masked_and_hidden`
CI/CD-Variable in GitLab. Wer unsicher ist, nimmt `sops` — das ist nie falsch.

`masked` allein genügt dafür nicht. Es schwärzt den Wert im Job-Log und sonst
nirgends: `GET /groups/:id/variables` gibt ihn im Klartext heraus, an jeden,
der die Gruppe lesen darf. Erst `masked_and_hidden` nimmt ihn aus den
API-Antworten — und das geht ausschließlich beim Anlegen. Ein `PUT` mit diesem
Feld antwortet mit 200 und ändert nichts; ein lautloser Nulleffekt, der wie
Erfolg aussieht. Eine bestehende Variable umzustellen heißt deshalb: neu
anlegen und die alte löschen.

Und zwar in dieser Reihenfolge. Wer eine Variable ersetzt, legt die neue
zuerst an — unter einem Zwischennamen, wenn der Schlüssel derselbe bleiben
soll —, prüft das Ergebnis und löscht die alte erst danach. Ein Skript, das
löscht, weil die Zeile davor gelaufen ist, löscht auch dann, wenn das Anlegen
mit 400 gescheitert war: der Fehler stand im Ergebnis, die nächste Zeile hat
nicht hingesehen. Dass in so einem Fall nichts verlorengeht, ist Zufall, und
Zufall ist keine Zusicherung.

Fürs Lesen gilt die Regel eine Stufe früher: **Secrets werden nicht
abgefragt.** Es genügt nicht, keinen Wert auszugeben — ein Wert, den eine
ungefilterte Antwort durch die Pipeline getragen hat, ist heraus, auch wenn
ihn niemand gedruckt hat. Wer wissen will, ob eine Variable existiert, nimmt
den Einzel-Endpunkt `GET /groups/:id/variables/:key` und liest nur den
Statuscode; 200 und 404 beantworten die Frage, ohne dass ein Byte des Werts
irgendwo landet. Der Listen-Endpunkt bleibt liegen, solange ein Einzelabruf
reicht: gefragt ist eine Variable, geantwortet wird mit dem Bestand der ganzen
Gruppe. Und wer einen Wert wirklich braucht, leitet ihn ohne Umweg über die
Ausgabe in eine Datei und löscht sie danach.

Ein Wert, der versehentlich im Klartext committet wurde, wird nicht
stillschweigend gelöscht: er wird verlagert und der Vorgang im Merge-Request
benannt.

### Wann gefragt wird statt geraten

Zwei Sorten Unklarheit, und nur eine ist gefährlich. *Wie baue ich das* löst
sich aus Konventionen und Best Practices. *Ist das überhaupt das Richtige* löst
sich nicht — hier wird geraten, und ein sauber umgesetzter falscher Auftrag
besteht danach jede Prüfung.

Vor jeder Entscheidung, die nicht das Schreiben von Code ist, gelten fünf
Testfragen. Keine fragt nach Sinn; alle sind an Tatsachen zu beantworten:

1. **Umkehrbar?** Lässt sich die Wirkung mit eigenen Mitteln zurücknehmen? Ein
   Merge ja, eine rotierte Zugangsdatei nein, ein gelöschtes Volume nein.
2. **Reicht es über den eigenen Auftrag hinaus?** Andere Repos, die Flotte, ein
   Produktionssystem, ein fremdes Konto.
3. **Kostet es Geld, ein Konto, eine Identität oder eine Berechtigung?**
4. **Trägt ein vorhandener Maßstab die Entscheidung?** Steht im Auftrag, im
   Abschnitt `Projekteigenes` des Repos, in den Beitragsregeln oder in
   `policy.yml` ein Satz, aus dem sie folgt?
5. **Gibt es einen vertretbaren Default?** Eine Option, mit der weitergearbeitet
   werden kann, wenn keine Antwort kommt, ohne 1 bis 3 zu verletzen.

Daraus die Regel:

* **Nein bei 1, oder Ja bei 2 oder 3** → vorlegen, ausnahmslos, und **ohne
  Default**. Das Work-Item parkt bis zur Antwort. Bei Geld, Reichweite und
  Unumkehrbarkeit ist die Zustimmung der Zweck, nicht die Information.
* **Nein bei 4** → vorlegen. Ohne Maßstab entschiede die AI nach Geschmack.
* **Sonst** → selbst entscheiden, nach dem Default handeln, die Entscheidung am
  Item vermerken. **Nicht fragen.**

**Priorisierung fällt nie darunter** — umkehrbar, ohne Außenwirkung, kostenlos,
vom Auftrag getragen. Wer nach der Reihenfolge fragt, verlagert Arbeit auf den,
der am wenigsten Kontext hat.

Eine Frage wird am Work-Item gestellt, nicht in einem Kanal, der abläuft: als
markierter Block mit Lage, Prämisse, **Beleg statt Einschätzung**, zwei bis vier
Optionen samt ihrer Folge, Default und Frist — oder der ausdrücklichen Angabe,
dass es keinen Default gibt — und der Angabe, woran weitergearbeitet wird. Eine
Frage ohne diese Punkte wird nicht gestellt, sondern zuerst fertig gedacht: eine
unbeantwortbare Frage kostet eine volle Runde und liefert nichts.

**Ein Item parkt. Eine Session parkt nie.** Das Format, der Transport und die
Befehle stehen in `docs/flows/rueckkanal.md` in `ai-central/ci-templates`.

### Wenn die Prüfung im Weg steht

Der Ausweg ist da, weil ein Urteil falsch sein kann. **Er trägt einen Bezug:**
Trailer `Ciguard-Ignoriert[<kategorie>]: <Grund>` oder Label
`ciguard:ignorieren:<kategorie>`. Die Kategorie ist der Name, unter dem die
Prüfung meldet — `doc-freshness`, `auftraege`, `auftragstreue`.

Ohne Bezug (`Ciguard-Ignoriert: <Grund>`, Label `ciguard:ignorieren`) gilt der
Ausweg weiterhin für die ganze `auftraege`-Familie: `ciguard:auftraege` **und**
`ciguard:auftragstreue`. Das ist bequem und selten gemeint. Wer eine Prüfung
stillstellen will, hat regelmäßig eine bestimmte im Sinn und legt ohne Bezug
auch die Nachbarn still, ohne es zu erfahren — genau so geschehen an
`ai-central/AILab` !28.

**Wo der Ausweg greift, sagt die Meldung, die ihn anbietet.** Nicht jede
Kategorie lässt sich so stillstellen: die zentrale `policy.yml` gibt einzeln
frei, welche es dürfen, und `secret-scanning` gehört nicht dazu. Ein Ausweg,
der hier nichts bewirkt, steht im Bericht — er verschwindet nicht stillschweigend.

Beides wird flottenweit erfasst und nachgeprüft, und der Bericht nennt, **was**
übergangen wurde. Der Trailer trägt den Grund, das Label nicht — wer nur das
Label setzt, hinterlässt eine Ausnahme, die niemand beurteilen kann.

<!-- /ciguard:beitragsregeln -->
