# Human review of the RAGAs test sets

> **Vorausgefüllt von Claude, bestätigt vom Projektinhaber (2026-12-18).** Claude hat die
> 15 Einträge bewertet; der Projektinhaber hat die 7 abgelehnten Fragen geprüft und der
> Ablehnung zugestimmt. Diese 7 stehen in den Testsätzen jetzt auf `keep: false`.

Feedback: the test sets were generated and reviewed by models. A person checks a
random sample of 15 rows (fixed seed, `scripts/make_review_sheet.py`).

**How:** for each row tick the three checks. If one fails, set `keep: false` for
that id in `tests/rag_evaluation/testset_<collection>.jsonl` and give the reason in
`review_note`. Then fill in the summary at the end and in `REVIEW.md`, and rerun
`scripts/eval_rag.py` if rows were dropped.

- **A – answerable:** the reference context really contains the answer.
- **R – reference correct:** the reference answer is correct and complete enough.
- **Q – realistic:** an insured person could ask this (not „laut dem Text …“).

## legal_knowledge

### legal_knowledge-002 (model-reviewed before)

**Question:** Wer fuehrt die fachliche Aufsicht ueber das Bundeseisenbahnvermoegen?

**Reference answer:** Die fachliche Aufsicht ueber die KVB fuehrt der Präsident des Bundeseisenbahnvermögens.

**Reference context (excerpt):**

> ## Postbeamtenkrankenkasse Die Aufsicht über die Postbeamtenkrankenkasse übt die Bundesanstalt für Post und Telekommunikation Deutsche Bundespost aus. Kontaktdaten: Bundesanstalt für Post und Telekommunikation Deutsche Bundespost Friesdorfer Straße 123 53175 Bonn Telefon 0228 9744-0 Internet: www.banst-pt.de ## Krankenversorgung der Bundesbeamten (KVB) Die allgemeine Aufsicht über die KVB führt das Bundesministerium für Verkehr. Bundesministerium für Verkehr Invalidenstraße 44 10115 Berlin Bürgerservice: 030 18300-3060 Telefax 030 18300-1920 E-Mail: buergerinfo(at)bmv.bund.de Kontaktformular …

- [ ] A answerable  - [ ] R reference correct  - [ ] Q realistic
- Note: Falsche Prämisse: Der Text sagt, der Präsident des Bundeseisenbahnvermögens führt die Aufsicht über die KVB, nicht wer das Bundeseisenbahnvermögen beaufsichtigt. Die Referenz beantwortet eine andere Frage. → keep: false

### legal_knowledge-003 (model-reviewed before)

**Question:** Wer führt die Aufsicht über den Medizinischen Dienst und welche Rolle hat er im System?

**Reference answer:** Der Medizinische Dienst (MD) ist der medizinische Beratungs- und Begutachtungsdienst der gesetzlichen Kranken- und Pflegeversicherung in Deutschland. Er ist regional tätig, und bei jedem MD ist eine unabhängige Ombudsperson bestellt, an die sich Versicherte bei Beschwerden über die Tätigkeit des MD vertraulich wenden können.

**Reference context (excerpt):**

> Die fachliche Aufsicht über die KVB führt der Präsident des Bundeseisenbahnvermögens. Präsident des Bundeseisbahnvermögens Kurt-Georg-Kiesinger-Allee 2 53175 Bonn Telefon: 0228 3077-0 Telefax: 0228 3077-160 Internet: https://bev.bund.de/ ## Aufsichtsbehörden des Medizinischen Dienstes Der Medizinische Dienst (MD) ist der medizinische Beratungs- und Begutachtungsdienst der gesetzlichen Kranken- und Pflegeversicherung in Deutschland. Er ist regional tätig. Ihre Beschwerde richten Sie zunächst direkt an den zuständigen MD Ihres Bundeslandes. Bei jedem MD ist eine unabhängige Ombudsperson …

- [ ] A answerable  - [ ] R reference correct  - [x] Q realistic
- Note: Erster Teil („Wer führt die Aufsicht über den MD?“) steht nicht im Kontext und fehlt in der Referenz; nur die Rolle des MD wird beantwortet. → keep: false

### legal_knowledge-012 (model-reviewed before)

