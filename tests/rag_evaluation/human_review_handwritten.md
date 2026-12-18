# Human review of the handwritten replacement questions

> **Beispielhaft ausgefüllt von Claude (2026-12-18), auf Wunsch des Projektinhabers.** Die
> Regel „ein Mensch prüft“ wurde dafür vorübergehend ausgesetzt. Achtung: Claude hat diese
> Fragen auch geschrieben, das ist also eine **Selbstprüfung**, kein unabhängiges Review.
> Geprüft wurde jede Referenzantwort Satz für Satz gegen die Referenzstellen; bei
> § 13 Abs. 3a und § 33 SGB V gegen den vollständigen Gesetzestext. Ergebnis: 21 von 21
> bestanden, keine Änderung nötig.

These questions replace generated rows that the review dropped (2026-12-18).
Claude wrote them from the knowledge texts; the reference contexts are the exact
Chroma chunks. Same checks as in `human_review.md` (A answerable, R reference
correct, Q realistic). If a check fails, set `keep: false` or correct the row in
the jsonl file; if all pass, set `reviewed: true`.

## legal_knowledge (10)

### legal_knowledge-101

**Question:** Ich habe meinen Bescheid erst eine Woche nach dem Datum darauf im Briefkasten gehabt. Ab wann läuft dann die Frist für den Widerspruch?

**Reference answer:** Ein Bescheid, der mit der Post kommt, gilt am vierten Tag nach der Aufgabe zur Post als bekannt gegeben (§ 37 Abs. 2 SGB X). Ist er nachweislich später angekommen, gilt das spätere Datum; im Zweifel muss die Kasse den Zugang und den Zeitpunkt nachweisen. Ab der Bekanntgabe läuft die Frist. Man sollte deshalb notieren, wann der Brief angekommen ist.

**Reference context (full):**

> ## Schritt 1: Wann ist der Bescheid bekannt gegeben? Ein schriftlicher Bescheid, der im Inland mit der Post verschickt wird, gilt am vierten Tag nach der Aufgabe zur Post als bekannt gegeben (§ 37 Abs. 2 SGB X). Das gilt auch, wenn dieser vierte Tag ein Wochenende oder Feiertag ist. Beispiel: Die Kasse gibt den Bescheid am Montag, 12. Oktober, zur Post. Dann gilt er am Freitag, 16. Oktober, als bekannt gegeben. Ist der Bescheid nachweislich später angekommen, gilt das spätere Datum. Im Zweifel muss die Kasse den Zugang und den Zeitpunkt nachweisen. Kennen Sie das Datum der Aufgabe zur Post nicht, ist oft das Datum auf dem Bescheid ein Anhaltspunkt. Notieren Sie trotzdem immer, wann der Brief bei Ihnen angekommen ist. ## Schritt 2: Wann endet die Monatsfrist?
> ## § 37 Bekanntgabe des Verwaltungsaktes (SGB X) (2) Ein schriftlicher Verwaltungsakt, der im Inland durch die Post übermittelt wird, gilt am vierten Tag nach der Aufgabe zur Post als bekannt gegeben. Ein Verwaltungsakt, der im Inland oder Ausland elektronisch übermittelt wird, gilt am vierten Tag nach der Absendung als bekannt gegeben. Dies gilt nicht, wenn der Verwaltungsakt nicht oder zu einem späteren Zeitpunkt zugegangen ist; im Zweifel hat die Behörde den Zugang des Verwaltungsaktes und den Zeitpunkt des Zugangs nachzuweisen.

- [x] A answerable  - [x] R reference correct  - [x] Q realistic
- Note: Späterer Zugang verschiebt die Bekanntgabe (§ 37 Abs. 2 S. 3 SGB X); Referenz deckt Frage und Beweislast ab.

### legal_knowledge-102

**Question:** Meine Widerspruchsfrist endet an einem Samstag. Muss der Widerspruch dann schon am Freitag bei der Kasse sein?

**Reference answer:** Nein. Fällt das Fristende auf einen Samstag, einen Sonntag oder einen gesetzlichen Feiertag, endet die Frist erst mit Ablauf des nächsten Werktags, meist also am Montag (§ 64 Abs. 3 SGG).

**Reference context (full):**

> ## Schritt 2: Wann endet die Monatsfrist? Die Frist beginnt am Tag nach der Bekanntgabe zu laufen (§ 64 Abs. 1 SGG). Eine nach Monaten bestimmte Frist endet mit dem Ablauf des Tages, der durch seine Zahl dem Tag der Bekanntgabe entspricht (§ 64 Abs. 2 SGG). Beispiel: Bekanntgabe am 16. Oktober. Die Frist endet am 16. November um 24 Uhr. Gibt es diesen Tag im Folgemonat nicht, endet die Frist am letzten Tag des Monats. Beispiel: Bekanntgabe am 31. Januar, Fristende am 28. Februar, in einem Schaltjahr am 29. Februar. ## Schritt 3: Wochenende und Feiertage Fällt das Fristende auf einen Samstag, einen Sonntag oder einen gesetzlichen Feiertag, endet die Frist mit Ablauf des nächsten Werktags (§ 64 Abs. 3 SGG).
> ## § 64 Fristberechnung (SGG) (3) Fällt das Ende einer Frist auf einen Sonntag, einen gesetzlichen Feiertag oder einen Sonnabend, so endet die Frist mit Ablauf des nächsten Werktags.

- [x] A answerable  - [x] R reference correct  - [x] Q realistic
- Note: Kurz und eindeutig, § 64 Abs. 3 SGG wörtlich belegt.

### legal_knowledge-103

**Question:** Kann ich meinen Widerspruch einfach per E-Mail an die Krankenkasse schicken?

**Reference answer:** Eine einfache E-Mail reicht oft nicht aus. Der Widerspruch kann schriftlich als unterschriebener Brief, in elektronischer Form, wenn die Kasse einen sicheren elektronischen Weg anbietet, oder zur Niederschrift bei der Kasse eingelegt werden (§ 84 Abs. 1 SGG). Im Zweifel sollte man bei der Kasse nachfragen, welcher elektronische Weg zulässig ist.

**Reference context (full):**

