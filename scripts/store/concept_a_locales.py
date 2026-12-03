#!/usr/bin/env python3
"""Closed Store-locale -> shipped UI language + regional iOS locale contract.

No fallback to English or synthetic language: reject any unknown/duplicate token.
Usage: concept_a_locales.py check | plan all|de-DE,ar-SA,ja | resolve <Store locale>
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
# Store spelling, xcstrings/CFBundleLocalizations spelling, and explicit iOS region.
ROWS = (
    ('ar-SA', 'ar', 'SA'), ('bn-BD', 'bn', 'BD'), ('ca', 'ca', 'ES'),
    ('zh-Hans', 'zh-Hans', 'CN'), ('zh-Hant', 'zh-Hant', 'TW'),
    ('hr', 'hr', 'HR'), ('cs', 'cs', 'CZ'), ('da', 'da', 'DK'),
    ('nl-NL', 'nl', 'NL'), ('en-AU', 'en', 'AU'), ('en-CA', 'en', 'CA'),
    ('en-GB', 'en', 'GB'), ('en-US', 'en', 'US'), ('fi', 'fi', 'FI'),
    ('fr-FR', 'fr', 'FR'), ('fr-CA', 'fr', 'CA'), ('de-DE', 'de', 'DE'),
    ('el', 'el', 'GR'), ('gu-IN', 'gu', 'IN'), ('he', 'he', 'IL'),
    ('hi', 'hi', 'IN'), ('hu', 'hu', 'HU'), ('id', 'id', 'ID'),
    ('it', 'it', 'IT'), ('ja', 'ja', 'JP'), ('kn-IN', 'kn', 'IN'),
    ('ko', 'ko', 'KR'), ('ms', 'ms', 'MY'), ('ml-IN', 'ml', 'IN'),
    ('mr-IN', 'mr', 'IN'), ('no', 'nb', 'NO'), ('or-IN', 'or', 'IN'),
    ('pl', 'pl', 'PL'), ('pt-BR', 'pt-BR', 'BR'), ('pt-PT', 'pt-PT', 'PT'),
    ('pa-IN', 'pa', 'IN'), ('ro', 'ro', 'RO'), ('ru', 'ru', 'RU'),
    ('sk', 'sk', 'SK'), ('sl-SI', 'sl', 'SI'), ('es-MX', 'es', 'MX'),
    ('es-ES', 'es', 'ES'), ('sv', 'sv', 'SE'), ('ta-IN', 'ta', 'IN'),
    ('te-IN', 'te', 'IN'), ('th', 'th', 'TH'), ('tr', 'tr', 'TR'),
    ('uk', 'uk', 'UA'), ('ur-PK', 'ur', 'PK'), ('vi', 'vi', 'VN'),
)
SMOKE = ('de-DE', 'ar-SA', 'ja')
RTL = frozenset(('ar', 'he', 'ur'))
# Multiple Store regions of one shipped UI language intentionally reuse ONE
# native capture, but their marketing copy remains separate per Store locale.
PREFERRED = {'en': 'en-US', 'fr': 'fr-FR', 'es': 'es-ES'}


def primary_apple_language(readback: str) -> str:
    """Parse `defaults read -g AppleLanguages` as an array, not a substring.

    `defaults` emits old-style plist syntax, including quoted script subtags.
    An English fallback in the second slot must not pass for an English OS.
    """
    token = r'(?:"[A-Za-z0-9-]+"|[A-Za-z0-9-]+)'
    if type(readback) is not str or not re.fullmatch(
            rf'\s*\(\s*(?:{token}\s*(?:,\s*{token}\s*)*)?\)\s*', readback):
        raise ValueError('Malformed simulator-global AppleLanguages array readback')
    languages = [part.strip().strip('"') for part in readback.strip()[1:-1].split(',')]
    if not languages or not languages[0]:
        raise ValueError('Empty simulator-global AppleLanguages array readback')
    return languages[0]


def apple_locale(language: str, region: str) -> str:
    # pt-BR and pt-PT are separate shipped .lproj names, but an iOS locale
    # identifier is pt_BR / pt_PT, not pt_BR_BR / pt_PT_PT.
    base = language.split('-')[0] if language.startswith('pt-') else language.replace('-', '_')
    return base + '_' + region

LOCALES = {store: {'store_locale': store, 'language': language,
                   'region': region, 'apple_locale': apple_locale(language, region),
                   'rtl': language in RTL}
           for store, language, region in ROWS}


def validate() -> dict:
    import ast
    metadata = ast.parse((ROOT / 'scripts/store/metadata_texts.py').read_text(encoding='utf-8'))
    store_list = next(ast.literal_eval(node.value) for node in metadata.body
                      if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'APPLE_LOCALES' for t in node.targets))
    catalog = json.loads((ROOT / 'PhotoMaid/Resources/Localizable.xcstrings').read_text(encoding='utf-8'))
    shipped = set(next(iter(catalog['strings'].values()))['localizations'])
    # Read the literal project setting; a catalog key alone does not enable its app localization.
    project = (ROOT / 'project.yml').read_text(encoding='utf-8')
    match = re.search(r'^\s*CFBundleLocalizations: \[([^]]+)\]', project, re.M)
    if not match:
        raise ValueError('Missing CFBundleLocalizations in release project')
    bundle = set(part.strip() for part in match.group(1).split(','))
    if not (len(store_list) == len(set(store_list)) == len(ROWS) == len(LOCALES) == 50
            and set(store_list) == set(LOCALES) and len(bundle) == len(shipped) == 45
            and bundle == shipped == {row[1] for row in ROWS}
            and all(re.fullmatch(r'[A-Z]{2}', row[2]) for row in ROWS)):
        raise ValueError('50 Store/45 shipped UI languages or explicit regions disagree')
    if any(LOCALES[locale]['language'] not in shipped for locale in SMOKE):
        raise ValueError('Smoke locale not shipped')
    return {'status': 'PASS', 'store_locales': len(LOCALES), 'ui_languages': len(shipped),
            'smoke': list(SMOKE), 'rtl_store_locales': [store for store in store_list if LOCALES[store]['rtl']]}


def resolve(locale: str) -> dict:
    if locale not in LOCALES:
        raise ValueError('Unknown or noncanonical Store locale: ' + repr(locale))
    return LOCALES[locale]


def plan(batch: str) -> dict:
    if batch == 'all':
        selected = tuple(LOCALES)
    else:
        selected = tuple(batch.split(','))
        if not selected or len(set(selected)) != len(selected) or any(store not in LOCALES for store in selected):
            raise ValueError('Comma-separated canonical Store locales, without duplicates, or all required')
    # Preserve the exact metadata Store order so manifests/matrices are reproducible.
    import ast
    metadata = ast.parse((ROOT / 'scripts/store/metadata_texts.py').read_text(encoding='utf-8'))
    store_order = next(ast.literal_eval(node.value) for node in metadata.body
                       if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'APPLE_LOCALES' for t in node.targets))
    if batch == 'all':
        selected = tuple(store_order)
    grouped = {}
    for store in selected:
        grouped.setdefault(resolve(store)['language'], []).append(store)
    capture = []
    for language, stores in grouped.items():
        representative = PREFERRED.get(language) if PREFERRED.get(language) in stores else stores[0]
        capture.append({**resolve(representative), 'store_locales': stores})
    if batch == 'all' and (len(capture) != 45 or sum(map(len, grouped.values())) != 50):
        raise ValueError('Full plan must contain exactly 45 UI captures and 50 distinct Store records')
    # Eight jobs in full mode: five groups of six, then three groups of five.
    sizes = [6, 6, 6, 6, 6, 5, 5, 5] if batch == 'all' else [6] * ((len(capture) + 5) // 6)
    shards, start = [], 0
    for size in sizes:
        if start < len(capture):
            shards.append(capture[start:start + size])
            start += size
    if batch == 'all' and (len(shards) != 8 or [len(s) for s in shards] != [6, 6, 6, 6, 6, 5, 5, 5]):
        raise ValueError('Wrong bounded macOS shard partition')
    return {'include': [{'shard': index + 1, 'captures': rows} for index, rows in enumerate(shards)]}


def main(argv: list[str]) -> int:
    try:
        if len(argv) == 1 and argv[0] == 'check':
            result = validate()
        elif len(argv) == 2 and argv[0] == 'plan':
            validate()
            result = plan(argv[1])
        elif len(argv) == 2 and argv[0] == 'resolve':
            validate()
            result = resolve(argv[1])
        else:
            raise ValueError('Usage: concept_a_locales.py check | plan all|de-DE,ar-SA,ja | resolve LOCALE')
    except (ValueError, OSError, KeyError) as error:
        print(str(error), file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, separators=(',', ':')))
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
