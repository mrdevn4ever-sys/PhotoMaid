# Berechtigungs-Audit GaleriQ 1.0.1 (App Review 5.1.1(iv))

Stand 01.12.2026, Code-Stand `d04f293` (App-Code identisch mit `11c2451`, CI 46699511183 und Review-Prüfung
46699574231 grün). Statische Prüfung: jede Stelle, die eine iOS-Berechtigung anfragt, der Knopf direkt davor und
dessen Text in allen 45 App-Sprachen.

| Berechtigung | Stelle | Knopf davor (Kennung) | 45 Sprachen ohne „erlauben/allow“ | Status |
|---|---|---|---|---|
| Fotos | Einführung, letzte Seite (`OnboardingFlow.swift`) | „Weiter“ (`onb_next`) | ja | PASS |
| Fotos | Heute-Karte, Zugriff offen (`TodayView.swift`) | „Fortfahren“ (`vault2_continue`), Text `onb_access_text` | ja | PASS |
| Fotos | Mediathek, Zugriff offen (`LibraryView.swift`) | „Fortfahren“ (`vault2_continue`), Text `onb_access_text` | ja | PASS |
| Fotos | Mediathek / Foto Blocks, abgelehnt | „iOS-Einstellungen öffnen“ (`privacy_open_settings`) | ja | PASS |
| Fotos | Foto Blocks, Zugriff offen (`PhotoBlocksView.swift`) | „Fortfahren“ (`vault2_continue`) | ja | PASS |
| Fotos | Paare (`PhotoMemoryView.swift`) | „Spiel starten“ / „Fotos auswählen“ (`snake_start_game`, `game_setup_choose_photos`) | ja | PASS |
| Fotos | Foto Snake (`PhotoSnakeView.swift`) | „Spiel starten“ (`snake_start_game`) | ja | PASS |
| Fotos (Auswahl ändern) | Heute/Einstellungen/Foto Blocks bei eingeschränktem Zugriff | „Zugriff ändern“, „Auswahl verwalten“, „Erlaubte Fotos verwalten“ (`blocks_manage_access`) | `blocks_manage_access` nennt „erlaubte Fotos“ – öffnet nur Apples Auswahl der bereits erlaubten Fotos, **keine** Berechtigungsanfrage | PASS (kein 5.1.1(iv)-Fall) |
| Mitteilungen | Später-Liste (`LaterView.swift`) | „Fortfahren“ (`vault2_continue`) | ja | PASS |
| Kamera | Tresor › Dokument scannen (`VaultCapture.swift`) | „Dokument scannen“ (`vault2_scan`) | ja | PASS |
| Mikrofon | Tresor › Sprachnotiz (`VaultCapture.swift`) | „Sprachnotiz aufnehmen“ (`vault2_record`) | ja | PASS |
| Face ID | Tresor einrichten / Einstellungen | Schalter „Mit Face ID öffnen“ (`vault_biometric_toggle`) | ja | PASS |
| Tracking (ATT) | `AdsService.swift`, nach Googles Einwilligung | **kein eigener App-Hinweis** davor; Googles Mitteilung kommt aus dem AdMob-Konto | – | App PASS · AdMob-Text offen |

Zweckbeschreibungen (`InfoPlist.xcstrings`): `NSPhotoLibraryUsageDescription`, `NSPhotoLibraryAddUsageDescription`,
`NSCameraUsageDescription`, `NSMicrophoneUsageDescription`, `NSFaceIDUsageDescription`, `NSUserTrackingUsageDescription`
– je 45 Sprachen, keine Druckwörter („bitte“, „please“, „musst“ …). **PASS**

Prüfmuster für „erlauben“ in allen Sprachen: allow, erlaub, autoris, permit, consent, toestaan, zezw, разреш, дозвол,
許可, 允许, 允許, 허용, سماح, אפשר, अनुमति, izin, cho phép, อนุญาต, salli, tillad/tillat/tillåt, engedély, dovol,
povol, επιτρ, permet, benar, অনুমতি, ਇਜਾਜ਼ਤ/ਮਨਜ਼ੂਰ, ಅನುಮತಿ, അനുവദ, ଅନୁମତି, அனுமதி, అనుమతి, اجازت, परवानगी, મંજૂરી,
enable, aktivier, grant. Einziger weiterer Treffer: he `onb_access_text` („שאפשר“ = „damit es möglich ist“) – kein Fund.