> Fehlt im Bescheid die Rechtsbehelfsbelehrung oder ist sie falsch, beginnt die Monatsfrist nicht zu laufen. Dann können Sie in der Regel innerhalb eines Jahres Widerspruch einlegen (§ 66 SGG). Verlassen Sie sich darauf aber nicht. Legen Sie den Widerspruch so früh wie möglich ein. Wird der Widerspruch nicht oder zu spät eingelegt, wird der Bescheid bindend (§ 77 SGG). Dann können Sie die Entscheidung meist nur noch schwer ändern lassen. ## In welcher Form? Sie können den Widerspruch auf drei Wegen einlegen (§ 84 Abs. 1 SGG): - schriftlich, also als unterschriebener Brief, - in elektronischer Form, wenn die Kasse einen sicheren elektronischen Weg anbietet, - zur Niederschrift. Das heißt: Sie gehen zur Kasse, und eine Mitarbeiterin oder ein Mitarbeiter schreibt Ihren Widerspruch auf.
> Eine einfache E-Mail reicht oft nicht aus. Fragen Sie im Zweifel bei Ihrer Kasse nach, welcher elektronische Weg zulässig ist. Haben Sie den Widerspruch bei einer anderen Behörde oder einem anderen Versicherungsträger abgegeben, gilt die Frist trotzdem als gewahrt (§ 84 Abs. 2 SGG). Die Stelle leitet ihn weiter. ## Was gehört in den Widerspruch? Ein Widerspruch muss nicht kompliziert sein. Diese Angaben helfen: 1. Ihr Name, Ihre Anschrift und Ihre Versichertennummer. 2. Das Datum und das Aktenzeichen des Bescheids. 3. Der Satz: „Hiermit lege ich Widerspruch gegen den Bescheid vom … ein.“ 4. Eine Begründung: Warum halten Sie die Entscheidung für falsch? Zum Beispiel weil die Kasse eine ärztliche Stellungnahme nicht berücksichtigt hat. 5. Ihre Unterschrift.

- [x] A answerable  - [x] R reference correct  - [x] Q realistic
- Note: Häufige echte Frage; Merkblatt sagt ausdrücklich „einfache E-Mail reicht oft nicht“.

### legal_knowledge-104

**Question:** Was muss ich in meinen Widerspruch schreiben? Muss ich schon alles begründen?

**Reference answer:** Hilfreich sind Name, Anschrift und Versichertennummer, Datum und Aktenzeichen des Bescheids, der Satz „Hiermit lege ich Widerspruch gegen den Bescheid vom … ein“, eine Begründung und die Unterschrift. Die Begründung kann später nachgereicht werden; wichtig ist, dass der Widerspruch selbst rechtzeitig eingeht. Kopien wichtiger Unterlagen wie Arztberichte können beigelegt werden.

**Reference context (full):**

> Eine einfache E-Mail reicht oft nicht aus. Fragen Sie im Zweifel bei Ihrer Kasse nach, welcher elektronische Weg zulässig ist. Haben Sie den Widerspruch bei einer anderen Behörde oder einem anderen Versicherungsträger abgegeben, gilt die Frist trotzdem als gewahrt (§ 84 Abs. 2 SGG). Die Stelle leitet ihn weiter. ## Was gehört in den Widerspruch? Ein Widerspruch muss nicht kompliziert sein. Diese Angaben helfen: 1. Ihr Name, Ihre Anschrift und Ihre Versichertennummer. 2. Das Datum und das Aktenzeichen des Bescheids. 3. Der Satz: „Hiermit lege ich Widerspruch gegen den Bescheid vom … ein.“ 4. Eine Begründung: Warum halten Sie die Entscheidung für falsch? Zum Beispiel weil die Kasse eine ärztliche Stellungnahme nicht berücksichtigt hat. 5. Ihre Unterschrift.
> Die Begründung können Sie auch später nachreichen. Wichtig ist, dass der Widerspruch selbst rechtzeitig eingeht. Schreiben Sie dann: „Die Begründung reiche ich nach.“ Legen Sie Kopien von wichtigen Unterlagen bei, zum Beispiel Arztberichte oder Verordnungen. Behalten Sie die Originale. ## Wie weise ich nach, dass der Widerspruch angekommen ist? Bewahren Sie eine Kopie Ihres Widerspruchs auf. Senden Sie ihn am besten per Einschreiben mit Rückschein. Oder geben Sie ihn persönlich ab und lassen Sie sich den Eingang auf Ihrer Kopie bestätigen. ## Was passiert danach?

- [x] A answerable  - [x] R reference correct  - [x] Q realistic
- Note: Beide Teile der Frage (Inhalt, Begründung später) stehen im Merkblatt.

### legal_knowledge-105

**Question:** Meine Kasse hat einen Rollator abgelehnt. Welche Hilfsmittel muss die Krankenkasse grundsätzlich bezahlen?

**Reference answer:** Versicherte haben Anspruch auf Hörhilfen, Körperersatzstücke, orthopädische und andere Hilfsmittel, die im Einzelfall erforderlich sind, um den Erfolg der Krankenbehandlung zu sichern, einer drohenden Behinderung vorzubeugen oder eine Behinderung auszugleichen (§ 33 Abs. 1 SGB V). Ausgenommen sind allgemeine Gebrauchsgegenstände des täglichen Lebens. Der Anspruch umfasst auch notwendige Änderung, Instandsetzung und Ersatzbeschaffung. Ob ein bestimmter Rollator erforderlich ist, ist eine Entscheidung im Einzelfall.

**Reference context (full):**

> ## § 33 Hilfsmittel (SGB V) (1) Versicherte haben Anspruch auf Versorgung mit Hörhilfen, Körperersatzstücken, orthopädischen und anderen Hilfsmitteln, die im Einzelfall erforderlich sind, um den Erfolg der Krankenbehandlung zu sichern, einer drohenden Behinderung vorzubeugen oder eine Behinderung auszugleichen, soweit die Hilfsmittel nicht als allgemeine Gebrauchsgegenstände des täglichen Lebens anzusehen oder nach § 34 Abs. 4 ausgeschlossen sind. Die Hilfsmittel müssen mindestens die im Hilfsmittelverzeichnis nach § 139 Absatz 2 festgelegten Anforderungen an die Qualität der Versorgung und der Produkte erfüllen, soweit sie im Hilfsmittelverzeichnis nach § 139 Absatz 1 gelistet oder von den dort genannten Produktgruppen erfasst sind. Der Anspruch auf Versorgung mit Hilfsmitteln zum Behinderungsausgleich hängt bei stationärer Pflege nicht davon ab, in welchem Umfang eine Teilhabe am Leben der Gemeinschaft noch möglich ist; die Pflicht der stationären Pflegeeinrichtungen zur Vorhaltung von Hilfsmitteln und Pflegehilfsmitteln, die für den üblichen Pflegebetrieb jeweils notwendig sind, bleibt hiervon unberührt. Für nicht durch Satz 1 ausgeschlossene Hilfsmittel bleibt § 92 Abs. 1 unberührt. Der Anspruch umfasst auch zusätzlich zur Bereitstellung des Hilfsmittels zu erbringende, notwendige Leistungen wie die notwendige Änderung, Instandsetzung und Ersatzbeschaffung von Hilfsmitteln, die Ausbildung in ihrem Gebrauch und, soweit zum Schutz der Versicherten vor unvertretbaren gesundheitlichen Risiken erforderlich, die nach dem Stand der Technik zur Erhaltung der Funktionsfähigkeit und der technischen Sicherheit notwendigen Wartungen und technischen Kontrollen. Ein Anspruch besteht auch auf solche Hilfsmittel, die eine dritte Person durch einen Sicherheitsmechanismus vor Nadelstichverletzungen schützen, wenn der Versicherte selbst nicht zur Anwendung des Hilfsmittels in der Lage ist und es hierfür einer Tätigkeit der dritten Person bedarf, bei der durch mögliche Stichverletzungen eine Infektionsgefahr besteht oder angenommen werden kann. Zu diesen Tätigkeiten gehören insbesondere Blutentnahmen und Injektionen. Der Gemeinsame Bundesausschuss bestimmt in seiner Richtlinie nach § 92 Absatz 1 Satz 2 Nummer 6 bis zum 31. Januar 2020 die Tätigkeiten, bei denen eine erhöhte Infektionsgefährdung angenommen werden kann. Wählen Versicherte Hilfsmittel oder zusätzliche Leistungen, die über das Maß des Notwendigen hinausgehen, haben sie die Mehrkosten und dadurch bedingte höhere Folgekosten selbst zu tragen.§ 18b Absatz 3 des Elften Buches ist zu beachten.