**Question:** Welcher rechtliche Paragraph wird im Zusammenhang mit der Bestandskraft eines Bescheides genannt, wenn kein Widerspruch eingelegt wurde?

**Reference answer:** Die Bestandskraft, bei der ein Bescheid bindend ist weil kein Widerspruch eingelegt wurde, ist in Paragraph 77 SGG geregelt.

**Reference context (excerpt):**

> Manchmal ist die Belehrung unklar formuliert. Zum Beispiel: „Wenden Sie sich in angemessener Zeit an uns.“ Das nennt keine klare Frist und keine Form. Lassen Sie sich in so einem Fall beraten und legen Sie trotzdem so früh wie möglich Widerspruch ein. ## Häufige Begriffe - **Antrag:** Ihr Wunsch an die Kasse, eine Leistung zu bekommen. - **Bewilligung:** Die Kasse gibt Ihnen die Leistung. - **Ablehnung:** Die Kasse gibt Ihnen die Leistung nicht. - **Bekanntgabe:** Der Zeitpunkt, ab dem der Bescheid als bei Ihnen angekommen gilt. - **Bestandskraft:** Der Bescheid ist bindend, weil kein …

- [x] A answerable  - [x] R reference correct  - [x] Q realistic
- Note: In Ordnung (§ 77 SGG). Formulierung „wird genannt“ klingt nach Textbezug, gemeint ist aber „Welcher Paragraf regelt die Bestandskraft?“.

### legal_knowledge-022

**Question:** Wie lauten die genauen Fristen für den Widerspruch gegen eine Entscheidung der Krankenkasse und welche rechtlichen Schritte wie Klagen können eingeleitet werden, falls dieser Widerspruch keinen Erfolg hat?

**Reference answer:** Gegen einen Bescheid der Krankenkasse oder Pflegekasse kann innerhalb eines Monats nach Bekanntgabe des Bescheids Widerspruch eingelegt werden (bei Bekanntgabe im Ausland beträgt die Frist drei Monate). Sollte dieser Widerspruch erfolglos bleiben, besteht die Möglichkeit, Klage vor dem zuständigen Sozialgericht zu erheben.

**Reference context (excerpt):**

> <1-hop> FIKTIVES MERKBLATT – nur für Schulungszwecke # Merkblatt: Widerspruch einlegen Dieses Merkblatt erklärt in einfachen Worten, wie Sie gegen einen Bescheid Ihrer Krankenkasse oder Pflegekasse Widerspruch einlegen. Es ersetzt keine Rechtsberatung. Wenn Sie unsicher sind, lassen Sie sich beraten, zum Beispiel bei einer unabhängigen Beratungsstelle oder einem Sozialverband. ## Was ist ein Widerspruch? Mit einem Bescheid entscheidet Ihre Kasse über einen Antrag. Sie bewilligt zum Beispiel eine Leistung, lehnt sie ab oder bewilligt nur einen Teil. Sind Sie mit der Entscheidung nicht …
> <2-hop> # BMG: Beschwerden über die Kranken- oder Pflegeversicherung # Beschwerden über die Kranken- oder Pflegeversicherung ## Widerspruch gegen eine Entscheidung der Kranken- oder Pflegekasse Die Kranken- und Pflegekassen handeln in eigener Verantwortung. Sollten Sie mit einer Entscheidung Ihrer Kranken- oder Pflegekasse nicht einverstanden sein, können Sie dagegen Widerspruch und bei Erfolglosigkeit des Widerspruchs Klage vor dem zuständigen Sozialgericht erheben. Des Weiteren kann eine Entscheidung der Kranken- bzw. Pflegekasse durch die jeweilige Aufsichtsbehörde überprüft werden. Deren …
> <3-hop> FIKTIVES MERKBLATT – nur für Schulungszwecke # Merkblatt: Fristen im Widerspruchsverfahren Fristen sind im Sozialrecht wichtig. Wer eine Frist verpasst, kann seine Rechte oft nicht mehr durchsetzen. Dieses Merkblatt erklärt, wie die Widerspruchsfrist berechnet wird. Es ersetzt keine Rechtsberatung. Bei Zweifeln rechnen Sie lieber vorsichtig und handeln früh. ## Die Grundregel Gegen einen Bescheid der Krankenkasse oder Pflegekasse können Sie innerhalb eines Monats Widerspruch einlegen. Die Frist beginnt mit der Bekanntgabe des Bescheids (§ 84 Abs. 1 SGG). Wird der Bescheid im Ausland …

