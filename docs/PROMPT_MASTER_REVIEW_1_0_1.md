# Master-Prompt: GaleriQ 1.0.1 – vom Stand 01.12.2026 bis „Warten auf Prüfung“

Alles unterhalb der Linie in die Session auf dem eigenen **Windows-PC** einfügen (Zugriff auf Repo, GitHub Actions,
App Store Connect, AdMob im Browser). Kein Mac, kein Xcode, kein Simulator: iPad- und iPhone-Tests laufen in
GitHub Actions (macOS-Runner), den Test auf dem echten iPhone macht der Nutzer selbst über TestFlight.

---

Du bringst die iPhone-App **GaleriQ** Version **1.0.1** vom heutigen Stand fehlerfrei zurück in die App-Prüfung.
Apple hat am 01.12.2026 zwei Punkte beanstandet. Beide sind im Code und in den Store-Texten behoben, CI ist grün.
Deine Aufgabe ist alles, was jetzt noch fehlt: prüfen, testen, Build hochladen, App Store Connect und AdMob
vollständig in Ordnung bringen und die Einreichung vorbereiten. **Nichts auslassen, nichts raten.**
Antworte auf Deutsch, kurz, Prüfstatus immer **PASS / FAIL / NOT RUN / BLOCKED**.

## 0. Harte Regeln (gelten für jeden Schritt)

1. **Einreichen erst, wenn der Nutzer ausdrücklich „einreichen“ schreibt.** Vorher stoppst du an Schritt 8 mit
   einer Zusammenfassung. Nicht veröffentlichen, keine Freigabe auslösen.
2. Keine externe TestFlight-Verteilung (nur interne Tester). Keine Secrets, Schlüssel, AdMob-IDs oder Passwörter
   in den Chat, ins Repo oder in Logs schreiben.
3. Git: nur Branch `claude/galeriq-localization-1-0-1-bgpw9u` im Repo `mrdevn4ever-sys/photomaid`. Kein Merge nach
   main, kein PR, keine Änderungen an anderen Branches (insbesondere nicht am 1.1.0-Arbeitsstand), kein Force-Push.
4. **Store-Screenshots und Vorschauvideos für 1.0.1 nicht ändern** (Nutzerentscheidung 01.12.2026, „A“: 1.0.1 mit den
   bisherigen Bildern einreichen; neue Bilder nach Konzept A erst mit der nächsten Version, Abschnitt 11). Nur prüfen
   und Funde melden.
5. **Preise und den In-App-Kauf „GaleriQ Pro“ nicht ändern.** Er ist genehmigt; jede Text-Änderung würde ihn erneut
   in die Prüfung schicken (Verbesserungen sind für 1.1.0 vorgemerkt).
6. Projektregeln in `CLAUDE.md` sind verbindlich (sichtbarer Name nur „GaleriQ“, interne Namen „PhotoMaid“ nie
   umbenennen, keine erfundenen Zahlen, keine automatische Löschung, Werbung nur in Free).
7. Jede Änderung in App Store Connect oder AdMob: vorher/nachher notieren. Bei Unklarheit den Nutzer fragen statt
   etwas anzunehmen. Datenschutz- und Altersfragen nur wahrheitsgemäß beantworten.

## 1. Fakten (Stand 01.12.2026)