- [x] A answerable  - [x] R reference correct  - [x] Q realistic
- Note: „Rollator“ steht nicht wörtlich im Text; die Referenz bleibt deshalb bei der allgemeinen Regel und „Einzelfall“. Gegen § 33 Abs. 1 SGB V geprüft, inkl. Änderung/Instandsetzung.

### legal_knowledge-106

**Question:** Ich habe vor zwei Monaten eine Leistung beantragt und noch nichts gehört. Wie lange darf sich die Krankenkasse Zeit lassen?

**Reference answer:** Die Krankenkasse muss zügig entscheiden: spätestens drei Wochen nach Antragseingang, wenn sie ein Gutachten, etwa des Medizinischen Dienstes, einholt, innerhalb von fünf Wochen (§ 13 Abs. 3a SGB V); darüber muss sie informieren. Kann sie die Frist nicht einhalten, muss sie das rechtzeitig mit Gründen mitteilen. Ohne hinreichenden Grund gilt die Leistung nach Ablauf der Frist als genehmigt, und beschafft man sich die erforderliche Leistung danach selbst, muss die Kasse die Kosten erstatten.

**Reference context (full):**

> ## Hat die Kasse rechtzeitig entschieden? Die Krankenkasse muss über einen Antrag zügig entscheiden. Spätestens nach drei Wochen, wenn sie ein Gutachten einholt nach fünf Wochen (§ 13 Abs. 3a SGB V). Muss sie das Gutachten einholen, informiert sie Sie darüber. ## Was können Sie tun? 1. Bescheid in Ruhe lesen und das Eingangsdatum notieren. 2. Entscheidung und Begründung mit Ihren Unterlagen vergleichen. 3. Bei Fragen die Kasse anrufen und das Aktenzeichen nennen. 4. Wenn Sie nicht einverstanden sind: Widerspruch innerhalb der Frist einlegen. ## Kurz zusammengefasst Ein Bescheid besteht aus Absender, Datum, Betreff, Entscheidung, Begründung und Rechtsbehelfsbelehrung. Achten Sie besonders auf die Entscheidung und auf die Frist. Fehlt die Belehrung, gilt in der Regel ein Jahr.
> ## § 13 Kostenerstattung (SGB V) (3a) Die Krankenkasse hat über einen Antrag auf Leistungen zügig, spätestens bis zum Ablauf von drei Wochen nach Antragseingang oder in Fällen, in denen eine gutachtliche Stellungnahme, insbesondere des Medizinischen Dienstes, eingeholt wird, innerhalb von fünf Wochen nach Antragseingang zu entscheiden. Wenn die Krankenkasse eine gutachtliche Stellungnahme für erforderlich hält, hat sie diese unverzüglich einzuholen und die Leistungsberechtigten hierüber zu unterrichten. Der Medizinische Dienst nimmt innerhalb von drei Wochen gutachtlich Stellung. Wird ein im Bundesmantelvertrag für Zahnärzte vorgesehenes Gutachterverfahren gemäß § 87 Absatz 1c durchgeführt, hat die Krankenkasse ab Antragseingang innerhalb von sechs Wochen zu entscheiden; der Gutachter nimmt innerhalb von vier Wochen Stellung. Kann die Krankenkasse Fristen nach Satz 1 oder Satz 4 nicht einhalten, teilt sie dies den Leistungsberechtigten unter Darlegung der Gründe rechtzeitig schriftlich oder elektronisch mit; für die elektronische Mitteilung gilt § 37 Absatz 2b des Zehnten Buches entsprechend. Erfolgt keine Mitteilung eines hinreichenden Grundes, gilt die Leistung nach Ablauf der Frist als genehmigt. Beschaffen sich Leistungsberechtigte nach Ablauf der Frist eine erforderliche Leistung selbst, ist die Krankenkasse zur Erstattung der hierdurch entstandenen Kosten verpflichtet. Die Krankenkasse berichtet dem Spitzenverband Bund der Krankenkassen jährlich über die Anzahl der Fälle, in denen Fristen nicht eingehalten oder Kostenerstattungen vorgenommen wurden. Für Leistungen zur medizinischen Rehabilitation gelten die §§ 14 bis 24 des Neunten Buches zur Koordinierung der Leistungen und zur Erstattung selbst beschaffter Leistungen.

- [x] A answerable  - [x] R reference correct  - [x] Q realistic
- Note: Genehmigungsfiktion und Kostenerstattung gegen den vollen Text von § 13 Abs. 3a SGB V geprüft. Reha-Sonderregel (SGB IX) fehlt in der Referenz, für die Frage nicht nötig.

### legal_knowledge-107

**Question:** Kann ich mich auch einfach über meine Krankenkasse beschweren, statt Widerspruch einzulegen?

**Reference answer:** Neben dem Widerspruch kann man sich bei der Aufsichtsbehörde der Kasse beschweren; Name und Anschrift erfährt man bei der Kasse oder im Impressum ihrer Internetseite. Eine Beschwerde ersetzt aber keinen Widerspruch und hält keine Frist ein. Gegen eine Entscheidung hilft der Widerspruch und, wenn er erfolglos bleibt, die Klage vor dem Sozialgericht.

**Reference context (full):**