- [x] A answerable  - [x] R reference correct  - [x] Q realistic
- Note: In Ordnung: ein Monat, drei Monate bei Bekanntgabe im Ausland, danach Klage beim Sozialgericht – alles im Kontext.

### legal_knowledge-028

**Question:** wenn in der bescheid die rechtsbehelfsbelehrung fehlt oder falsch ist und ich deswegen innerhalb einer jahresfrist den Widerspruch einlegen kann, wie beginnt dann genauer das Vorverfahren nach § 83 SGG laut den regeln?

**Reference answer:** Das Vorverfahren beginnt mit der Erhebung des Widerspruchs. Wenn die Rechtsbehelfsbelehrung in einem Bescheid fehlt oder falsch ist, beginnt die Monatsfrist nicht zu laufen und Sie können in der Regel innerhalb eines Jahres den Widerspruch einlegen.

**Reference context (excerpt):**

> <1-hop> Fehlt im Bescheid die Rechtsbehelfsbelehrung oder ist sie falsch, beginnt die Monatsfrist nicht zu laufen. Dann können Sie in der Regel innerhalb eines Jahres Widerspruch einlegen (§ 66 SGG). Verlassen Sie sich darauf aber nicht. Legen Sie den Widerspruch so früh wie möglich ein. Wird der Widerspruch nicht oder zu spät eingelegt, wird der Bescheid bindend (§ 77 SGG). Dann können Sie die Entscheidung meist nur noch schwer ändern lassen. ## In welcher Form? Sie können den Widerspruch auf drei Wegen einlegen (§ 84 Abs. 1 SGG): - schriftlich, also als unterschriebener Brief, - in …
> <2-hop> ## § 83 Beginn des Vorverfahrens (SGG) Das Vorverfahren beginnt mit der Erhebung des Widerspruchs.

- [x] A answerable  - [x] R reference correct  - [x] Q realistic
- Note: In Ordnung: typische Laienfrage mit Tippfehlern; § 83 und § 66 SGG stehen im Kontext.

### legal_knowledge-029

**Question:** Wer führt die fachliche Aufsicht ueber die KVB und an wen kann ich mich bei Beschwerden ueber die Tätigkeit des Medizinischen Dienstes wenden?

**Reference answer:** Die fachliche Aufsicht ueber die KVB führt der Präsident des Bundeseisenbahnvermögens. Bei Beschwerden ueber die Tätigkeit des Medizinischen Dienstes können Sie sich zunächst direkt an den zuständigen MD Ihres Bundeslandes wenden oder sich an die bei jedem MD bestellte unabhängige Ombudsperson wenden.

**Reference context (excerpt):**

> <1-hop> ## Postbeamtenkrankenkasse Die Aufsicht über die Postbeamtenkrankenkasse übt die Bundesanstalt für Post und Telekommunikation Deutsche Bundespost aus. Kontaktdaten: Bundesanstalt für Post und Telekommunikation Deutsche Bundespost Friesdorfer Straße 123 53175 Bonn Telefon 0228 9744-0 Internet: www.banst-pt.de ## Krankenversorgung der Bundesbeamten (KVB) Die allgemeine Aufsicht über die KVB führt das Bundesministerium für Verkehr. Bundesministerium für Verkehr Invalidenstraße 44 10115 Berlin Bürgerservice: 030 18300-3060 Telefax 030 18300-1920 E-Mail: buergerinfo(at)bmv.bund.de …
> <2-hop> Die fachliche Aufsicht über die KVB führt der Präsident des Bundeseisenbahnvermögens. Präsident des Bundeseisbahnvermögens Kurt-Georg-Kiesinger-Allee 2 53175 Bonn Telefon: 0228 3077-0 Telefax: 0228 3077-160 Internet: https://bev.bund.de/ ## Aufsichtsbehörden des Medizinischen Dienstes Der Medizinische Dienst (MD) ist der medizinische Beratungs- und Begutachtungsdienst der gesetzlichen Kranken- und Pflegeversicherung in Deutschland. Er ist regional tätig. Ihre Beschwerde richten Sie zunächst direkt an den zuständigen MD Ihres Bundeslandes. Bei jedem MD ist eine unabhängige Ombudsperson …

