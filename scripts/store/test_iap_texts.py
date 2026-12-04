#!/usr/bin/env python3
"""Offline acceptance checks for GaleriQ Pro IAP copy and the dispatch guard."""
import pathlib
import re
import unittest

import metadata_texts as store

ROOT = pathlib.Path(__file__).resolve().parents[2]


class IAPTextsTests(unittest.TestCase):
    def test_exact_product_name_and_50_locales(self):
        self.assertEqual(store.IAP_ID, "com.mrdevn4ever.photomaid.pro")
        self.assertEqual(store.IAP_NAME, "GaleriQ Pro")
        self.assertEqual(len(store.IAP), 50)
        self.assertEqual(set(store.IAP), set(store.APPLE_LOCALES))
        self.assertEqual(len(store.IAP_NAME), 11)
        self.assertTrue(all(0 < len(text) <= 55 for text in store.IAP.values()))

    def test_all_copy_is_price_and_free_word_neutral(self):
        forbidden = re.compile(r"free|gr[aá]tis|kostenlos|kostenfrei|frei|libre|livre|gratuit|\d|[€$£%]", re.I)
        for locale, text in store.IAP.items():
            with self.subTest(locale=locale):
                self.assertIsNone(forbidden.search(text))
                self.assertNotIn("|", text)
                self.assertEqual(text, text.strip())
        self.assertEqual(store.IAP["en-US"], "No ads, unlimited deletes, vault folders without videos")
        self.assertNotEqual(store.IAP["es-ES"], store.IAP["es-MX"])
        self.assertNotEqual(store.IAP["zh-Hans"], store.IAP["zh-Hant"])

    def test_generator_matches_exact_50_row_deploy_file(self):
        generated = store.iap_markdown()
        actual = (ROOT / "app-store/metadata/iap-pro.md").read_text(encoding="utf-8")
        self.assertEqual(actual, generated)
        rows = [line.split(" | ") for line in generated.splitlines() if line.startswith("| ") and line[2:3].islower()]
        self.assertEqual(len(rows), 50)
        self.assertEqual([row[0][2:] for row in rows], store.APPLE_LOCALES)
        self.assertTrue(all(row[1] == store.IAP_NAME for row in rows))
        self.assertEqual(store.expected_tree()["iap-pro.md"], actual)

    def test_validation_rejects_forbidden_words_price_and_bad_length(self):
        original = store.IAP["en-US"]
        for invalid in ["freely", "free", "gratis", "grátis", "kostenlos", "werbefrei",
                        "libre", "livre", "gratuit", "0.99", "€", "£", "10%",
                        "discount", "rabatt", "sconto", "No ads, " + "x" * 56, " "]:
            with self.subTest(invalid=invalid):
                try:
                    store.IAP["en-US"] = invalid
                    self.assertTrue(any("IAP en-US:" in error for error in store.check()))
                finally:
                    store.IAP["en-US"] = original

    def test_validation_rejects_missing_locale_or_wrong_name(self):
        original = store.IAP.pop("en-US")
        try:
            self.assertTrue(any("IAP: Sprachen passen nicht" in error for error in store.check()))
        finally:
            store.IAP["en-US"] = original
        original_name = store.IAP_NAME
        try:
            store.IAP_NAME = "PhotoMaid Pro"
            self.assertTrue(any("IAP: Produkt-ID oder Anzeigename ungültig" in error for error in store.check()))
        finally:
            store.IAP_NAME = original_name

    def test_dispatch_is_exclusive_and_confirmed(self):
        workflow = (ROOT / ".github/workflows/testflight.yml").read_text(encoding="utf-8")
        self.assertIn("options: [testflight, store-texts, iap-texts, store-screenshots]", workflow)
        self.assertIn("if: inputs.task == 'testflight'", workflow)
        self.assertIn("if: inputs.task == 'store-texts'", workflow)
        iap_job = workflow.split("\n  iap-texts:\n", 1)[1].split("\n  store-screenshots:\n", 1)[0]
        self.assertIn("if: inputs.task == 'iap-texts'", iap_job)
        self.assertIn('if [ "$CONFIRM_UPLOAD" != "IAP" ]', iap_job)
        self.assertIn("PM_CONFIRM_IAP_UPLOAD: ${{ inputs.confirm_upload }}", iap_job)
        self.assertIn("run: fastlane ios iap_texts", iap_job)
        self.assertNotIn("fastlane ios beta", iap_job)
        self.assertNotIn("fastlane ios store_metadata", iap_job)
        screenshots_job = workflow.split("\n  store-screenshots:\n", 1)[1]
        self.assertIn("if: inputs.task == 'store-screenshots'", screenshots_job)
        self.assertIn('if [ "$CONFIRM_UPLOAD" != "BILDER" ]', screenshots_job)
        self.assertIn("PM_CONFIRM_SCREENSHOT_UPLOAD: ${{ inputs.confirm_upload }}", screenshots_job)
        checkout = screenshots_job.split("          sparse-checkout: |\n", 1)[1].split("\n      - name:", 1)[0]
        self.assertEqual(set(checkout.split()), {
            "app-store/metadata", "app-store/screenshots", "docs/review", "scripts/store", "fastlane"
        })
        self.assertIn("run: fastlane ios store_screenshots", screenshots_job)
        self.assertNotIn("fastlane ios beta", screenshots_job)
        self.assertNotIn("fastlane ios store_metadata", screenshots_job)


if __name__ == "__main__":
    unittest.main()