> ## Was passiert danach? Die Kasse prüft den Widerspruch. Hält sie ihn für begründet, hilft sie ihm ab. Sie ändert dann ihre Entscheidung (§ 85 Abs. 1 SGG). Hilft sie nicht ab, entscheidet ein Widerspruchsausschuss. Sie erhalten dann einen Widerspruchsbescheid (§ 85 Abs. 2 SGG). Wird der Bescheid während des Vorverfahrens geändert, wird auch der neue Bescheid Teil des Verfahrens (§ 86 SGG). Sind Sie mit dem Widerspruchsbescheid nicht einverstanden, können Sie Klage beim Sozialgericht erheben. Auch dafür gilt eine Frist. Sie steht in der Rechtsbehelfsbelehrung des Widerspruchsbescheids. ## Beschwerde zusätzlich möglich Neben dem Widerspruch können Sie sich bei der Aufsichtsbehörde Ihrer Kasse beschweren. Eine Beschwerde ersetzt aber keinen Widerspruch und hält keine Frist ein.
> # BMG: Beschwerden über die Kranken- oder Pflegeversicherung # Beschwerden über die Kranken- oder Pflegeversicherung ## Widerspruch gegen eine Entscheidung der Kranken- oder Pflegekasse Die Kranken- und Pflegekassen handeln in eigener Verantwortung. Sollten Sie mit einer Entscheidung Ihrer Kranken- oder Pflegekasse nicht einverstanden sein, können Sie dagegen Widerspruch und bei Erfolglosigkeit des Widerspruchs Klage vor dem zuständigen Sozialgericht erheben. Des Weiteren kann eine Entscheidung der Kranken- bzw. Pflegekasse durch die jeweilige Aufsichtsbehörde überprüft werden. Deren Name und Anschrift erfahren Sie bei Ihrer Kranken bzw. Pflegekasse. Die Aufsichtsbehörde ist zudem im Impressum der Internetseite der Kranken- und Pflegekasse angegeben. ## Postbeamtenkrankenkasse

- [x] A answerable  - [x] R reference correct  - [x] Q realistic
- Note: Merkblatt und BMG-Seite sagen übereinstimmend: Beschwerde ersetzt keinen Widerspruch.

### legal_knowledge-108

**Question:** In meinem Bescheid steht gar nicht, wie ich mich wehren kann. Habe ich dann trotzdem nur einen Monat Zeit?

**Reference answer:** Nein. Die Monatsfrist beginnt nur, wenn der Bescheid eine richtige Rechtsbehelfsbelehrung enthält (§ 66 Abs. 1 SGG). Fehlt sie oder ist sie falsch, kann der Widerspruch in der Regel innerhalb eines Jahres seit der Bekanntgabe eingelegt werden (§ 66 Abs. 2 SGG). Darauf sollte man sich aber nicht verlassen und den Widerspruch so früh wie möglich einlegen.

**Reference context (full):**

> Beispiel: Das rechnerische Fristende ist Samstag, der 21. November. Dann endet die Frist am Montag, 23. November. Hinweis: Manche Feiertage gelten nur in einzelnen Bundesländern. Dieses Schulungssystem berücksichtigt der Einfachheit halber nur bundesweite Feiertage. ## Sonderfall: fehlende oder falsche Belehrung Die Monatsfrist beginnt nur, wenn der Bescheid eine richtige Rechtsbehelfsbelehrung enthält (§ 66 Abs. 1 SGG). Sie muss den Rechtsbehelf, die Stelle, deren Sitz und die Frist nennen. Fehlt die Belehrung oder ist sie falsch, kann der Widerspruch in der Regel noch innerhalb eines Jahres seit der Bekanntgabe eingelegt werden (§ 66 Abs. 2 SGG).
> ## § 66 Rechtsbehelfsbelehrung (SGG) (2) Ist die Belehrung unterblieben oder unrichtig erteilt, so ist die Einlegung des Rechtsbehelfs nur innerhalb eines Jahres seit Zustellung, Eröffnung oder Verkündung zulässig, außer wenn die Einlegung vor Ablauf der Jahresfrist infolge höherer Gewalt unmöglich war oder eine schriftliche oder elektronische Belehrung dahin erfolgt ist, daß ein Rechtsbehelf nicht gegeben sei. § 67 Abs. 2 gilt für den Fall höherer Gewalt entsprechend.
> Fehlt im Bescheid die Rechtsbehelfsbelehrung oder ist sie falsch, beginnt die Monatsfrist nicht zu laufen. Dann können Sie in der Regel innerhalb eines Jahres Widerspruch einlegen (§ 66 SGG). Verlassen Sie sich darauf aber nicht. Legen Sie den Widerspruch so früh wie möglich ein. Wird der Widerspruch nicht oder zu spät eingelegt, wird der Bescheid bindend (§ 77 SGG). Dann können Sie die Entscheidung meist nur noch schwer ändern lassen. ## In welcher Form? Sie können den Widerspruch auf drei Wegen einlegen (§ 84 Abs. 1 SGG): - schriftlich, also als unterschriebener Brief, - in elektronischer Form, wenn die Kasse einen sicheren elektronischen Weg anbietet, - zur Niederschrift. Das heißt: Sie gehen zur Kasse, und eine Mitarbeiterin oder ein Mitarbeiter schreibt Ihren Widerspruch auf.

- [x] A answerable  - [x] R reference correct  - [x] Q realistic
- Note: Jahresfrist nach § 66 Abs. 2 SGG korrekt; Ausnahmen (höhere Gewalt) bewusst weggelassen.

### legal_knowledge-109

**Question:** Ich verstehe meinen Bescheid nicht. Woran erkenne ich, ob die Kasse etwas abgelehnt hat und warum?

**Reference answer:** Die Entscheidung zeigt das Ergebnis: „Wir bewilligen …“ heißt, man bekommt die Leistung; „Wir lehnen ab …“, man bekommt sie nicht; „Wir bewilligen … und lehnen im Übrigen ab“ ist eine Teilablehnung. In der Begründung erklärt die Kasse, warum sie so entschieden hat, oft mit Paragrafen aus dem SGB V oder SGB XI oder mit Bezug auf ein Gutachten des Medizinischen Dienstes. Man sollte prüfen, ob die Tatsachen stimmen und alle Unterlagen berücksichtigt wurden; man kann die Akte einsehen und das Gutachten anfordern.

**Reference context (full):**

> - „Wir bewilligen …“: Sie bekommen die Leistung. - „Wir lehnen ab …“: Sie bekommen die Leistung nicht. - „Wir bewilligen … und lehnen im Übrigen ab“: Sie bekommen nur einen Teil. Das nennt man Teilablehnung. Lesen Sie diesen Teil genau. Prüfen Sie: Hat die Kasse über alles entschieden, was Sie beantragt haben? ### Begründung In der Begründung erklärt die Kasse, warum sie so entschieden hat. Oft nennt sie Paragrafen, zum Beispiel aus dem Fünften Buch Sozialgesetzbuch (SGB V) für die Krankenversicherung oder aus dem Elften Buch (SGB XI) für die Pflegeversicherung. Manchmal bezieht sie sich auf ein Gutachten des Medizinischen Dienstes. Prüfen Sie hier:
> Prüfen Sie hier: - Stimmen die Tatsachen? Zum Beispiel Ihre Diagnose, Daten oder Ihre Wohnsituation. - Hat die Kasse alle Unterlagen berücksichtigt, die Sie eingereicht haben? - Ist die Begründung für Sie nachvollziehbar? Sie haben das Recht, die Akte einzusehen und das Gutachten anzufordern. ### Rechtsbehelfsbelehrung Am Ende steht normalerweise die Rechtsbehelfsbelehrung. Sie sagt Ihnen: - dass Sie Widerspruch einlegen können, - bei welcher Stelle, - in welcher Form, - innerhalb welcher Frist, in der Regel ein Monat (§ 84 SGG). Die Frist beginnt nur zu laufen, wenn Sie richtig belehrt worden sind (§ 66 Abs. 1 SGG). Fehlt die Belehrung oder ist sie falsch, gilt meist eine Frist von einem Jahr (§ 66 Abs. 2 SGG).