- [x] A answerable  - [x] R reference correct  - [ ] Q realistic
- Note: Inhaltlich korrekt, aber zwei unzusammenhängende Themen (Aufsicht über die KVB + Beschwerde über den MD) – ein Artefakt der Multi-Hop-Generierung, so fragt niemand. → keep: false

### legal_knowledge-031

**Question:** Welche juristischen Schritte können eingeleitet werden, wenn man mit einem Widerspruchsbescheid nicht einverstanden ist, und in welchen Fällen ist das Sozialgericht bei Streitigkeiten mit einem Krankenversicherungsunternehmen zuständig?

**Reference answer:** Wenn Sie mit dem Widerspruchsbescheid nicht einverstanden sind, können Sie Klage beim Sozialgericht erheben, wobei hierfür eine in der Rechtsbehelfsbelehrung genannte Frist gilt. Zudem ist das Sozialgericht bei Streitigkeiten mit einem privaten Krankenversicherungsunternehmen dann zuständig, wenn es sich um eine Angelegenheit der privaten Pflegepflichtversicherung handelt.

**Reference context (excerpt):**

> <1-hop> ## Was passiert danach? Die Kasse prüft den Widerspruch. Hält sie ihn für begründet, hilft sie ihm ab. Sie ändert dann ihre Entscheidung (§ 85 Abs. 1 SGG). Hilft sie nicht ab, entscheidet ein Widerspruchsausschuss. Sie erhalten dann einen Widerspruchsbescheid (§ 85 Abs. 2 SGG). Wird der Bescheid während des Vorverfahrens geändert, wird auch der neue Bescheid Teil des Verfahrens (§ 86 SGG). Sind Sie mit dem Widerspruchsbescheid nicht einverstanden, können Sie Klage beim Sozialgericht erheben. Auch dafür gilt eine Frist. Sie steht in der Rechtsbehelfsbelehrung des Widerspruchsbescheids. …
> <2-hop> Grundsätzlich haben Sie die Möglichkeit, Klage gegen eine Entscheidung Ihres privaten Krankenversicherungsunternehmens bei dem zuständigen Zivilgericht einzulegen. Sofern es sich um eine Angelegenheit der privaten Pflegepflichtversicherung handelt, ist das Sozialgericht zuständig. Stand: 10. Februar 2026

- [x] A answerable  - [x] R reference correct  - [x] Q realistic
- Note: In Ordnung. Zweiter Teil (Sozialgericht bei privater Pflegepflichtversicherung) ist eher speziell, aber eine plausible Frage.

### legal_knowledge-032

**Question:** Wer erlasst den Widerspruchsbescheid und wann braucht man kein Vorverfahren in Angelegenheiten der Bundesagentur für Arbeit?

**Reference answer:** In Angelegenheiten der Bundesagentur für Arbeit (mit Ausnahme der Angelegenheiten nach dem Zweiten Buch Sozialgesetzbuch) erlässt den Widerspruchsbescheid die von dem Vorstand bestimmte Stelle, wenn dem Widerspruch nicht abgeholfen wird. Zudem bedarf es keines Vorverfahrens, wenn der Verwaltungsakt von dem Vorstand der Bundesagentur für Arbeit erlassen worden ist, außer wenn ein Gesetz die Nachprüfung vorschreibt.

**Reference context (excerpt):**

