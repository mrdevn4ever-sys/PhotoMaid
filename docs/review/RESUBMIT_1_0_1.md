# GaleriQ 1.0.1 – erneute Einreichung nach App Review vom 01.12.2026

**Status: von Apple freigegeben und live** (Nutzer, 02.12.2026). Eingereicht spätestens 02.12.2026, 12:42 MEZ; manuell veröffentlicht.

## Apples Beanstandungen (Build 32, geprüft auf iPad Air 11" M3)
1. **5.1.1(iv)** – eigener Hinweis vor der Fotoabfrage mit Knopf „Allow access“.
2. **2.3.7** – Preisbezug („free“) im Untertitel (en-GB, en-CA).

## Korrekturen
| Punkt | Änderung | Commit |
|---|---|---|
| 5.1.1(iv) | Knöpfe vor Systemabfragen neutral („Weiter“/„Fortfahren“): Einführung, Heute, Mediathek, Foto Blocks, Mitteilungskarte; abgelehnter Zugriff öffnet die iOS-Einstellungen | `a695125` |
| 5.1.1(iv) | Mediathek ohne Zugriff ohne „Erlaube den Zugriff …“-Satz im VoiceOver-Knopf | `24b0e3f` |
| 5.1.1(iv) | AdMob: veröffentlichte IDFA-Erläuterung („stay free“ / „Tap ‘Allow’ on the next screen“) zurückgezogen (Status „Entwurf“) | AdMob-Konto |
| 2.3.7 | Untertitel en-GB „Swipe away photo clutter“, en-CA „Swipe to tidy your camera roll“, ru/uk ohne „frei“ | `a695125` |
| Prüfer-Hinweis | Verarbeitung auf dem Gerät und AdMob-Daten klar getrennt (`docs/APP_REVIEW_NOTES.md`) | `a695125` |

## Nachweise
| Prüfung | Ergebnis |
|---|---|
| CI (iOS-Build, Unit-Tests, Core, Texte) | PASS – Run 46699511183 |
| Prüfer-Ablauf iPad Air 11" M3 en/de, iPhone 17 en (`ReviewPermissionTests`, `ci.yml` `review_check`) | PASS – Run 46699574231 |
| Berechtigungs-Audit, 45 Sprachen | PASS – `docs/review/PERMISSION_AUDIT_1_0_1.md` |
| Build 1.0.1 (36), 33/33 Unit-Tests, echte AdMob-IDs, nur intern | PASS – Run 46759101374, Commit `edcd0e0` |
| Gerätetest iPhone mit Build 36 (9 Punkte) | PASS – Nutzer, 02.12.2026 |
| Store-Texte 50 Locales inkl. Prüfer-Hinweis, Readback | PASS – Run 46828309146 |
| ASC: Build 36, manuelle Veröffentlichung, Prüfer-Infos, Altersfreigabe 4+, keine Pflichtfeld-Fehler | PASS – Hermes, 02.12.2026 |
| Verfügbarkeit Vision Pro aus, Apple-Silicon-Mac aus | PASS |

## Offen (blockiert die Prüfung nicht)
- Antwort an Apple in der Nachricht zur Ablehnung (optional, Text unten).
- AdMob: maximale Anzeigen-Einstufung „G“ und sensible Kategorien – noch nicht verifiziert.
- Prüfer-Screenshots nicht angehängt (Hermes: Darstellungsüberlappungen in den CI-Bildern – klären).
- Submission-ID/exakte Uhrzeit nicht notiert.

Antworttext (ohne Anhang-Satz):
> Hello, thank you for the review. Both issues are resolved in build 36: the screens shown before permission prompts
> now use neutral "Continue"/"Next" buttons (onboarding, Today, Library, Photo Blocks, notification card), and the
> subtitles no longer contain the word "free" or any price reference. Thank you!

## Danach
Nach Apples Freigabe veröffentlicht der Nutzer 1.0.1 selbst. Dann Phase B: 1.0.2 mit neuen Store-Bildern (Konzept A,
1320 × 2868, alle 50 Locales) – siehe `docs/PROMPT_MASTER_REVIEW_1_0_1.md`, Abschnitt 11.