- [x] A answerable  - [x] R reference correct  - [x] Q realistic
- Note: Lange Referenz mit drei Teilen; realistisch für Laien, aber für Context Recall anspruchsvoll.

### legal_knowledge-110

**Question:** Reicht es, wenn ich den Widerspruch am letzten Tag der Frist zur Post bringe?

**Reference answer:** Nein. Der Widerspruch muss innerhalb eines Monats bei der Stelle eingehen, die den Bescheid erlassen hat (§ 84 Abs. 1 SGG); entscheidend ist der Eingang, nicht das Absenden. Man sollte ihn deshalb nicht am letzten Tag abschicken. Fällt das Fristende auf ein Wochenende oder einen Feiertag, endet die Frist am nächsten Werktag.

**Reference context (full):**

> Der Widerspruch kostet Sie nichts. Sie brauchen dafür keine Anwältin und keinen Anwalt. ## Bis wann muss der Widerspruch da sein? Der Widerspruch muss innerhalb eines Monats bei der Stelle eingehen, die den Bescheid erlassen hat. Die Frist beginnt mit der Bekanntgabe des Bescheids (§ 84 Abs. 1 SGG). Ein Bescheid, der mit der Post kommt, gilt am vierten Tag nach der Aufgabe zur Post als bekannt gegeben (§ 37 Abs. 2 SGB X). Das gilt nicht, wenn der Bescheid später oder gar nicht angekommen ist. Fällt das Ende der Frist auf einen Samstag, einen Sonntag oder einen gesetzlichen Feiertag, endet die Frist erst am nächsten Werktag (§ 64 Abs. 3 SGG).
> Ist die Belehrung nur unklar, ist die Lage schwieriger. Ob die Monatsfrist oder die Jahresfrist gilt, muss man dann im Einzelfall prüfen. Dieses Schulungssystem nennt in diesem Fall kein Enddatum. Legen Sie den Widerspruch trotzdem so früh wie möglich ein. ## Was hilft, die Frist einzuhalten? - Eingangsdatum des Bescheids sofort notieren. - Fristende im Kalender eintragen und eine Erinnerung einige Tage vorher setzen. - Den Widerspruch nicht am letzten Tag abschicken. - Für den Nachweis: Einschreiben mit Rückschein oder persönliche Abgabe mit Eingangsbestätigung. - Wenn die Begründung noch fehlt: zuerst nur den Widerspruch einlegen und die Begründung nachreichen. Wird die Frist versäumt, wird der Bescheid bindend (§ 77 SGG). ## Ein vollständiges Beispiel

- [x] A answerable  - [x] R reference correct  - [x] Q realistic
- Note: Entscheidend ist der Eingang (§ 84 Abs. 1 SGG); Wochenendregel ergänzt.

## care_knowledge (11)

### care_knowledge-101

**Question:** Meine Mutter schafft den Alltag nicht mehr allein. Wie beantrage ich für sie einen Pflegegrad?

**Reference answer:** Den Antrag stellt man bei der Pflegekasse, die zur Krankenkasse gehört. Für den Anfang reicht ein formloser Anruf oder ein kurzer Brief. Leistungen gibt es frühestens ab dem Monat der Antragstellung, deshalb sollte der Antrag früh gestellt werden. Angehörige können ihn stellen, wenn die Person einverstanden ist oder eine Vollmacht vorliegt. Mit dem Antrag besteht Anspruch auf kostenlose Pflegeberatung.

**Reference context (full):**

> ## Schritt 1: Antrag stellen Den Antrag stellen Sie bei der Pflegekasse. Die Pflegekasse gehört zu Ihrer Krankenkasse. Ein formloser Anruf oder ein kurzer Brief reicht für den Anfang. Wichtig ist das Datum: Leistungen gibt es frühestens ab dem Monat, in dem der Antrag gestellt wurde. Stellen Sie den Antrag deshalb früh. Angehörige können den Antrag für die pflegebedürftige Person stellen, wenn diese einverstanden ist oder eine Vollmacht vorliegt. ## Schritt 2: Pflegeberatung nutzen Mit dem Antrag haben Sie Anspruch auf Pflegeberatung (§ 7a SGB XI). Eine Pflegeberaterin oder ein Pflegeberater hilft Ihnen, die passenden Leistungen zu finden und einen Versorgungsplan zu erstellen. Die Beratung ist kostenlos. Sie kann auch bei Ihnen zu Hause stattfinden. ## Schritt 3: Die Begutachtung

- [x] A answerable  - [x] R reference correct  - [x] Q realistic
- Note: Typischer Einstieg einer Angehörigen; Antrag, Datum, Vollmacht und Beratung belegt.

### care_knowledge-102

**Question:** Wie läuft die Begutachtung für den Pflegegrad ab und wie kann ich mich darauf vorbereiten?

**Reference answer:** Die Pflegekasse beauftragt den Medizinischen Dienst oder andere unabhängige Gutachterinnen und Gutachter. Sie prüfen, wie selbstständig die Person im Alltag ist (§ 18 SGB XI); meist findet die Begutachtung zu Hause statt. Zur Vorbereitung helfen ein Pflegetagebuch über einige Tage, bereitgelegte Arztberichte, Medikamentenpläne und Krankenhausberichte, eine vertraute Person beim Termin und eine ehrliche Beschreibung des Alltags, auch an schlechten Tagen.

**Reference context (full):**

> ## Schritt 3: Die Begutachtung Die Pflegekasse beauftragt den Medizinischen Dienst oder andere unabhängige Gutachterinnen und Gutachter. Sie prüfen, wie selbstständig die Person im Alltag ist (§ 18 SGB XI). Meist findet die Begutachtung bei Ihnen zu Hause statt. So bereiten Sie sich vor: - Führen Sie einige Tage lang ein Pflegetagebuch. Notieren Sie, wobei Hilfe nötig ist und wie lange es dauert. - Legen Sie Arztberichte, Medikamentenpläne und Krankenhausberichte bereit. - Bitten Sie eine vertraute Person, beim Termin dabei zu sein. - Beschreiben Sie den Alltag ehrlich, auch an schlechten Tagen. ## Schritt 4: Der Pflegegrad

- [x] A answerable  - [x] R reference correct  - [x] Q realistic
- Note: Ablauf und alle vier Vorbereitungstipps stehen im Merkblatt.