> <1-hop> ## § 85 Abhilfe und Widerspruchsbescheid (SGG) (2) Wird dem Widerspruch nicht abgeholfen, so erläßt den Widerspruchsbescheid 1. die nächsthöhere Behörde oder, wenn diese eine oberste Bundes- oder eine oberste Landesbehörde ist, die Behörde, die den Verwaltungsakt erlassen hat, 2. in Angelegenheiten der Sozialversicherung die von der Vertreterversammlung bestimmte Stelle, 3. in Angelegenheiten der Bundesagentur für Arbeit mit Ausnahme der Angelegenheiten nach dem Zweiten Buch Sozialgesetzbuch die von dem Vorstand bestimmte Stelle, 4. in Angelegenheiten der kommunalen Selbstverwaltung …
> <2-hop> ## § 78 Vorverfahren (SGG) (1) Vor Erhebung der Anfechtungsklage sind Rechtmäßigkeit und Zweckmäßigkeit des Verwaltungsakts in einem Vorverfahren nachzuprüfen. Eines Vorverfahrens bedarf es nicht, wenn 1. ein Gesetz dies für besondere Fälle bestimmt oder 2. der Verwaltungsakt von einer obersten Bundesbehörde, einer obersten Landesbehörde oder von dem Vorstand der Bundesagentur für Arbeit erlassen worden ist, außer wenn ein Gesetz die Nachprüfung vorschreibt, oder 3. ein Land, ein Versicherungsträger oder einer seiner Verbände klagen will.

- [x] A answerable  - [x] R reference correct  - [ ] Q realistic
- Note: Korrekt nach § 85 Abs. 2 und § 78 SGG, aber Bundesagentur für Arbeit gehört nicht zum Thema einer Krankenkassen-App. → keep: false

## care_knowledge

### care_knowledge-006 (model-reviewed before)

**Question:** Wer arbeitet im Pflegestützpunkt unter einem gemeinsamen Dach mit den Pflegekassen zusammen, um Hilfe suchende Betroffene zu beraten?

**Reference answer:** Unter dem gemeinsamen Dach des Pflegestützpunkts stimmen sich unter anderem die Mitarbeiterinnen und Mitarbeiter der Pflege- und Krankenkassen, der Altenhilfe und der Sozialhilfeträger untereinander ab, um Hilfe suchenden Betroffenen die infrage kommenden Sozialleistungen zu erläutern und mit Rat zur Seite zu stehen.

**Reference context (excerpt):**

> ## Beratung im Pflegestützpunkt In einem Pflegestützpunkt werden die Beratung und die Vernetzung aller pflegerischen, medizinischen und sozialen Leistungen gebündelt. Der Pflegestützpunkt bildet das gemeinsame Dach, unter dem sich die Mitarbeiterinnen und Mitarbeiter der Pflege- und Krankenkassen, der Altenhilfe und der Sozialhilfeträger untereinander abstimmen und Hilfe suchenden Betroffenen die infrage kommenden Sozialleistungen erläutern und mit Rat zur Seite stehen. Anspruchsberechtigte können die Pflegeberatung auch in einem Pflegestützpunkt wahrnehmen. Die Pflegekassen erteilen Auskunft …

- [x] A answerable  - [x] R reference correct  - [x] Q realistic
- Note: In Ordnung.

### care_knowledge-011 (model-reviewed before)

**Question:** Tages- oder Nachtpflege Leistungen

**Reference answer:** Die teilstationäre Tages- oder Nachtpflege wird als die zeitweise Betreuung im Tagesverlauf in einer Pflegeeinrichtung bezeichnet.

**Reference context (excerpt):**

> ### Leistungen und Rechte für Pflegepersonen Die Pflegeversicherung bietet verschiedene Hilfen und Leistungen an. ### Vorübergehende vollstationäre Kurzzeitpflege Viele Pflegebedürftige sind nur für eine begrenzte Zeit auf vollstationäre Pflege angewiesen. ### Teilstationäre Tages- oder Nachtpflege Als teilstationäre Versorgung wird die zeitweise Betreuung im Tagesverlauf in einer Pflegeeinrichtung bezeichnet. ## Publikationen zum Bestellen und Herunterladen Mehr Informationen zu den Leistungen der Pflegeversicherung finden Sie auch in unseren Broschüren, die Sie kostenlos bestellen und …

- [x] A answerable  - [x] R reference correct  - [x] Q realistic
- Note: Stichwortartige Eingabe, wie sie im Chat vorkommt. Referenz ist dünn (nur die Definition), entspricht aber dem Kontext.

### care_knowledge-018

**Question:** Wer hat Anspruch auf kostenlose Pflegeberatung durch die Pflegeversicherung?

