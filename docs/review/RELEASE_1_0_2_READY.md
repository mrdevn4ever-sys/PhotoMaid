# GaleriQ 1.0.2 – offline vorbereitete Startliste

**Geltungsbereich:** Dieser Auftrag endet vor App Store Connect. Die Apple-Schritte unten sind ausschließlich eine Startliste für einen späteren, neu autorisierten Auftrag. Nichts davon wurde hier ausgeführt: kein Upload, keine Einreichung, keine Veröffentlichung und keine externe TestFlight-Verteilung. Veröffentlichung später ausschließlich **manuell**.

## Vorbereitung und Belege

| Gate | Status | Beleg |
|---|---|---|
| Release-Quellen, Version | PASS | `project.yml`: `MARKETING_VERSION: "1.0.2"`. Release-Branch `claude/galeriq-localization-1-0-1-bgpw9u`, Geprüfter Release-Stand `0b92b6a` (CI-Zeile); der Branch-Kopf ändert danach nur diese Startliste. Der App-Produktionscode entspricht 1.0.1 (36): Seit dem Vorbereitungs-Commit `79092ed` kamen in `StoreCapture.swift`, `EditorModel.swift`, `FeedViewModel.swift`, `SeriesCompareView.swift` und `CollageView.swift` nur Aufnahme-Hooks hinzu, und zwar ausschließlich in `#if QA_FIXTURES && targetEnvironment(simulator)`. Ohne diese Blöcke sind die Dateien zeichengleich, geprüft am 05.12.2026. |
| Store-Texte | PASS (lokal) | `python3 scripts/store/metadata_texts.py --check` gegen exakt 50 deployverbundene Locales. Kein Apple-Readback. |
| Pro-Texte | PASS (lokal) | 50 Locale-Einträge und Offline-Mocktest (`test_iap_texts.py`, `fastlane/test_iap_texts.rb`). Kein Apple-Readback. |
| Neuerungen | PASS (lokal) | Nutzerbestätigter DE-/EN-Sinn (H3), sinngleich in 50 `release_notes.txt` und ihren Generatorquellen. |
| Support-Seite | PASS (öffentlich) | `https://mrdevn4ever-sys.github.io/galeriq/`: DE-/EN-Kontakt und FAQ. Die ASC-Support-URL ist ungeprüft (ASC NOT RUN). |
| Bilder (50 × 10) | PASS (offline) | 500 PNG in `app-store/screenshots/<locale>/01–10.png`, 1320 × 2868, 8-bit RGB ohne Alpha. Echte lokalisierte Simulator-Aufnahmen von 45 App-Sprachen, gerendert von Lauf `47545269810` (Renderer-Stand `b8423f7`). Belege: Native-Audit PASS (`RELEASE_1_0_2_NATIVE_AUDIT.json`), Sichtprüfung PASS 50/50 (`RELEASE_1_0_2_VISUAL_REVIEW.json`), Dateiaudit PASS (`RELEASE_1_0_2_FILE_AUDIT.json`, Commit `e209ac0`) und Ruby-/deliver-Preflight PASS, lokal und in CI. en-US/en-GB/en-CA sind byte-gleich mit dem freigegebenen r5-Master; en-AU stimmt unterhalb des Textbands pixelgenau mit r5 überein. |
| CI | PASS | `ci.yml` Lauf `47547604298` auf `0b92b6a66ecdb7ae4bf5c29c16553f1c472f27c7`: Core (Linux, `swift test`) PASS; iOS: Textprüfung (45 App-Sprachen, 50 Store-Locales), Release-Bilder-Offlinetests, `Screenshot-Upload offline PASS`, `Screenshot-Preflight PASS: 50 Locales × 10 PNG … deliver iPhone 6,9″`, Build und 33 Unit-Tests ohne Fehler. Der Vorlauf `47546999187` auf `f5e0852` scheiterte nur am deliver-Schritt: Der Sparse-Checkout des iOS-Jobs enthielt `docs/review` nicht. Korrektur `0b92b6a` (nur `ci.yml`). Danach wurde nur diese Datei geändert (Doku). |
| App Store Connect | NOT RUN | Im aktuellen Auftrag ausdrücklich verboten. |

## Bildkette 1.0.2 (ausgeführt)

