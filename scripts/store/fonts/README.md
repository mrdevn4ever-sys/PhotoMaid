# Mitgelieferte Schriften für die Store-Bilder

Nur für `scripts/store/render_concept_a_l10n.py` (Textband der Store-Screenshots), nicht Teil der App.

| Datei | Herkunft | SHA-256 |
|---|---|---|
| `NotoSansOriya[wdth,wght].ttf` (Version 2.007) | google/fonts @ `4662aa00aa3cbe69de11428b65ead922c2ab9683`, `ofl/notosansoriya/` | `910342275d619081b896b4ed25fd9ad6ff320c25591b810de1fcc4beb153ba82` |
| `OFL.txt` (SIL Open Font License 1.1) | ebenda | `c90ff15ade263a49148e35af34e9c177c6d56881e81260b29f10123e9e227eca` |

Grund: Noto Sans Oriya 2.0 aus Ubuntu `fonts-noto-core` setzt Reph + i-Matra („ପରାମର୍ଶିତ“) und Ra-Phala + i
(„ସ୍କ୍ରି“) falsch (losgelöstes Zeichen bzw. Unterstrich) – auch in Chromium mit derselben Datei. 2.007 formt
beides korrekt. Der Renderer erzeugt daraus statische Schnitte (Regular 400, Medium 500, Bold 700, Breite 100).