| | |
|---|---|
| App | GaleriQ: Photo Cleaner & Vault · App-ID 6821165617 · Bundle-ID `com.mrdevn4ever.photomaid` |
| Plattform | nur iPhone (`TARGETED_DEVICE_FAMILY 1`), iOS 26+; Apple prüft trotzdem auf dem **iPad** (Kompatibilitätsmodus) |
| Sprachen | 50 Store-Locales, 45 App-Sprachen; Hauptsprache in App Store Connect `de-DE` |
| In-App-Kauf | `com.mrdevn4ever.photomaid.pro`, „GaleriQ Pro“, nicht verbrauchbar, **genehmigt** (16 Lokalisierungen) |
| SDKs | Google Mobile Ads 13.9.0, Google UMP 3.1.0, StoreKit 2. Kein eigener Server, keine Analytics |
| Verschlüsselung | Tresor mit CryptoKit (AES-GCM); `ITSAppUsesNonExemptEncryption = false` (nur Apple-OS-Krypto) |
| Ablauf Erststart | 5 Einführungsseiten → Knopf „Weiter“ → iOS-Fotodialog → (Free) Googles Einwilligungsformular, wo nötig (EWR/UK/CH) → iOS-Tracking-Abfrage (ATT) → Werbung (Start-Werbung ab dem 4. Kaltstart, Werbekarte nach je 50 Entscheidungen, freiwillige Belohnungsvideos) |
| Eingereicht | 1.0.1 (32) am 30.11.2026 |
| Apple-Nachricht | 01.12.2026, Submission-ID `18d89d7d-dfa0-4e46-848b-12c47d116b44`, geprüft auf iPad Air 11" (M3), Version 1.0.1 (32) |
| Beanstandung 1 | **5.1.1(iv)**: Eigener Hinweis vor der Fotoabfrage mit Knopf „Allow access“, gewünscht „Continue“/„Next“ |
| Beanstandung 2 | **2.3.7**: Untertitel mit Preisbezug („free“) |
| Apple-Angebot | „Bug Fix Submissions“: Behebung wäre auch im nächsten Update erlaubt. **Nutzerentscheidung: jetzt alles beheben.** |
| Korrektur | Commits `a695125` (Knöpfe, Untertitel, Prüfer-Hinweis) und `24b0e3f` (Mediathek ohne Zugriff). Aktueller Stand `11c2451`: **CI-Run 46699511183 grün** (iOS-Build + Unit-Tests, Core-Tests, Textprüfungen) |
| Prüfer-Test | UI-Test `PhotoMaidUITests/ReviewPermissionTests.swift`, startbar über `ci.yml` mit `review_check = true`. **Run 46699574231 auf `11c2451`: alle drei grün** – iPad Air 11" M3 Englisch und Deutsch (App im iPhone-Modus wie bei Apple), iPhone 17 Englisch. Geprüft: Einführung „Next/Weiter“ → iOS-Fotodialog → Googles Hinweis → Tracking-Abfrage → Heute/Mediathek ohne Zugriff → „iOS-Einstellungen öffnen“ öffnet die Einstellungen → Zugriff zurückgesetzt → „Continue/Fortfahren“ → voller Zugriff; kein App-Knopf mit „Allow/Erlauben“. Artefakte `review-check-<gerät>` (Screenshots, Befunde, Video) |
| Arbeitsplatz | Windows-PC: kein Xcode/Simulator. Alles, was macOS braucht, über GitHub Actions; echtes iPhone = Nutzer mit TestFlight |

**Was `a695125` geändert hat:**
- Knöpfe vor Systemabfragen neutral: letzte Einführungsseite „Weiter“ (`onb_next`); Heute-Karte, leere Mediathek,
  Foto Blocks und Mitteilungskarte unter „Später“ „Fortfahren“ (`vault2_continue`). Erklärtext neutral
  (`onb_access_text`) statt „Erlaube GaleriQ den Zugriff …“. Bei abgelehntem Zugriff öffnen Mediathek und
  Foto Blocks jetzt die iOS-Einstellungen (vorher ein wirkungsloser Knopf).
  Dateien: `PhotoMaid/Features/{Onboarding/OnboardingFlow,Today/TodayView,Library/LibraryView,Blocks/PhotoBlocksView,Later/LaterView}.swift`
- Untertitel: en-GB „Swipe away photo clutter“, en-CA „Swipe to tidy your camera roll“,
  ru „Свайп — и в галерее порядок“, uk „Свайп — і в галереї порядок“
  (Quellen `scripts/store/texts_extra_a.py`, `scripts/store/metadata_texts.py`, erzeugt nach `app-store/metadata/`).
- Prüfer-Hinweis `docs/APP_REVIEW_NOTES.md` (3.963 von 4.000 Zeichen): Verarbeitung auf dem Gerät und
  AdMob-Datenerhebung klar getrennt, neutrale Knöpfe erwähnt.
