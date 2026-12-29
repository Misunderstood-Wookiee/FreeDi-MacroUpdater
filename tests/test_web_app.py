# Copyright (C) 2026 Jürgen Herrmann
# SPDX-License-Identifier: GPL-2.0-only

"""Which macros the web page ticks and what "Apply" sends (needs Node.js)."""

import json
import shutil
import subprocess
import unittest
from pathlib import Path

HARNESS = Path(__file__).with_name("web_harness.js")
NODE = shutil.which("node")


@unittest.skipIf(NODE is None, "Node.js is not installed")
class WebSelectionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        done = subprocess.run(
            [str(NODE), str(HARNESS)], capture_output=True, encoding="utf-8", timeout=60
        )
        if done.returncode != 0:
            raise AssertionError(done.stderr)
        cls.page = json.loads(done.stdout)

    def test_own_edit_is_not_ticked_and_nothing_is_sent_for_it(self) -> None:
        self.assertTrue(self.page["initialOfficialChecked"])
        self.assertEqual(self.page["initial"]["checked"], [False, False])
        self.assertEqual(self.page["initial"]["updates"], {"official": "update", "fresh": "add"})
        self.assertEqual(self.page["initial"]["count"], "2")

    def test_own_edit_says_why_it_is_not_ticked(self) -> None:
        self.assertIn("macro.ownEditHint", self.page["ownTexts"])
        self.assertNotIn("macro.selectionHint", self.page["ownTexts"])
        self.assertIn("macro.selectionHint", self.page["officialTexts"])

    def test_own_edit_is_replaced_only_while_ticked(self) -> None:
        self.assertEqual(self.page["replaceTicked"]["updates"]["own"], "update")
        self.assertEqual(self.page["replaceTicked"]["count"], "3")
        self.assertNotIn("own", self.page["replaceUnticked"]["updates"])
        self.assertEqual(self.page["replaceUnticked"]["count"], "2")

    def test_own_edit_is_skipped_only_on_request(self) -> None:
        self.assertEqual(self.page["keepTicked"]["updates"]["own"], "skip")
        self.assertEqual(self.page["keepTicked"]["count"], "2")
        self.assertNotIn("own", self.page["keepUnticked"]["updates"])

    def test_replace_and_keep_exclude_each_other(self) -> None:
        self.assertEqual(self.page["replaceAfterKeep"]["checked"], [True, False])
        self.assertEqual(self.page["replaceAfterKeep"]["updates"]["own"], "update")
        self.assertEqual(self.page["keepAfterReplace"]["checked"], [False, True])
        self.assertEqual(self.page["keepAfterReplace"]["updates"]["own"], "skip")

    def test_unticking_an_official_change_still_skips_it(self) -> None:
        self.assertEqual(
            self.page["officialUnticked"]["updates"], {"official": "skip", "fresh": "add"}
        )

    def test_new_macro_has_its_own_hint_and_unticking_skips_it(self) -> None:
        self.assertIn("macro.addHint", self.page["freshTexts"])
        self.assertNotIn("macro.selectionHint", self.page["freshTexts"])
        self.assertEqual(self.page["freshUnticked"]["updates"]["fresh"], "skip")