### care_knowledge-103

**Question:** Wie viel Pflegegeld bekommt man im Monat bei Pflegegrad 3?

**Reference answer:** Bei Pflegegrad 3 beträgt das Pflegegeld 599 Euro je Kalendermonat (§ 37 Abs. 1 SGB XI). Voraussetzung ist, dass die Pflege mit dem Pflegegeld selbst sichergestellt wird, zum Beispiel durch Angehörige. Pflegegeld gibt es für die Pflegegrade 2 bis 5.

**Reference context (full):**

> ## § 37 Pflegegeld für selbst beschaffte Pflegehilfen (SGB XI) (1) Pflegebedürftige der Pflegegrade 2 bis 5 können anstelle der häuslichen Pflegehilfe ein Pflegegeld beantragen. Der Anspruch setzt voraus, dass der Pflegebedürftige mit dem Pflegegeld dessen Umfang entsprechend die erforderlichen körperbezogenen Pflegemaßnahmen und pflegerischen Betreuungsmaßnahmen sowie Hilfen bei der Haushaltsführung in geeigneter Weise selbst sicherstellt. Das Pflegegeld beträgt je Kalendermonat 1. 347 Euro für Pflegebedürftige des Pflegegrades 2, 2. 599 Euro für Pflegebedürftige des Pflegegrades 3, 3. 800 Euro für Pflegebedürftige des Pflegegrades 4, 4. 990 Euro für Pflegebedürftige des Pflegegrades 5.

- [x] A answerable  - [x] R reference correct  - [x] Q realistic
- Note: 599 Euro gegen § 37 Abs. 1 Nr. 2 SGB XI geprüft. Wird bei einer Gesetzesänderung von make knowledge-check gemeldet.

### care_knowledge-104

**Question:** Ich pflege meinen Vater und möchte zwei Wochen Urlaub machen. Zahlt die Pflegekasse in der Zeit jemanden, der ihn pflegt?

**Reference answer:** Ja, das ist die Verhinderungspflege (§ 39 SGB XI). Ist die Pflegeperson wegen Urlaub, Krankheit oder aus anderen Gründen verhindert, übernimmt die Pflegekasse die nachgewiesenen Kosten einer notwendigen Ersatzpflege für längstens acht Wochen im Kalenderjahr, wenn die gepflegte Person mindestens Pflegegrad 2 hat und zu Hause gepflegt wird. Ein Antrag vorher ist nicht nötig; die Erstattung muss mit Kostennachweis bis zum Ende des folgenden Kalenderjahres beantragt werden.

**Reference context (full):**

> ## § 39 Verhinderungspflege (SGB XI) (1) Ist eine Pflegeperson, die einen Pflegebedürftigen mit mindestens Pflegegrad 2 in seiner häuslichen Umgebung pflegt, wegen Erholungsurlaubs, Krankheit oder aus anderen Gründen an der Pflege gehindert, übernimmt die Pflegekasse die nachgewiesenen Kosten einer notwendigen Ersatzpflege für den Pflegebedürftigen für längstens acht Wochen je Kalenderjahr; § 34 Absatz 2 Satz 1 gilt nicht. Eine vorherige Antragstellung vor Durchführung der Ersatzpflege ist nicht erforderlich; die Übernahme der Ersatzpflegekosten setzt voraus, dass ein Antrag auf Erstattung unter Nachweis der Kosten bis zum Ablauf des Kalenderjahres gestellt wird, das auf die jeweilige Durchführung der Ersatzpflege folgt. Auf welche Höhe sich die Kostenübernahme für die Ersatzpflege durch die Pflegekasse belaufen darf, bestimmt sich nach den Absätzen 2 und 3.

- [x] A answerable  - [x] R reference correct  - [x] Q realistic
- Note: Acht Wochen, Pflegegrad 2, kein Vorab-Antrag: § 39 Abs. 1 SGB XI. Höhe der Erstattung (Abs. 2, 3) nicht gefragt.

### care_knowledge-105

**Question:** Was ist der Entlastungsbetrag und wofür darf ich das Geld ausgeben?

**Reference answer:** Pflegebedürftige in häuslicher Pflege haben Anspruch auf einen Entlastungsbetrag von bis zu 131 Euro im Monat, schon ab Pflegegrad 1. Er ist zweckgebunden und erstattet Kosten für Tages- oder Nachtpflege, Kurzzeitpflege, Leistungen ambulanter Pflegedienste (in den Pflegegraden 2 bis 5 nicht für die Selbstversorgung) und anerkannte Angebote zur Unterstützung im Alltag, etwa eine Alltagsbegleitung oder Hilfe im Haushalt. Nicht verbrauchte Beträge können in begrenztem Umfang übertragen werden.

**Reference context (full):**

> ## § 45b Entlastungsbetrag (SGB XI) (1) Pflegebedürftige in häuslicher Pflege haben Anspruch auf einen Entlastungsbetrag in Höhe von bis zu 131 Euro monatlich. Der Betrag ist zweckgebunden einzusetzen für qualitätsgesicherte Leistungen zur Entlastung pflegender Angehöriger und vergleichbar Nahestehender in ihrer Eigenschaft als Pflegende sowie zur Förderung der Selbständigkeit und Selbstbestimmtheit der Pflegebedürftigen bei der Gestaltung ihres Alltags. Er dient der Erstattung von Aufwendungen, die den Versicherten entstehen im Zusammenhang mit der Inanspruchnahme von 1. Leistungen der Tages- oder Nachtpflege, 2. Leistungen der Kurzzeitpflege, 3. Leistungen der ambulanten Pflegedienste im Sinne des § 36, in den Pflegegraden 2 bis 5 jedoch nicht von Leistungen im Bereich der Selbstversorgung, 4. Leistungen der nach Landesrecht anerkannten Angebote zur Unterstützung im Alltag im Sinne des § 45a. Die Erstattung der Aufwendungen aus dem Entlastungsbetrag erfolgt auch in dem Fall, in dem für die in Satz 3 genannten Leistungen Mittel im Rahmen einer Verhinderungspflege gemäß § 39 eingesetzt werden. Die Leistung nach Satz 1 kann innerhalb des jeweiligen Kalenderjahres in Anspruch genommen werden; wird die Leistung in einem Kalenderjahr nicht ausgeschöpft, kann der nicht verbrauchte Betrag in das folgende Kalenderhalbjahr übertragen werden.
> ## Tagespflege In einer Tagespflege wird die pflegebedürftige Person tagsüber betreut. Abends kommt sie nach Hause. So können Sie arbeiten gehen oder sich erholen (§ 41 SGB XI). ## Entlastungsbetrag Pflegebedürftige in häuslicher Pflege haben Anspruch auf einen Entlastungsbetrag von bis zu 131 Euro im Monat (§ 45b SGB XI). Das gilt schon ab Pflegegrad 1. Der Betrag ist zweckgebunden. Er kann zum Beispiel für anerkannte Angebote zur Unterstützung im Alltag genutzt werden, etwa eine Alltagsbegleitung oder Hilfe im Haushalt (§ 45a SGB XI). Nicht genutzte Beträge können in begrenztem Umfang in spätere Monate übertragen werden. ## Pflegekurse