| Schritt | Lauf / Commit | Ergebnis |
|---|---|---|
| Native Aufnahmen (`ci.yml`, `concept_a_l10n`) | `47518998295`, `47519007230`, `47519147452`, `47521345779`, `47530830931`, `47537462847`; Aufnahme-Test `3e9e263` | PASS: 45 App-Sprachen, je 10 Szenen aus der echten App (QA-Fixture, Simulator) |
| Render + Bereitstellung | `47539692017` → `73ff7cf` | Sichtprüfung FAIL: Ausschnitte in Bild 2/3 schnitten Zeichen an. Die Odia-Schrift (Ubuntu Noto Sans Oriya 2.0) formte Bild 7/10 falsch. |
| Renderer-Korrekturen | `8e97faa`, `cb35f46` | Ausschnittkanten über Tinten-/Glättungserkennung; Noto Sans Oriya 2.007 (OFL) mitgeliefert |
| Render | `47542244122` | Abgebrochen und ersetzt, nichts bereitgestellt |
| Render | `47542581096` | FAIL im Renderer selbst: ur-PK, Nastaliq-Oberlängen an Karte 2. Der Renderer bricht absichtlich ab, nichts bereitgestellt. |
| Renderer-Korrektur | `476aad0` | Karte 2 endet vor den Oberlängen der Folgezeile |
| Render + Bereitstellung | `47543676993` → `5a888e1` | Sichtprüfung FAIL: Kopfzeilen in Bild 2/3 saßen bei 20 Locales 2 px unter der Ausschnittkante |
| Renderer-Korrektur | `b8423f7` | Randsuche überspringt Kantenglättung, Papierkorb-Kopf mit 40 px Luft |
| Render + Bereitstellung (final) | `47545269810` → `c84101a` | Native-Audit PASS; Sichtprüfung PASS 50/50 |
| Finalisierung | `e209ac0` | `release_concept_a_l10n.py finalize`: VISUAL_REVIEW (schema 1) und FILE_AUDIT (schema 2) PASS |
| CI | `47546999187` (FAIL, Sparse-Checkout ohne `docs/review`) → `0b92b6a` → `47547604298` | PASS: Core, iOS Build/Unit-Tests, deliver-Preflight über die 500 Bilder |

### Sichtprüfung – Methode

Geprüft wurden die tatsächlichen finalen PNGs aus `app-store/screenshots`, nicht die Vorschauen:

- je Locale alle 10 Bilder in App-Store-Suchgröße (396 × 860);
- alle Textbänder nahezu 1 : 1;
- Bild 2/3 im Telefonrahmen und als Nahansicht jeder Ausschnittkante.

Dazu kommen Messungen: Abstand Kopfzeile ↔ Ausschnittkante in Bild 3, Tinte an jeder Kartenkante in Bild 2/3 und Textbreite gegen die Textbox. Ein Pixelvergleich gegen den vorherigen Stand belegt, dass sich nur die korrigierten Bilder geändert haben. Je Locale gilt: muttersprachliche App-Oberfläche ohne englischen Systemtext (Ausnahme: en-*), nichts beschnitten, kein Preis- oder „gratis“-Wort, kein „PhotoMaid“, RTL korrekt (ar-SA, he, ur-PK). Bild 3 zeigt in en-US/en-GB/en-AU/en-CA den r5-Dialog, in allen übrigen Locales Variante 3b (Nutzerentscheidung).

### Für 1.1.x notiert – echte App-Darstellung, kein Bildfehler

