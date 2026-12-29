# Copyright (C) 2026 Jürgen Herrmann
# SPDX-License-Identifier: GPL-2.0-only

"""Official texts that this updater did not install itself, and skipping the user's own edit."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from freedi_updater.config import RuntimePaths
from freedi_updater.git_source import ManifestMacro, ModelManifest, SourceError, _download_text
from freedi_updater.updater import UpdaterService

OLD = "[gcode_macro A]\ngcode:\n    G28\n"
NEW = "[gcode_macro A]\ngcode:\n    G28 X\n"
OWN = "[gcode_macro A]\ngcode:\n    G28 Y\n"


class OfficialTextTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.cfg = base / "macros.cfg"
        (base / "freedi.cfg").write_text("printer_model: q1_pro\n", encoding="utf-8")
        self.service = UpdaterService(
            RuntimePaths(
                freedi_cfg=base / "freedi.cfg",
                macros_cfg=self.cfg,
                backup_dir=base / "backups",
                temp_dir=base / "tmp",
                config_dir=base / "conf",
            )
        )
        sha = self.service._sha256
        macro = ManifestMacro("A", "a.macro", "2", sha(NEW), previous_checksums=(sha(OLD),))
        for name, value in (
            ("fetch_manifest", ModelManifest(macros=[macro])),
            ("fetch_macro_json", {"section_text": NEW}),
        ):
            patcher = patch(f"freedi_updater.updater.{name}", return_value=value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def scan(self, text: str):
        self.cfg.write_text(text, encoding="utf-8")
        return self.service.scan()

    def test_older_official_text_is_offered_without_warning(self) -> None:
        self.scan(NEW)
        found = self.scan(OLD).modified
        self.assertEqual([(m["name"], m["local_modified"]) for m in found], [("A", False)])

    def test_own_edit_of_the_current_version_can_be_skipped(self) -> None:
        self.scan(NEW)
        result = self.scan(OWN)
        self.assertTrue(result.modified[0]["local_modified"])
        self.service.apply(result.scan_id, [{"name": "A", "action": "skip"}])
        self.assertEqual(self.service.scan().modified, [])
        self.assertEqual(self.cfg.read_text(encoding="utf-8"), OWN)

    def test_skip_is_kept_after_going_back_to_an_older_official_text(self) -> None:
        self.scan(NEW)
        result = self.scan(OLD)
        self.service.apply(result.scan_id, [{"name": "A", "action": "skip"}])
        self.assertEqual(self.service.scan().modified, [])

    @unittest.skipIf(os.name == "nt", "POSIX file modes")
    def test_apply_keeps_the_file_mode(self) -> None:
        result = self.scan(OLD)
        self.cfg.chmod(0o644)
        self.service.apply(result.scan_id, [{"name": "A", "action": "update"}])
        self.assertEqual(self.cfg.stat().st_mode & 0o777, 0o644)

    def test_full_disk_leaves_no_temporary_file(self) -> None:
        result = self.scan(OLD)
        with patch("freedi_updater.updater.os.fsync", side_effect=OSError(28, "full")):
            with self.assertRaises(ValueError):
                self.service.apply(result.scan_id, [{"name": "A", "action": "update"}])
        self.assertEqual(list(self.cfg.parent.glob("tmp?*")), [])
        self.assertEqual(self.cfg.read_text(encoding="utf-8"), OLD)

    def test_timeout_is_a_network_error(self) -> None:
        with patch("freedi_updater.git_source.request.urlopen", side_effect=TimeoutError("slow")):
            with patch("freedi_updater.git_source.time.sleep"):
                with self.assertRaises(SourceError):
                    _download_text("https://example.invalid/x")