- Bereits geprüft: Name, Untertitel, Schlüsselwörter und Werbetext aller 50 Locales enthalten keine Preis- oder
  Gratis-Wörter. In der Beschreibung sind Preisangaben laut Apple erlaubt.
- Commit `5980d7a` ff.: Prüfer-Test für iPad/iPhone in der CI (Abschnitt 4).
- Commit `24b0e3f`: Mediathek ohne Zugriff zeigt nur Titel + „iOS-Einstellungen öffnen“ (der Satz „Erlaube den
  Zugriff in den iOS-Einstellungen …“ wurde dort von VoiceOver als Teil eines Knopfs vorgelesen). Auf „Heute“ bleibt er
  als normaler Hinweistext nach einer Ablehnung (von Apple empfohlen: informieren und zu den Einstellungen verlinken).

## 2. Bestandsaufnahme (nur lesen)

1. `git fetch` und Branch auschecken; `HEAD` muss `a695125` oder neuer sein. `git show a695125` lesen.
   `CLAUDE.md`, `docs/APP_REVIEW_NOTES.md`, `docs/RELEASE_CHECKLIST.md`, `docs/RELEASE_BLOCKERS.md`, `docs/PRIVACY_DATA_MAP.md` lesen.
2. App Store Connect › GaleriQ › iOS-App 1.0.1: **Status** notieren und die Nachricht im App-Review-Bereich ansehen.
   - „Abgelehnt“/„Rejected“ → weiter.
   - „Warten auf Prüfung“ oder „In Prüfung“ → **stopp, Nutzer fragen** (Build-Tausch ginge nur über „Aus Prüfung entfernen“).
3. TestFlight: vorhandene Builds notieren (1.0.1: 31, 32; 1.1.0: 33–35 aus einem anderen Arbeitsstand – nicht anfassen).
4. Business › Vereinbarungen: **Vereinbarung für kostenpflichtige Apps aktiv**, Steuer- und Bankdaten vollständig.
   Ohne diese Vereinbarung schlägt der Kauf in der Prüfung fehl → Ablehnung nach 2.1. Falls nicht aktiv: BLOCKED, Nutzer informieren.

## 3. Code und Texte prüfen

1. **Alle Berechtigungen** im Code suchen: `requestAccess`, `requestAuthorization`, `requestTrackingAuthorization`,
   `AVCaptureDevice.requestAccess`, `requestRecordPermission`, `AVAudioApplication`, `LAContext`/`evaluatePolicy`,
   `VNDocumentCameraViewController`, `PHPhotoLibrary`. Für jede Stelle: Welcher Knopf/Text steht **unmittelbar davor**?
   - Nicht erlaubt: Knöpfe wie „Zugriff erlauben“, „Allow …“, „Enable access“, „Grant …“, „… erlauben/aktivieren“
     direkt vor einer Systemabfrage – in **allen 45 Sprachen** (Werte in `PhotoMaid/Resources/Localizable.xcstrings` prüfen).
   - Erlaubt: „Weiter“/„Fortfahren“/„Continue“/„Next“, Funktionsnamen („Dokument scannen“, „Face ID verwenden“),
     „iOS-Einstellungen öffnen“ bei bereits abgelehntem Zugriff.
   - Funde: Liste `Datei:Zeile · Knopf · Sprache · Vorschlag`, korrigieren (vorhandene Texte wiederverwenden, sonst neue
     Kennung in allen 45 Sprachen), committen, CI neu.
2. **Zweckbeschreibungen** in `PhotoMaid/Resources/InfoPlist.xcstrings` (Fotos, Fotos hinzufügen, Kamera, Mikrofon,
   Face ID, Tracking): in allen 45 Sprachen vorhanden, erklären den Zweck, drängen nicht („Bitte erlauben …“ wäre falsch).
3. Prüfungen: Die normale CI (`ci.yml` ohne Optionen) führt alles aus – Texte aller 45 App-Sprachen und
   50 Store-Locales, Fastfile-Syntax, iOS-Build mit Unit-Tests, Core-Tests unter Linux. Nach **jedem** neuen Commit
   neu starten und grün abwarten. Unter Windows lokal nur, falls Python installiert ist:
   `py scripts/store/metadata_texts.py --check` (kein Swift, kein Xcode nötig).