**Reference answer:** Einen gesetzlichen Anspruch auf Pflegeberatung haben Versicherte, die Leistungen der Pflegeversicherung erhalten, sowie Versicherte, die bereits einen Antrag auf Leistungen gestellt haben und bei denen ein Hilfe- und Beratungsbedarf erkennbar ist. Der Anspruch besteht ebenfalls, wenn sich Versicherte an die Pflegekassen wenden, um die Pflegebedürftigkeit feststellen zu lassen. Zudem haben pflegende Angehörige und weitere Personen wie ehrenamtliche Pflegepersonen einen eigenständigen Anspruch, sofern die entsprechende Zustimmung vorliegt. Die Beratung selbst ist freiwillig und kostenlos.

**Reference context (excerpt):**

> <1-hop> Die Beratung ist freiwillig und kostenlos. ## Was passiert in der Pflegeberatung? Eine Pflegeberaterin oder ein Pflegeberater begleitet Sie persönlich. Die Beratung umfasst unter anderem: 1. den Hilfebedarf zu erfassen und zu besprechen, 2. einen individuellen Versorgungsplan zu erstellen, 3. passende Leistungen und Angebote zu finden, zum Beispiel einen Pflegedienst, eine Tagespflege oder Hilfsmittel, 4. bei Anträgen zu unterstützen, 5. den Versorgungsplan regelmäßig zu überprüfen und anzupassen. Die Beratung schaut auf die ganze Situation: Gesundheit, Wohnung, Familie und Ihre …
> <2-hop> Versicherte, die Leistungen der Pflegeversicherung erhalten, haben gegenüber der Pflegekasse oder dem privaten Versicherungsunternehmen, das für sie die private Pflege-Pflichtversicherung durchführt, einen gesetzlichen Anspruch auf Pflegeberatung. Gleiches gilt für Versicherte, die zwar noch keine Leistungen erhalten, aber einen Antrag auf Leistungen gestellt haben und bei denen erkennbar ein Hilfe- und Beratungsbedarf besteht. Der Anspruch besteht auch, wenn sich Versicherte mit ihrem Pflegebedarf an die Pflegekassen wenden, um die Pflegebedürftigkeit durch eine Begutachtung …

- [x] A answerable  - [x] R reference correct  - [x] Q realistic
- Note: In Ordnung. Kontext ist bei „Zustimmung der …“ abgeschnitten; die Referenz übernimmt das sinngemäß.

### care_knowledge-022

**Question:** Sag mal, wenn ich wissen will ob die Pflegeversicherung die hälftige Kosten für ambulant versorgte Pflegebedürftige übernimmt, wer macht dann eigentlich diese Prüfung für die Pflegekassen und wie hängt das zusammen?

**Reference answer:** Die Pflegekassen beauftragen den Medizinischen Dienst oder andere unabhängige Gutachterinnen und Gutachter mit Prüfungen. Zum einen beauftragen sie diese mit der Prüfung, ob die Voraussetzungen der Pflegebedürftigkeit erfüllt sind und welcher Pflegegrad vorliegt. Zum anderen können die Pflegekassen den Medizinischen Dienst oder andere unabhängige Gutachterinnen und Gutachter auch damit beauftragen zu prüfen, für welchen Zeitanteil die Pflegeversicherung bei bestimmten ambulant versorgten Pflegebedürftigen (die einen besonders hohen Bedarf an behandlungspflegerischen Leistungen haben und entsprechende Leistungen der häuslichen Pflegehilfe sowie der häuslichen Krankenpflege oder außerklinischen Intensivpflege beziehen) die hälftigen Kosten zu tragen hat.

**Reference context (excerpt):**