- **RTL-Feed (#19, `docs/RELEASE_BLOCKERS.md`):** In ar-SA, he und ur-PK bewegt sich die Feed-Karte in Bild 1/5 beim Links-Wisch sichtbar nach rechts. Entscheidung und Beschriftung stimmen.
- **fr-FR/fr-CA:** Einzelne App-Texte duzen („Où tu en es…“, „Touche un aperçu…“), die Store-Texte siezen.
- **th:** Bild 6 zeigt den Abschnittskopf „2026“ neben buddhistischen Jahreszahlen („พฤศจิกายน 2569“).
- Die App kürzt lange Videozeilen in Bild 2 selbst (ca, es, pt-BR, hr …). In Bild 3 verdeckt die Lupe den angehefteten Fußhinweis teilweise (Gestaltung 3b).

## Offline-Freigabekette (so ausgeführt; reproduzierbar)

```sh
# 1. Rendern + Bereitstellen aus vorhandenen Aufnahmen (CI, keine Apple-Verbindung):
#    ci.yml workflow_dispatch, concept_a_render_from=47518998295,47519007230,47519147452,47521345779,47530830931,47537462847
#    → render_concept_a_l10n.py + release_concept_a_l10n.py stage: 500 PNG, INDEX, NATIVE_AUDIT, Kontaktbogen
# 2. Sichtprüfung der finalen PNGs → Review-JSON {reviewer, method_details, locales{status, notes}}
python3 scripts/store/release_concept_a_l10n.py finalize --review <review.json>
# 3. Preflight (liest Audit/Sichtbefund/Hashes zurück, scheitert vor jeder Apple-Anmeldung)
ruby fastlane/test_store_screenshots.rb
ruby fastlane/store_screenshots.rb   # deliver-Gerätezuordnung iPhone 6,9″ für alle 500
```

Die ältere Kette (`stage_concept_a_release.py` / `finalize_concept_a_release.py` / `prepare_concept_a_visual_review.py`) bleibt nur als Offline-Testvertrag in CI. Die 500 Release-Bilder stammen aus der Kette oben. Jede Änderung an Bildern, Index, Kontaktbogen oder Sichtbefund macht den Ruby-Preflight rot. Danach müssen Render, Sichtprüfung und Finalisierung neu laufen.

## Späterer Ablauf – derzeit strikt NOT RUN

Vor jeder Aktion Release-HEAD, alle 50 Locale-/500 Datei-Gates und CI auf **demselben finalen Commit** prüfen. Die folgenden Befehle sind Dokumentation, **nicht in diesem Auftrag ausführen**:

1. **Anmeldung:** Eigentümer meldet sich selbst in App Store Connect im sichtbaren Chrome an. App-Identität, Version 1.0.2 und bestehende Daten zunächst lesen; keine Zugangsdaten in Chat, Repo oder Logs.
2. **Seidi2:** Unter Bewertungen → Seidi2 prüfen, ob eine Antwort bereits vorliegt. Falls offen, exakt antworten: „Danke dir! Genau das war das Ziel: Aufräumen, das Spaß macht. Viel Freude weiterhin!“ Danach Sichtbarkeit oder „ausstehend“ zurücklesen.
3. **Interner Build, kein externer TestFlight-Vertrieb:**

   ```sh
   gh workflow run testflight.yml -R mrdevn4ever-sys/photomaid --ref claude/galeriq-localization-1-0-1-bgpw9u -f task=testflight -f run_tests=true -f allow_test_ads=false -f confirm_upload=UPLOAD -f changelog='1.0.2: Store-Präsentation'
   ```

   Run-ID, HEAD, Build-Nummer, Upload und Apple-Verarbeitung getrennt belegen. Testwerbung ist für den App Store ausgeschlossen.
4. **Version 1.0.2:** Bei Apple gegebenenfalls anlegen (nicht doppelt), verarbeiteten Build auswählen, Veröffentlichung ausdrücklich **manuell** einstellen, Support-URL `https://mrdevn4ever-sys.github.io/galeriq/` eintragen; jede Änderung vor/nach Speichern erneut lesen.
5. **Store-Texte, Pro-Texte, Screenshots** ausschließlich nach Vollständigkeitsprüfung und mit jeweiligem Apple-Readback:

   ```sh
   gh workflow run testflight.yml -R mrdevn4ever-sys/photomaid --ref claude/galeriq-localization-1-0-1-bgpw9u -f task=store-texts -f confirm_upload=TEXTE
   gh workflow run testflight.yml -R mrdevn4ever-sys/photomaid --ref claude/galeriq-localization-1-0-1-bgpw9u -f task=iap-texts -f confirm_upload=IAP
   gh workflow run testflight.yml -R mrdevn4ever-sys/photomaid --ref claude/galeriq-localization-1-0-1-bgpw9u -f task=store-screenshots -f confirm_upload=BILDER
   ```

   Nach jedem Befehl genau dessen Run-ID/Attempt/HEAD und den Ziel-Datensatz aus Apple zurücklesen: 50 Store-Locales und sämtliche Felder, 50/50 GaleriQ-Pro-Lokalisierungen, 50 × 10 Screenshots in korrekter Reihenfolge und 1320 × 2868. Ein grüner Workflow allein ersetzt das nicht.
6. **Prüfer-Informationen:** Kontakt und Notizen aus 1.0.1, insbesondere `docs/APP_REVIEW_NOTES.md`, mit bestehendem Stand abgleichen und erhalten; „GaleriQ Pro“ der Version zur gemeinsamen Prüfung hinzufügen. Kein Kauf/Preis-/Datenschutz-/AdMob-Edit.
7. **Pflichtprüfung vor Einreichung:** Seidi2 beantwortet · Support-URL mit Kontakt gespeichert · Bilder 50 × 10 bei Apple zurückgelesen · Texte 1.0.2 zurückgelesen · Pro-Texte 50/50 · Build 1.0.2 ausgewählt · Veröffentlichung manuell · Altersfreigabe 4+ · keine offenen Pflichtfeld-/Fehlermeldungen · offline Bilder-/CI-/Dateiaudit PASS. Bei einem FAIL/BLOCKED nicht einreichen.
8. **Erst mit neuer ausdrücklicher Autorisierung:** Version 1.0.2 und In-App-Kauf gemeinsam zur Prüfung einreichen; „Warten auf Prüfung“ nach Reload belegen. **Nicht veröffentlichen.**