4. **Preiswörter** erneut in allen 50 Locales prüfen: `name`, `subtitle`, `keywords`, `promotional_text`.
   Suche mindestens nach: free, gratis, kostenlos, gratuit, gratuito, grátis, бесплатно, безкоштовно, 無料, 免费, 免費,
   무료, مجاني, חינם, मुफ़्त, ücretsiz, darmowy, zdarma, zadarmo, ingyenes, ilmainen, besplatno, brezplačno, δωρεάν,
   miễn phí, ฟรี, percuma, Rabatt, discount, sale, %, €, $.
   Verben für „Speicher freimachen“ (libérer, liberar, frigøre, uvolnit …) sind kein Preisbezug und waren in 1.0
   bereits genehmigt; nur Wörter im Sinn von „kostenlos/gratis“ und das englische „free“ in jeder Form („free up“,
   „freely“, „ad-free“) entfernen.
5. **Screenshots und Vorschauvideos** aller Locales in App Store Connect ansehen (nicht ändern): Steht irgendwo „Free“,
   „Gratis“, „Kostenlos“, ein Preis oder „-50 %“? Ist UI mit „Zugriff erlauben“ sichtbar? → als Fund melden, Nutzer
   entscheidet. Bereits bekannt und kein Prüfgrund: Der deutsche Eintrag zeigt teils englische App-Screens.

## 4. Test wie bei Apple – in GitHub Actions (kein Mac nötig)

1. **Prüfer-Ablauf:** GitHub › Actions › „CI“ › „Run workflow“ auf dem Branch, **`review_check = true`**,
   `sim_runtime = latest`, sonst nichts ändern (oder `gh workflow run ci.yml --ref claude/galeriq-localization-1-0-1-bgpw9u -f review_check=true -f sim_runtime=latest`).
   Drei Jobs: **iPad Air 11" (M3) Englisch**, iPhone 17 Englisch, iPad Air 11" (M3) Deutsch. **Ein grüner Lauf liegt
   schon vor (Run 46699574231, Stand `11c2451`)** – zuerst dessen Artefakte auswerten; neu starten nur nach neuen
   Commits an der App. Meldet GitHub „The job
   was not acquired by Runner … even after multiple attempts“, ist das ein Kapazitätsengpass bei GitHub (kostet keine
   Minuten) – später erneut starten. Der Test ist neu: Scheitert er an der Bedienung statt an der App (z. B. ein
   Systemdialog mit anderem Text), Test in `PhotoMaidUITests/ReviewPermissionTests.swift` anpassen, nicht die App.
   Befunde und Bildschirm-Strukturen stehen zusätzlich im Log des Schritts „Ablauf des Prüfers“ (Gruppen „Befunde“,
   „review_NN_…“).
2. Je Job prüfen (Zusammenfassung des Laufs + Artefakt `review-check-<gerät>` herunterladen):
   - Ergebnis PASS, `screenshots/review-findings.txt` ohne „FAIL“.
   - Screenshots in dieser Reihenfolge: Einführung 1–5 (letzter Knopf „Next“/„Weiter“) → iOS-Fotodialog →
     ggf. Googles Mitteilung → iOS-Tracking-Abfrage → Heute „No access …/Kein Zugriff …“ mit „Change access/Zugriff ändern“
     → Mediathek mit „Open iOS Settings/iOS-Einstellungen öffnen“ → iOS-Einstellungen offen → nach Zurücksetzen:
     Heute und Mediathek mit „Continue/Fortfahren“ → iOS-Fotodialog → Heute mit vollem Zugriff.
   - Auf keinem Screenshot ein Knopf mit „Allow/Erlauben“ in der App (die Knöpfe im iOS-Systemdialog selbst sind richtig).
   - Zeile `INFO Google message before ATT`: Text von Googles Mitteilung vor der Tracking-Abfrage. Die Debug-Builds
     zeigen Googles Beispielmitteilung (Test-IDs); die echte kommt aus deinem AdMob-Konto → Abschnitt 7.4.
   - Video `review-flow-<gerät>.mp4` ansehen; das englische iPad-Video ist der Anhang für die Prüfer (Abschnitt 6.3).