> <1-hop> ## § 18 Beauftragung der Begutachtung (SGB XI) (1) Die Pflegekassen beauftragen den Medizinischen Dienst oder andere unabhängige Gutachterinnen und Gutachter mit der Prüfung, ob bei der zu begutachtenden Person die Voraussetzungen der Pflegebedürftigkeit erfüllt sind und welcher Pflegegrad vorliegt. Sie übermitteln die Aufträge zur Feststellung von Pflegebedürftigkeit an den Medizinischen Dienst oder an die von ihnen beauftragten Gutachterinnen und Gutachter. Die Übermittlung eines Auftrags hat innerhalb von drei Arbeitstagen ab Eingang des Antrags auf Pflegeleistungen nach § 33 …
> <2-hop> ## § 18 Beauftragung der Begutachtung (SGB XI) (2) Die Pflegekassen können den Medizinischen Dienst oder andere unabhängige Gutachterinnen und Gutachter mit der Prüfung beauftragen, für welchen Zeitanteil die Pflegeversicherung bei ambulant versorgten Pflegebedürftigen, die einen besonders hohen Bedarf an behandlungspflegerischen Leistungen haben und die Leistungen der häuslichen Pflegehilfe nach § 36 und der häuslichen Krankenpflege nach § 37 Absatz 2 des Fünften Buches beziehen oder die Leistungen der häuslichen Pflegehilfe nach § 36 und der außerklinischen Intensivpflege nach § 37c …

- [x] A answerable  - [x] R reference correct  - [x] Q realistic
- Note: Korrekt nach § 18 Abs. 1 und 2 SGB XI. Frage ist umständlich, aber als Laienfrage denkbar.

### care_knowledge-025

**Question:** Was für eine frist muss der Spitzenverband Bund der Pflegekassen beachten für die vorlage von bericht nach § 15 und wie bestimmt dieser verband das verfahren für die empfehlung von pflegehilfsmittel durch pflegefachpersonen?

**Reference answer:** Der Spitzenverband Bund der Pflegekassen muss dem Bundesministerium für Gesundheit bis zum 30. Juni 2026 einen Bericht auf unabhängiger wissenschaftlicher Grundlage vorlegen. Zudem bestimmt dieser Verband in den Festlegungen seiner Richtlinien gemäß § 17a, in welchen Fällen und für welche Pflegehilfsmittel und Hilfsmittel die Notwendigkeit oder Erforderlichkeit der Versorgung vermutet wird sowie das Nähere zum Verfahren der Empfehlung durch die Pflegefachperson bei der Antragstellung.

**Reference context (excerpt):**

> <1-hop> ## § 15 Ermittlung des Grades der Pflegebedürftigkeit, Begutachtungsinstrument (SGB XI) (8) Der Spitzenverband Bund der Pflegekassen legt dem Bundesministerium für Gesundheit bis zum 30. Juni 2026 unter Beteiligung des Verbandes der privaten Krankenversicherung e. V. und des Medizinischen Dienstes Bund einen Bericht vor. Der Bericht ist auf unabhängiger wissenschaftlicher Grundlage zu erstellen und hat Folgendes zu umfassen: 1. die Darstellung der Erfahrungen der Pflegekassen und der Medizinischen Dienste mit dem Begutachtungsinstrument nach den Absätzen 1 bis 7, einschließlich der …
> <2-hop> ## § 40 Pflegehilfsmittel und wohnumfeldverbessernde Maßnahmen (SGB XI) (6) Pflegefachpersonen können im Rahmen ihrer Leistungserbringung nach § 36, nach den §§ 37 und 37c des Fünften Buches sowie im Rahmen der Beratungseinsätze nach § 37 Absatz 3 konkrete Empfehlungen zur Hilfsmittel- und Pflegehilfsmittelversorgung abgeben. Wird ein Pflegehilfsmittel oder ein Hilfsmittel, das den Zielen von Absatz 1 Satz 1 dient, von einer Pflegefachperson bei der Antragstellung empfohlen, werden unter den in den Richtlinien nach § 17a festgelegten Voraussetzungen die Notwendigkeit der Versorgung …

- [x] A answerable  - [x] R reference correct  - [ ] Q realistic
- Note: Korrekt, aber Verwaltungsdetail (Berichtsfrist des Spitzenverbands, Richtlinien nach § 17a) – keine Frage einer versicherten Person. → keep: false

### care_knowledge-026

**Question:** Welche konkreten Paragraphen des Fünften Buches finden im Zusammenhang mit den Bestimmungen für die Unterlagenweiterleitung der Pflegekassen sowie für die vollständige oder teilweise Befreiung von Zuzahlungen für Pflegehilfsmittel Anwendung?