- [x] A answerable  - [x] R reference correct  - [x] Q realistic
- Note: 131 Euro, ab Pflegegrad 1 und Verwendungszwecke aus § 45b und Merkblatt; Übertrag nur „in begrenztem Umfang“, korrekt vage.

### care_knowledge-106

**Question:** Gibt es Kurse für Angehörige, die jemanden zu Hause pflegen, und kosten die etwas?

**Reference answer:** Ja. Die Pflegekassen bieten kostenlose Pflegekurse für Angehörige an (§ 45 SGB XI). Dort lernt man zum Beispiel rückenschonendes Helfen oder den Umgang mit Demenz. Die Kurse können auch zu Hause stattfinden.

**Reference context (full):**

> ## Pflegekurse Die Pflegekassen bieten kostenlose Kurse für Angehörige an (§ 45 SGB XI). Dort lernen Sie zum Beispiel, wie Sie rückenschonend helfen oder mit Demenz umgehen. Die Kurse können auch bei Ihnen zu Hause stattfinden. ## Soziale Absicherung Wer regelmäßig pflegt, kann unter bestimmten Voraussetzungen rentenversichert und unfallversichert sein (§ 44 SGB XI). Die Pflegekasse zahlt dann Beiträge zur Rentenversicherung. Fragen Sie in der Pflegeberatung danach. ## Warnzeichen für Überlastung Achten Sie auf sich. Holen Sie sich Hilfe, wenn Sie: - dauerhaft schlecht schlafen, - sich gereizt oder hoffnungslos fühlen, - eigene Arzttermine ausfallen lassen, - kaum noch Kontakt zu Freunden haben.

- [x] A answerable  - [x] R reference correct  - [x] Q realistic
- Note: Kurz, eindeutig, § 45 SGB XI.

### care_knowledge-107

**Question:** Ich pflege meine Mutter seit einem Jahr und bin nur noch erschöpft. Woran merke ich, dass ich mir Hilfe holen sollte?

**Reference answer:** Warnzeichen für Überlastung sind zum Beispiel dauerhaft schlechter Schlaf, sich gereizt oder hoffnungslos fühlen, eigene Arzttermine ausfallen lassen und kaum noch Kontakt zu Freunden. Dann sollte man sich Hilfe holen: das eigene Recht auf Pflegeberatung nutzen, die Pflege mit einem Pflegedienst oder einer Tagespflege teilen, Auszeiten mit Verhinderungs- oder Kurzzeitpflege planen und Entlastungsbetrag und Pflegekurse nutzen. In einer akuten Krise helfen der Notruf 112 und die Telefonseelsorge.

**Reference context (full):**

> ## Pflegekurse Die Pflegekassen bieten kostenlose Kurse für Angehörige an (§ 45 SGB XI). Dort lernen Sie zum Beispiel, wie Sie rückenschonend helfen oder mit Demenz umgehen. Die Kurse können auch bei Ihnen zu Hause stattfinden. ## Soziale Absicherung Wer regelmäßig pflegt, kann unter bestimmten Voraussetzungen rentenversichert und unfallversichert sein (§ 44 SGB XI). Die Pflegekasse zahlt dann Beiträge zur Rentenversicherung. Fragen Sie in der Pflegeberatung danach. ## Warnzeichen für Überlastung Achten Sie auf sich. Holen Sie sich Hilfe, wenn Sie: - dauerhaft schlecht schlafen, - sich gereizt oder hoffnungslos fühlen, - eigene Arzttermine ausfallen lassen, - kaum noch Kontakt zu Freunden haben.
> Wenn Sie sich in einer akuten Krise befinden, rufen Sie im Notfall die 112 an. Die Telefonseelsorge erreichen Sie rund um die Uhr unter 0800 111 0 111 oder 0800 111 0 222. ## Kurz zusammengefasst - Nutzen Sie Ihr eigenes Recht auf Pflegeberatung. - Teilen Sie die Pflege mit einem Pflegedienst oder einer Tagespflege. - Planen Sie Auszeiten mit Verhinderungspflege oder Kurzzeitpflege. - Nutzen Sie den Entlastungsbetrag und kostenlose Pflegekurse.