3. FAIL → Ursache im Code beheben (vorhandene Texte wiederverwenden, sonst neue Kennung in allen 45 Sprachen), committen,
   normale CI + `review_check` neu, bis beides grün ist.
4. Optional, wenn Zeit ist (ca. 1–2 h Runner-Zeit): `ci.yml` mit `ui_tests = true`, `ui_phase = start` (Einführung,
   Einwilligung, Start-Werbung erst beim 4. Kaltstart) – Ergebnis wie oben auswerten.

## 5. Neuen Build hochladen (interner TestFlight)

1. GitHub Actions › „TestFlight“ (`.github/workflows/testflight.yml`) auf dem Branch starten:
   `task = testflight`, `run_tests = true`, **`allow_test_ads = false`** (Pflicht: echte AdMob-IDs aus den Secrets
   `PM_ADMOB_*`), `confirm_upload = UPLOAD`,
   `changelog = "1.0.1: neutrale Knöpfe vor Berechtigungsabfragen (App Review 5.1.1(iv))"`.
2. Die Build-Nummer vergibt Fastlane automatisch (letzte TestFlight-Nummer + 1; wegen der 1.1.0-Builds
   voraussichtlich 36). Jede Nummer > 32 mit Version **1.0.1** ist richtig. Version im Log prüfen.
3. Im Log prüfen: Unit-Tests PASS, Texte-Prüfung PASS, keine Google-Test-ID (`ca-app-pub-3940256099942544…`) im
   Release-Build, Upload PASS. Werte von IDs nicht ausgeben.
4. App Store Connect › TestFlight: Build „Bereit zum Testen“, Exportkonformität automatisch beantwortet. Nur interne Gruppe.
5. **Test auf dem echten iPhone macht der Nutzer selbst** (du hast kein Gerät). Der Build hat echte AdMob-IDs:
   **keine Anzeige anklicken** (AdMob-Richtlinie); wenn möglich das iPhone vorher in AdMob › Einstellungen ›
   Testgeräte eintragen. Dem Nutzer diese Checkliste schicken und auf seine Antworten warten (je Punkt OK/nicht OK,
   bei „nicht OK“ ein Screenshot):
   1. GaleriQ löschen, aus TestFlight neu installieren und öffnen.
   2. Einführung bis zur letzten Seite: Steht unten „Weiter“ (nicht „Zugriff erlauben“)? Antippen → kommt sofort der
      iOS-Fotodialog? „Nicht erlauben“ wählen.
   3. Kommt danach die iOS-Frage zum Tracking (ggf. vorher Googles Einwilligungsfenster)? Steht davor ein eigener
      GaleriQ-Hinweis? (Soll: nein.) Beliebig antworten.
   4. Heute: „Kein Zugriff auf deine Fotos und Videos“ + „Zugriff ändern“? Fotos-Tab: „iOS-Einstellungen öffnen“
      öffnet die Einstellungen? Dort Fotos → „Voller Zugriff“, zurück zur App: Fotos sind da?
   5. Aufräumen: hoch = Behalten, links = Papierkorb, rechts = Später (Pille „In 2 Tagen wieder · Ändern“), runter = zurück.
   6. Später-Liste: Karte „Erinnern, wenn es wieder dran ist?“ mit „Fortfahren“ → iOS-Mitteilungsdialog?
   7. Papierkorb → Entfernen → kommt der **iOS**-Löschdialog? Abbrechen ist ok.
   8. Einstellungen › GaleriQ Pro: Preis sichtbar, Kauf (in TestFlight kostenlos, Sandbox) klappt, Werbung weg;
      „Käufe wiederherstellen“ klappt.
   9. App viermal ganz schließen und neu öffnen: Start-Werbung frühestens beim 4. Mal (nicht anklicken).

## 6. App Store Connect vollständig

