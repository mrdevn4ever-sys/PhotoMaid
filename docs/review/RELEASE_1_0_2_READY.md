# GaleriQ 1.0.2 – offline vorbereitete Startliste

**Geltungsbereich:** Dieser Auftrag endet vor App Store Connect. Die folgenden Apple-Schritte sind ausschließlich eine Startliste für einen späteren, neu autorisierten Auftrag. Nichts davon wurde hier ausgeführt. Kein Upload, keine Einreichung, keine Veröffentlichung und keine externe TestFlight-Verteilung. Veröffentlichung später ausschließlich **manuell**.

## Vorbereitung und Belege

| Gate | Status | Beleg |
|---|---|---|
| Release-Quellen, Version | PASS | `project.yml`: `MARKETING_VERSION: "1.0.2"`; App-Produktionscode bleibt Stand 1.0.1 (36). Release-Branch `claude/galeriq-localization-1-0-1-bgpw9u`, Vorbereitungs-Commit `79092eddbdd928a642817a47d85927449fa210c9`. |
| Store-Texte | PASS (lokal) | `python scripts/store/metadata_texts.py --check` gegen exakt 50 deployverbundene Locales. Kein Apple-Readback. |
| Pro-Texte | PASS (lokal) | 50 Locale-Einträge und Offline-Mocktest; kein Apple-Readback. |
| Neuerungen | PASS (lokal) | Nutzerbestätigter DE-/EN-Sinn, sinngleich in 50 `release_notes.txt` und ihren Generatorquellen. |
| Support-Seite | PASS (öffentlich) | `https://mrdevn4ever-sys.github.io/galeriq/`: DE-/EN-Kontakt und FAQ; ASC-Support-URL ist ungeprüft. |
| Bilder | FAIL (Smoke 1–4) / BLOCKED (weiterer Smoke) / NOT RUN (finale Assets) | Smoke `47284235560`: DE-Wisch, JA-Footer. Smoke `47301613789`: DE/AR/JA-Testdatenfeld. Smoke `47313572651`: echter DE-Footerbeschnitt; AR/JA native Tests bestanden. Letzter freigegebener Smoke `47328752685`/1 auf `02814ea8194eb8c2bfd2423b3bddfad963a8fbf5` scheiterte: DE-`simctl`-Readback `extra-Small` wurde mit `extra-small` case-sensitiv verglichen, bevor eine App-Aufnahme möglich war; AR blieb nach dem *ersten* RTL-Illustrationswisch bei Feed-Position 1 statt 2; JA-Test 1 PASS/0 FAIL/0 SKIP, aber der rote Gesamtlauf bleibt Diagnosematerial. Die AR-Szene ist nicht der zweimal reparierte zweite Trash-Wisch; H4 ist damit nicht belegt. **4/4 Starts verbraucht; kein fünfter Smoke ohne neue Freigabe.** 45-Sprachen-Matrix, 500 finale PNGs, unabhängiger Pixel-Audit und Sichtprüfung stehen aus. |
| CI | PASS (Vorbereitung) / NOT RUN (Bild-Endstand) | `47320664301` auf `3aac82ed086a375bfb18bb8ee69d400d3ba29360` erfolgreich: Text-/Build-/Unit- und synthetische Transferprüfungen. Der echte Deliver-Klassifikator und die native Bildaufnahme waren ohne finale Bilder übersprungen. Nach Bildtransfer und jeder weiteren Änderung CI auf dem dann exakten Release-HEAD wiederholen. |
| App Store Connect | NOT RUN | Im aktuellen Auftrag ausdrücklich verboten. |

Die finale Dateiprüfung gehört in `docs/review/RELEASE_1_0_2_FILE_AUDIT.json`: **ein eigener Status, SHA-256, Bildgeometrie und Farbmodus für jedes der 500 PNGs** sowie zugehörige Locale-/Aufnahme-Run-/Attempt-Bindung. Der Bericht darf erst nach tatsächlichem Rendern, Übertragen und unabhängiger Sichtprüfung als PASS bezeichnet werden. Finale Commit- und Run-IDs hier nachtragen; diese Zwischenstände sind keine Freigabe.

### Abschließende Offline-Freigabekette – NOT RUN

Nach grünem 45-Sprachen-Capture, hashgebundenem Quellen-Review und Render/Audit auf dem Bilder-Branch: `python scripts/store/stage_concept_a_release.py --source <vollstaendiger-render-output>`. Der Stager schreibt 50×10 Dateien nach `app-store/screenshots`, den Kontaktbogen und einen Dateiaudit mit **NOT RUN** für unabhängigen Audit/Sicht/Deliver. `python scripts/store/prepare_concept_a_visual_review.py --source <vollstaendiger-render-output> --output <scratch/visual-review.json>` erzeugt außerhalb des Repos eine hashgebundene **NOT RUN**-Checkliste für jeden der 500 Slots; sie kann den Finalizer nicht freischalten. Erst nach echter Betrachtung jedes finalen PNGs in voller und Suchgröße jeden Befund einzeln festhalten: `schema: 1`, `status: PASS`, `source_index_sha256`, `contact_sheet_sha256`, `method: actual final pixels reviewed full-size and search-size`, 50 geordnete Locales mit je zehn geordneten `{file, sha256, status, full_size, search_size, native_ui_language, not_clipped, policy_copy, rtl_if_applicable}`-Einträgen; jeder Prüfstatus nur nach tatsächlichem PASS. Danach:

```sh
python scripts/store/finalize_concept_a_release.py --source <vollstaendiger-render-output> --native-root <45-sprachen-quellenwurzel> --concept-repo F:/GaleriQ-102-concept --auditor-python <python-mit-Pillow-und-HarfBuzz> --visual-review <gepruefte-visual-review.json>
ruby fastlane/store_screenshots.rb  # mit installiertem Fastlane; echter Deliver-Classifier für alle 500
```

Der Finalizer führt den unabhängigen nativen Pixel-Auditor erneut aus und bindet dessen Code/Commit, Index, 500 Dateien und manuelle Sichtbefunde an den Release-Audit. Der Ruby-Preflight liest Audit/Quellenprüfung/Sichtbefund zurück und scheitert vor jeglicher Apple-Anmeldung, sobald ein Gate oder ein Hash fehlt. Die aktuellen synthetischen Tests sind **kein** Ersatz für diese reale Kette. Erst dann die 500 Dateien, die beiden Evidenzdateien und den Audit scoped committen, erneut `ci.yml` auf dem exakten Release-HEAD ausführen und CI-/Capture-IDs sowie jeden Locale-/Dateistatus hier ergänzen.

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