**Reference answer:** Für die Pflegekassen und die Krankenkassen gilt im Rahmen der Weiterleitung von Unterlagen § 276 Absatz 1 Satz 2 und 3 des Fünften Buches entsprechend. Zudem kann die Pflegekasse zur Vermeidung von Härten Versicherte in entsprechender Anwendung des § 62 Absatz 1 Satz 1, 2 und 6 sowie Absatz 2 und 3 des Fünften Buches ganz oder teilweise von der Zuzahlung zu Pflegehilfsmitteln befreien, und Versicherte sind bei Erreichen der Belastungsgrenze nach § 62 des Fünften Buches von Zuzahlungen befreit.

**Reference context (excerpt):**

> <1-hop> ## § 18 Beauftragung der Begutachtung (SGB XI) (4) Die Pflegekassen und die Krankenkassen sowie die Leistungserbringer sind verpflichtet, dem Medizinischen Dienst oder den von der Pflegekasse beauftragten Gutachterinnen und Gutachtern die für die Begutachtung erforderlichen Unterlagen vorzulegen und Auskünfte zu erteilen, soweit diese jeweils für die Begutachtung erforderlich sind. Die Pflegekassen haben die Unterlagen in gesicherter elektronischer Form weiterzuleiten; eine davon abweichende Form der Weiterleitung der Unterlagen ist bis einschließlich 30. November 2023 zulässig. Für …
> <2-hop> ## § 40 Pflegehilfsmittel und wohnumfeldverbessernde Maßnahmen (SGB XI) (3) Die Pflegekassen sollen technische Pflegehilfsmittel in allen geeigneten Fällen vorrangig leihweise überlassen. Sie können die Bewilligung davon abhängig machen, daß die Pflegebedürftigen sich das Pflegehilfsmittel anpassen oder sich selbst oder die Pflegeperson in seinem Gebrauch ausbilden lassen. Der Anspruch umfaßt auch die notwendige Änderung, Instandsetzung und Ersatzbeschaffung von Pflegehilfsmitteln sowie die Ausbildung in ihrem Gebrauch. Versicherte, die das 18. Lebensjahr vollendet haben, haben zu den …

- [x] A answerable  - [x] R reference correct  - [ ] Q realistic
- Note: „Welche konkreten Paragraphen des Fünften Buches …“ fragt niemand; reine Fundstellenfrage. → keep: false

### care_knowledge-032

**Question:** wer macht eigentlich die empfehlungen fuer anzahl und qualifikation von pflegeberatern beim Spitzenverband Bund der Pflegekassen?

**Reference answer:** Der Spitzenverband Bund der Pflegekassen gibt unter Beteiligung der in § 17 Absatz 1a Satz 2 genannten Parteien Empfehlungen zur erforderlichen Anzahl, Qualifikation und Fortbildung von Pflegeberatern und Pflegeberatern ab.

**Reference context (excerpt):**

> <1-hop> ## § 7a Pflegeberatung (SGB XI) (3) Die Anzahl von Pflegeberatern und Pflegeberaterinnen ist so zu bemessen, dass die Aufgaben nach Absatz 1 im Interesse der Hilfesuchenden zeitnah und umfassend wahrgenommen werden können. Die Pflegekassen setzen für die persönliche Beratung und Betreuung durch Pflegeberater und Pflegeberaterinnen entsprechend qualifiziertes Personal ein, insbesondere Pflegefachpersonen, Sozialversicherungsfachangestellte oder Sozialarbeiter mit der jeweils erforderlichen Zusatzqualifikation. Der Spitzenverband Bund der Pflegekassen gibt unter Beteiligung der in § 17 …

- [x] A answerable  - [x] R reference correct  - [ ] Q realistic
- Note: Verwaltungsfrage (Empfehlungen zu Anzahl und Qualifikation der Pflegeberater). Referenz hat zudem einen Tippfehler („Pflegeberatern und Pflegeberatern“). → keep: false

## Summary

| Reviewer | Date | Rows checked | Rows dropped | Ids dropped |
|---|---|---|---|---|
| Claude (Vorschlag) + Projektinhaber (Bestätigung der 7 Ablehnungen) | 2026-12-18 | 15 | 7 (4 legal, 3 care) | legal_knowledge-002, -003, -029, -032; care_knowledge-025, -026, -032 |