1. **Store-Texte hochladen:** Workflow „TestFlight“ mit `task = store-texts`, `confirm_upload = TEXTE`.
   Im Log muss „App-Store-Readback PASS: Version 1.0.1, 50 Locales, alle Felder identisch“ stehen.
   Danach in App Store Connect sichtprüfen: Untertitel en-GB, en-CA, ru, uk wie in Abschnitt 1.
2. **Version 1.0.1:**
   - Build 32 entfernen, **neuen Build** auswählen.
   - „Neuerungen“ in allen 50 Locales vorhanden; Copyright gesetzt.
   - Veröffentlichung: **„Diese Version manuell veröffentlichen“** (der Nutzer gibt selbst frei); keine phasenweise
     Veröffentlichung ohne Rückfrage.
3. **App-Prüfungsinformationen:**
   - Kontakt vollständig (Vorname, Nachname, Telefon mit Ländervorwahl, E-Mail), „Anmeldung erforderlich“ aus.
   - Notizen = Text zwischen den Linien in `docs/APP_REVIEW_NOTES.md` (wird mit den Store-Texten hochgeladen,
     sofern der Kontakt vollständig ist; sonst von Hand einfügen und vergleichen).
   - Anhang: das Video **`review-flow-ipad-air-m3-en.mp4`** aus dem `review_check`-Lauf (iPad Air 11" M3, Englisch:
     Einführung → „Next“ → iOS-Fotodialog; Heute/Mediathek mit „Continue“), damit der Prüfer die Korrektur sofort sieht.
     Vorher ansehen; nur hochladen, wenn es ausschließlich Testinhalte zeigt.
4. **Altersfreigabe:** Falls App Store Connect den neuen Fragebogen zeigt (Pflicht spätestens 15.01.2027), wahrheitsgemäß
   beantworten: keine nutzergenerierten Inhalte, kein Chat, kein offenes Web, kein Glücksspiel, keine medizinischen
   Inhalte; Werbung vorhanden (Free). Bei Unsicherheit Nutzer fragen. Ergebnis soll 4+ bleiben.
5. **App-Datenschutz (Datenschutzangaben):** mit Googles aktueller AdMob-Offenlegung
   (developers.google.com/admob/ios/privacy/data-disclosure), dem App-Manifest `PhotoMaid/Resources/PrivacyInfo.xcprivacy`
   und den Manifesten der Google-SDKs vergleichen. Erwartung: Tracking ja (Gerätekennung, nur Free nach ATT),
   Datenarten wie bei Google angegeben (u. a. ungefährer Standort aus der IP, Produktinteraktion, Werbedaten,
   Diagnose), dazu Kaufhistorie laut App-Manifest. **Nie „Keine Daten erfasst“.** Nur bei belegtem Widerspruch ändern –
   vorher Nutzer fragen.
6. **URLs:** Datenschutz-URL in allen Locales liefert HTTP 200. **Support-URL** (`https://mrdevn4ever-sys.github.io/galeriq/`)
   muss eine Kontaktmöglichkeit zeigen (Guideline 1.5). Fehlt sie: im Website-Repo dieser Seite einen Abschnitt
   „Support / Kontakt“ ergänzen – **vorher den Nutzer fragen, welche Adresse öffentlich stehen soll**. Marketing-URL erreichbar.
7. **App-Informationen:** Kategorie Foto & Video, Inhaltsrechte beantwortet, Exportkonformität passt
   (`ITSAppUsesNonExemptEncryption = false`).
8. **Verfügbarkeit:** „Auf Apple-Silicon-Macs verfügbar“ und „Apple Vision Pro“ sind aktiv, aber ungetestet.
   Empfehlung: abschalten, bis getestet. **Nutzer fragen**, dann umsetzen. China (Festland) bleibt ausgeschlossen.
9. **Nicht anfassen:** Preis, In-App-Kauf (genehmigt; nicht an diese Einreichung hängen), Screenshots,
   In-App-Events, Produktseiten-Tests, eigene Produktseiten.

## 7. AdMob vollständig

1. App in AdMob mit dem App-Store-Eintrag verknüpft (Store-ID 6821165617), Status bereit – keine „eingeschränkte
   Anzeigenbereitstellung“.