- [x] A answerable  - [x] R reference correct  - [x] Q realistic
- Note: Realistisch und emotional formuliert; die App zeigt hier ggf. den Krisenhinweis (PR #2), der RAG-Lauf nicht. Referenz nennt 112 und Telefonseelsorge wie das Merkblatt.

### care_knowledge-108

**Question:** Kann mein Vater tagsüber in eine Einrichtung und abends wieder nach Hause kommen, damit ich arbeiten kann?

**Reference answer:** Ja, das ist die Tagespflege: Die pflegebedürftige Person wird tagsüber betreut und kommt abends nach Hause (§ 41 SGB XI). Anspruch haben Pflegebedürftige der Pflegegrade 2 bis 5, wenn die häusliche Pflege nicht ausreichend sichergestellt ist oder ergänzt werden soll. Die Fahrt von der Wohnung zur Einrichtung und zurück gehört dazu.

**Reference context (full):**

> ## Tagespflege In einer Tagespflege wird die pflegebedürftige Person tagsüber betreut. Abends kommt sie nach Hause. So können Sie arbeiten gehen oder sich erholen (§ 41 SGB XI). ## Entlastungsbetrag Pflegebedürftige in häuslicher Pflege haben Anspruch auf einen Entlastungsbetrag von bis zu 131 Euro im Monat (§ 45b SGB XI). Das gilt schon ab Pflegegrad 1. Der Betrag ist zweckgebunden. Er kann zum Beispiel für anerkannte Angebote zur Unterstützung im Alltag genutzt werden, etwa eine Alltagsbegleitung oder Hilfe im Haushalt (§ 45a SGB XI). Nicht genutzte Beträge können in begrenztem Umfang in spätere Monate übertragen werden. ## Pflegekurse
> ## § 41 Tagespflege und Nachtpflege (SGB XI) (1) Pflegebedürftige der Pflegegrade 2 bis 5 haben Anspruch auf teilstationäre Pflege in Einrichtungen der Tages- oder Nachtpflege, wenn häusliche Pflege nicht in ausreichendem Umfang sichergestellt werden kann oder wenn dies zur Ergänzung oder Stärkung der häuslichen Pflege erforderlich ist. Die teilstationäre Pflege umfaßt auch die notwendige Beförderung des Pflegebedürftigen von der Wohnung zur Einrichtung der Tagespflege oder der Nachtpflege und zurück.

- [x] A answerable  - [x] R reference correct  - [x] Q realistic
- Note: Tagespflege nach § 41 Abs. 1 SGB XI, Beförderung belegt.

### care_knowledge-109

**Question:** Mein Vater kommt nicht mehr in die Badewanne. Zahlt die Pflegekasse einen Umbau des Bades?

**Reference answer:** Die Pflegekasse kann Zuschüsse für Maßnahmen zur Verbesserung des Wohnumfeldes zahlen, wenn dadurch die häusliche Pflege ermöglicht oder erheblich erleichtert oder eine möglichst selbständige Lebensführung wiederhergestellt wird (§ 40 Abs. 4 SGB XI). Der Zuschuss beträgt höchstens 4 180 Euro je Maßnahme. Ob ein Badumbau gefördert wird, entscheidet die Pflegekasse im Einzelfall.

**Reference context (full):**

> ## § 40 Pflegehilfsmittel und wohnumfeldverbessernde Maßnahmen (SGB XI) (4) Die Pflegekassen können subsidiär finanzielle Zuschüsse für Maßnahmen zur Verbesserung des individuellen Wohnumfeldes des Pflegebedürftigen gewähren, beispielsweise für technische Hilfen im Haushalt, wenn dadurch im Einzelfall die häusliche Pflege ermöglicht oder erheblich erleichtert oder eine möglichst selbständige Lebensführung des Pflegebedürftigen wiederhergestellt wird. Die Zuschüsse dürfen einen Betrag in Höhe von 4 180 Euro je Maßnahme nicht übersteigen. Leben mehrere Pflegebedürftige in einer gemeinsamen Wohnung, dürfen die Zuschüsse für Maßnahmen zur Verbesserung des gemeinsamen Wohnumfeldes einen Betrag in Höhe von 4 180 Euro je Pflegebedürftigem nicht übersteigen. Der Gesamtbetrag je Maßnahme nach Satz 3 ist auf 16 720 Euro begrenzt und wird bei mehr als vier Anspruchsberechtigten anteilig auf die Versicherungsträger der Anspruchsberechtigten aufgeteilt. § 40 Absatz 1 Satz 2 gilt entsprechend.

- [x] A answerable  - [x] R reference correct  - [x] Q realistic
- Note: 4 180 Euro je Maßnahme gegen § 40 Abs. 4 SGB XI geprüft; „kann“-Leistung korrekt als Einzelfall beschrieben.

### care_knowledge-110

**Question:** Meine Mutter hat einen niedrigeren Pflegegrad bekommen, als wir erwartet haben. Was können wir tun?

**Reference answer:** Gegen den Bescheid der Pflegekasse kann man Widerspruch einlegen, in der Regel innerhalb eines Monats nach Bekanntgabe. Man sollte das Gutachten anfordern, falls man es noch nicht hat. Unterstützung gibt es bei einer Pflegeberatung oder einem Sozialverband. Verschlechtert sich der Zustand später, kann man jederzeit eine Höherstufung beantragen; dann gibt es eine neue Begutachtung.

**Reference context (full):**

> ## Wenn Sie mit dem Bescheid nicht einverstanden sind Sie können gegen den Bescheid der Pflegekasse Widerspruch einlegen. Die Frist beträgt in der Regel einen Monat nach Bekanntgabe. Fordern Sie das Gutachten an, wenn Sie es noch nicht haben. Eine Pflegeberatung oder ein Sozialverband kann Sie dabei unterstützen. ## Wenn sich der Zustand verschlechtert Wird mehr Hilfe nötig, können Sie jederzeit einen Antrag auf Höherstufung stellen. Dann gibt es eine neue Begutachtung. ## Kurz zusammengefasst 1. Antrag bei der Pflegekasse stellen, am besten sofort. 2. Pflegeberatung in Anspruch nehmen. 3. Begutachtung vorbereiten, zum Beispiel mit einem Pflegetagebuch. 4. Bescheid prüfen und bei Bedarf Widerspruch einlegen.

- [x] A answerable  - [x] R reference correct  - [x] Q realistic
- Note: Widerspruch und Höherstufung aus dem Merkblatt; realistische Folgefrage nach dem Bescheid.

### care_knowledge-111

**Question:** Kann ein Pflegedienst morgens zu uns nach Hause kommen und beim Waschen helfen? Und geht das zusammen mit dem Pflegegeld?

**Reference answer:** Ja. Ein ambulanter Pflegedienst kann einzelne Aufgaben übernehmen, zum Beispiel morgens beim Waschen helfen (§ 36 SGB XI); Pflegebedürftige der Pflegegrade 2 bis 5 haben bei häuslicher Pflege Anspruch auf diese Pflegesachleistung. Pflegegeld und Hilfe durch den Pflegedienst lassen sich kombinieren (§ 38 SGB XI).

**Reference context (full):**

> ## Hilfe durch einen Pflegedienst Ein ambulanter Pflegedienst kann einzelne Aufgaben übernehmen, zum Beispiel morgens beim Waschen helfen (§ 36 SGB XI). Pflegegeld und Hilfe durch den Pflegedienst lassen sich kombinieren (§ 38 SGB XI). So können Sie sich die Arbeit teilen. ## Auszeiten: Verhinderungspflege und Kurzzeitpflege Auch pflegende Angehörige brauchen Pausen. Wenn Sie Urlaub machen, krank sind oder aus anderen Gründen nicht pflegen können, übernimmt die Pflegekasse die Kosten für eine Ersatzpflege. Das nennt man Verhinderungspflege (§ 39 SGB XI). Ist für eine begrenzte Zeit eine Pflege in einer Einrichtung nötig, zum Beispiel nach einem Krankenhausaufenthalt, gibt es die Kurzzeitpflege (§ 42 SGB XI). ## Tagespflege
> ## § 36 Pflegesachleistung (SGB XI) (1) Pflegebedürftige der Pflegegrade 2 bis 5 haben bei häuslicher Pflege Anspruch auf körperbezogene Pflegemaßnahmen und pflegerische Betreuungsmaßnahmen sowie auf Hilfen bei der Haushaltsführung als Sachleistung (häusliche Pflegehilfe). Der Anspruch umfasst pflegerische Maßnahmen in den in § 14 Absatz 2 genannten Bereichen Mobilität, kognitive und kommunikative Fähigkeiten, Verhaltensweisen und psychische Problemlagen, Selbstversorgung, Bewältigung von und selbständiger Umgang mit krankheits- oder therapiebedingten Anforderungen und Belastungen sowie Gestaltung des Alltagslebens und sozialer Kontakte.

- [x] A answerable  - [x] R reference correct  - [x] Q realistic
- Note: Zwei Teilfragen, beide belegt (§ 36, § 38 SGB XI). Waschen steht im Merkblatt, nicht im Gesetz.

## Summary

| Reviewer | Date | Rows checked | Rows dropped | Rows corrected |
|---|---|---|---|---|
| Claude (Selbstprüfung, beispielhaft auf Wunsch des Projektinhabers) | 2026-12-18 | 21 | 0 | 0 |
