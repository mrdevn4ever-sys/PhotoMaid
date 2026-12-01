# Master-Prompt: GaleriQ 1.0.1 – vom Stand 01.12.2026 bis „Warten auf Prüfung“

Alles unterhalb der Linie in die Session auf dem eigenen PC einfügen (Zugriff auf Repo, GitHub Actions,
App Store Connect, AdMob, Xcode/Simulator, iPhone).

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
4. **Store-Screenshots und Vorschauvideos nicht ändern** (laufendes Konzept A von Hermes). Nur prüfen und Funde melden.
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
| Korrektur | Commit `a695125` auf dem Branch, CI-Run **46667229039 grün** (iOS-Build + Tests, Core-Tests) |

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
3. Prüfungen ausführen (alle PASS):
   ```sh
   python3 scripts/store/metadata_texts.py --check
   PM_ANDROID_RES=/nonexistent python3 scripts/android_strings_to_xcstrings.py --check
   for f in scripts/i18n/new_langs/*.tsv; do l=$(basename "$f" .tsv); [ "$l" = source_en ] || python3 scripts/i18n/new_languages.py check "$l"; done
   ruby -c fastlane/Fastfile
   swift build && swift test
   ```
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

## 4. Test im Simulator – genau wie Apple (vor dem Upload)

Gerät: **iPad Air 11" (M3)**, iPadOS 26 (die App läuft dort im iPhone-Modus) **und** ein iPhone-17-Simulator.
Vor jedem Durchlauf: App löschen und Datenschutzentscheidungen zurücksetzen
(`xcrun simctl privacy <UDID> reset all com.mrdevn4ever.photomaid`). Debug-Builds nutzen Googles Test-Werbung – richtig so.
Von jedem Schritt einen Screenshot als Beleg ablegen (lokal, nicht im Repo, nicht als Store-Asset).

| # | Fall | Erwartung |
|---|---|---|
| a | Erststart, Einführung bis Seite 5 | Letzter Knopf „Weiter“ (de) / „Next“ (en), danach sofort der iOS-Fotodialog. Kein Knopf mit „erlauben/allow“ |
| b | Fotos „Nicht erlauben“ | Heute: „Kein Zugriff …“ + „Zugriff ändern“ → Datenschutzseite. Mediathek und Foto Blocks: „iOS-Einstellungen öffnen“ öffnet die Einstellungen |
| c | Fotos „Eingeschränkter Zugriff“ | App funktioniert, Auswahl lässt sich ändern |
| d | Fotos „Vollzugriff“ | Feed: hoch = Behalten, links = Papierkorb, rechts = Später (Pille „In 2 Tagen wieder · Ändern“), runter = vorheriges |
| e | Free: nach der Einführung | ggf. Googles Einwilligungsformular (EWR), dann direkt die iOS-Tracking-Abfrage **ohne eigenen Hinweis davor** |
| f | Später-Liste mit Einträgen | Karte „Erinnern, wenn es wieder dran ist?“ + „Fortfahren“ → iOS-Mitteilungsdialog |
| g | Tresor einrichten (Code 123456), Face ID, Dokument scannen, Sprachnotiz | Systemabfragen ohne „Erlauben“-Knopf davor; Tresor sperrt im Hintergrund |
| h | Löschen | Papierkorb → Entfernen → **iOS-Systemdialog** → Medien in „Zuletzt gelöscht“; nichts wird automatisch gelöscht |
| i | Kauf (StoreKit-Sandbox) | Preis aus dem App Store, Kauf klappt, Werbung verschwindet, „Käufe wiederherstellen“ (Einstellungen › GaleriQ Pro) klappt – **auch auf dem iPad** |
| j | Belohnungsvideo | +100 Entfernungen bzw. Tresor-Ordner erst nach dem Callback des SDK |
| k | Sprachen de, en, ar (RTL) | Knöpfe nicht abgeschnitten, Gestenpfeile nicht gespiegelt |
| l | iPad-Besonderheiten | Drehen, Sheets, Tastatur, Werbekarte – kein Absturz, nichts abgeschnitten |
| m | 4 Kaltstarts | Start-Werbung frühestens beim 4. Start |

Ein FAIL → Ursache beheben, committen, CI neu, Tabelle erneut.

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
5. **Auf einem echten iPhone** aus TestFlight installieren. Vorher das Gerät in AdMob als **Testgerät** eintragen
   (Einstellungen › Testgeräte), damit keine echten Anzeigen geklickt werden. Fälle a, b, e, f, h, i auf dem Gerät wiederholen.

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
   - Anhang: kurze **Bildschirmaufnahme vom iPad-Simulator** (Einführung → „Weiter“ → iOS-Fotodialog; Heute-Karte
     mit „Fortfahren“), damit der Prüfer die Korrektur sofort sieht.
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
   veröffentlicht oder bewusst aus (melden). **IDFA-Erläuterung** (Hinweis vor ATT): am besten aus; falls aktiv, darf ihr
   Knopf nur „Weiter/Continue“ heißen – sonst derselbe Ablehnungsgrund 5.1.1(iv).
5. **Sperreinstellungen:** maximale Anzeigen-Einstufung passend zu 4+ (z. B. „G“), sensible Kategorien (Glücksspiel,
   Dating u. Ä.) gesperrt. App nicht als „an Kinder gerichtet“ markieren (ist sie nicht).

## 8. Abschluss vor dem Einreichen – STOPP

Dem Nutzer eine Tabelle mit **jedem** Punkt aus 2–7 (PASS / FAIL / NOT RUN / BLOCKED) schicken, dazu:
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

## 10. Danach

- Nachrichten von Apple sachlich beantworten; Änderungen nur nach Rückfrage beim Nutzer.
- Nach der Genehmigung veröffentlicht **der Nutzer** selbst.
- Kurzen Bericht `docs/review/RESUBMIT_1_0_1.md` auf dem Branch ablegen (Ablauf, Tabelle, Run-IDs, keine Secrets).
- Vorgemerkt für 1.1.0 (nicht jetzt): Texte des In-App-Kaufs ohne „frei/freely/libres“ und in allen 50 Sprachen,
  eigene Support-/FAQ-Seite, Antwort auf die Bewertung von Seidi2, Barrierefreiheits-Angaben nach VoiceOver-Gerätetest.