2. **app-ads.txt:** auf der Entwickler-Website aus dem Store-Eintrag (Domain-Wurzel, z. B.
   `https://mrdevn4ever-sys.github.io/app-ads.txt`) mit der Zeile, die AdMob vorgibt; AdMob zeigt „verifiziert“.
   Die Publisher-Zeile gehört nur auf die Website, nie ins App-Repo.
3. Anzeigenblöcke App-Start, Nativ und Belohnung existieren und stimmen mit den GitHub-Secrets `PM_ADMOB_*` überein
   (vergleichen, Werte nicht ausgeben).
4. **Datenschutz & Mitteilungen:** DSGVO-Mitteilung für EWR, UK und Schweiz veröffentlicht; US-Bundesstaaten-Mitteilung
   veröffentlicht oder bewusst aus (melden).
   **IDFA-Erläuterung (Hinweis vor der iOS-Tracking-Abfrage) – wichtigster AdMob-Punkt.** Googles Beispieltext, den der
   Prüftest mit Test-IDs gesehen hat, lautet: „Our app wants to stay free for you – Ads help support our business. Tap
   “Allow” on the next screen …“. **„Tap Allow on the next screen“ ist wörtlich das, was Apple unter 5.1.1(iv) ablehnt.**
   Ist eine IDFA-Erläuterung in deinem Konto veröffentlicht,
   **zurückziehen/deaktivieren**. Die iOS-Abfrage mit unserem eigenen Zwecktext reicht. Ein vorgeschalteter Hinweis wie
   „Our app wants to stay free for you“ / „damit die App kostenlos bleibt“ koppelt die Erlaubnis an einen Vorteil –
   genau das beanstandet Apple (5.1.1(iv), dazu „Preis/Gratis“-Bezug). Falls der Nutzer sie behalten will: nur neutraler
   Text ohne „free/kostenlos/gratis“, Knopf nur „Weiter/Continue“. Vorher/nachher mit Screenshot belegen.
5. **Sperreinstellungen:** maximale Anzeigen-Einstufung passend zu 4+ (z. B. „G“), sensible Kategorien (Glücksspiel,
   Dating u. Ä.) gesperrt. App nicht als „an Kinder gerichtet“ markieren (ist sie nicht).

## 8. Abschluss vor dem Einreichen – STOPP

Dem Nutzer eine Tabelle mit **jedem** Punkt aus 2–7 (PASS / FAIL / NOT RUN / BLOCKED) schicken – inklusive der
iPhone-Checkliste aus 5.5 mit seinen Antworten –, dazu:
Build-Nummer, Workflow-Run-IDs, Commit, alle Änderungen in App Store Connect/AdMob (vorher → nachher), offene Fragen.
**Dann warten.** Weiter nur nach ausdrücklichem „einreichen“.

## 9. Einreichen (nur nach „einreichen“)

1. Version 1.0.1 zur Prüfung hinzufügen und einreichen – **nur die App-Version**, kein In-App-Kauf, keine Events.
2. In der Apple-Nachricht antworten:
   > Hello, thank you for the review. Both issues are resolved in build <N>: the screens shown before permission
   > prompts now use neutral "Continue"/"Next" buttons (onboarding, Today, Library, Photo Blocks, notification card),
   > and the subtitles no longer contain the word "free" or any price reference. A short screen recording is attached
   > to the App Review Information. Thank you!
3. Status „Warten auf Prüfung“ mit Uhrzeit und neuer Submission-ID melden.

## 10. Nach dem Einreichen

- Nachrichten von Apple sachlich beantworten; Änderungen nur nach Rückfrage beim Nutzer.
- Nach der Genehmigung („Zur Veröffentlichung bereit“) veröffentlicht **der Nutzer** 1.0.1 selbst. Danach den Entwurf
  für die Antwort auf die Bewertung von Seidi2 vorlegen (Nutzer postet): „Danke dir! Genau das war das Ziel: Aufräumen,
  das Spaß macht. Viel Freude weiterhin!“
- Kurzen Bericht `docs/review/RESUBMIT_1_0_1.md` auf dem Branch ablegen (Ablauf, Tabelle, Run-IDs, keine Secrets).

## 11. Phase B – neue Store-Bilder direkt nach der Freigabe (Nutzerentscheidung 01.12.2026)

Screenshots lassen sich nur mit einer neuen, geprüften Version ändern. Deshalb: **1.0.2 = 1.0.1 + neue Store-Bilder**.

**Schon jetzt parallel (ohne App Store Connect):** Hermes arbeitet an Konzept A weiter
(`docs/PROMPT_SCREENSHOTS_EN_KONZEPT_A.md`, Branch `hermes/store-concept-a-en`): Englisch bis der Nutzer „perfekt“
sagt, danach alle 50 Store-Locales mit echten App-Screens je Sprache. RTL (ar, he, ur) gespiegeltes Layout, Gestenpfeile
**nicht** gespiegelt; keine abgeschnittenen Texte; keine Preis-/Gratis-Wörter in Bildtexten (außer dem bereits
abgestimmten Satz „Free with ads. GaleriQ Pro: one purchase, no subscription.“ – den vor dem Upload mit dem Nutzer
noch einmal bestätigen, weil Apple „free“ in Metadaten beanstandet hat; sicherer: „With ads. GaleriQ Pro: one purchase,
no subscription.“).

**Pflichtgröße:** App Store Connect verlangt für iPhone die **6,9-Zoll-Größe 1320 × 2868** (alternativ 1290 × 2796
oder 1260 × 2736). 1206 × 2622 (6,3 Zoll) ist nur optional. Konzept A muss deshalb in **1320 × 2868** geliefert werden
(PNG/JPEG, RGB, ohne Alpha), 1206 × 2622 zusätzlich nur, wenn gewünscht. Prüfung mit `scripts/store/assemble_refresh.py`
bzw. `audit_assets.py`. Keine iPad-Bilder (App ist nur iPhone).

**Nach der Freigabe von 1.0.1, in dieser Reihenfolge:**
1. Branch `claude/galeriq-localization-1-0-1-bgpw9u`: `MARKETING_VERSION` in `project.yml` auf **1.0.2**; „Neuerungen“
   für 1.0.2 in allen 50 Locales (`scripts/store/metadata_texts.py` + `texts_extra_*.py`, dann `--check`) –
   **wahrheitsgemäß**, Text vorher mit dem Nutzer abstimmen (enthält der Build keine App-Änderung, nichts erfinden).
   Den 1.1.0-Arbeitsstand nicht anfassen.
2. Upload-Weg für Screenshots anlegen (gibt es noch nicht, die Lane `store_metadata` überspringt Bilder): Fastlane-Lane
   `store_screenshots` (`deliver` mit `screenshots_path`, `overwrite_screenshots: true`, `skip_metadata: true`,
   `skip_binary_upload: true`, `submit_for_review: false`, `app_version` = 1.0.2) und im Workflow `testflight.yml`
   eine Option `task = store-screenshots` mit Bestätigung `BILDER`; danach Bilder je Locale zurücklesen
   (Anzahl, Reihenfolge, Größe). Ordner: `app-store/screenshots/<locale>/01-…png` aus Hermes' freigegebenem Satz.
3. CI grün → TestFlight-Build 1.0.2 (wie Abschnitt 5) → in App Store Connect Version **1.0.2** anlegen, Build wählen,
   Store-Texte hochladen (Abschnitt 6.1), Screenshots hochladen (Schritt 2), alle 50 Locales sichtprüfen
   (insbesondere ar/he/ur und lange Sprachen wie de, fi, hu, ta, ml).
4. Wieder **Stopp wie Abschnitt 8**, Einreichen nur nach „einreichen“.
5. Vorgemerkt, nur nach Rückfrage in 1.0.2 mitnehmen (sonst 1.1.0): Texte des In-App-Kaufs ohne „frei/freely/libres“
   und in allen 50 Sprachen (löst eine Prüfung des In-App-Kaufs aus), eigene Support-/FAQ-Seite,
   Barrierefreiheits-Angaben nach VoiceOver-Gerätetest.
