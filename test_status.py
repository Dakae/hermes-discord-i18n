"""Tests for the offline status command using synthetic fixtures only."""

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from i18n import ROOT, status
from merge import merge


EXPECTED = {
    "eligible": 8,
    "matching": 3,
    "pending": 2,
    "untranslated": 1,
    "conflicts": 1,
    "drift": 1,
}


def make_template():
    return {
        "locale": "en",
        "language": "English",
        "commands": {
            "model": {
                "description": "Model",
                "options": {
                    "name": "Model name",
                    "settings": {
                        "description": "Model settings",
                        "options": {"mode": "Model mode"},
                    },
                },
            },
            "new": {"description": "New"},
            "manual": {"description": "Manual"},
            "drifted": {"description": "Drifted old"},
            "plain": {"description": "Plain"},
            "guildonly": {"description": "Guild only"},
            "useronly": {"description": "User only"},
        },
    }


def make_pack():
    return {
        "locale": "ko",
        "language": "한국어",
        "commands": {
            "model": {
                "description": "모델",
                "options": {
                    "name": "이름",
                    "settings": {
                        "description": "모델 설정",
                        "options": {"mode": "모델 모드"},
                    },
                },
            },
            "new": {"description": "새 대화"},
            "manual": {"description": "수동 번역"},
            "drifted": {"description": "드리프트 번역"},
            "guildonly": {"description": "길드 전용"},
            "useronly": {"description": "사용자 전용"},
        },
    }


def make_flat_pack():
    return {
        "locale": "ko",
        "language": "한국어",
        "commands": {
            "model": {
                "description": "모델",
                "options": {
                    "name": "이름",
                    "settings": "모델 설정",
                    "settings/mode": "모델 모드",
                },
            },
            "new": {"description": "새 대화"},
            "manual": {"description": "수동 번역"},
            "drifted": {"description": "드리프트 번역"},
            "guildonly": {"description": "길드 전용"},
            "useronly": {"description": "사용자 전용"},
        },
    }


def make_commands():
    return [
        {
            "type": 1,
            "name": "model",
            "description": "Model",
            "description_localizations": {"ko": "모델"},
            "options": [
                {
                    "type": 1,
                    "name": "settings",
                    "description": "Model settings",
                    "description_localizations": {"ko": "모델 설정"},
                    "options": [
                        {
                            "type": 3,
                            "name": "mode",
                            "description": "Model mode",
                        }
                    ],
                },
                {
                    "type": 3,
                    "name": "name",
                    "description": "Model name",
                    "description_localizations": {"ko": "이름"},
                },
                {
                    "type": 3,
                    "name": "extra",
                    "description": "Extra option",
                    "description_localizations": {"ko": "추가"},
                },
            ],
        },
        {"type": 1, "name": "new", "description": "New"},
        {
            "type": 1,
            "name": "manual",
            "description": "Manual",
            "description_localizations": {"ko": "직접 번역"},
        },
        {
            "type": 1,
            "name": "drifted",
            "description": "Drifted new",
            "description_localizations": {"ko": "드리프트 번역"},
        },
        {"type": 1, "name": "plain", "description": "Plain"},
        {
            "type": 1,
            "name": "guildonly",
            "description": "Guild only",
            "guild_id": "synthetic-guild",
        },
        {"type": 2, "name": "useronly", "description": "User only"},
        {"type": 1, "name": "qwen", "description": "Personal command"},
    ]


class StatusTests(unittest.TestCase):
    def test_counts_all_categories(self):
        self.assertEqual(
            status(make_commands(), make_template(), make_pack()),
            EXPECTED,
        )

    def test_flat_and_nested_pack_paths_agree(self):
        self.assertEqual(
            status(make_commands(), make_template(), make_flat_pack()),
            EXPECTED,
        )

    def test_inputs_are_not_mutated(self):
        commands = make_commands()
        template = make_template()
        pack = make_pack()
        original = copy.deepcopy((commands, template, pack))

        status(commands, template, pack)

        self.assertEqual((commands, template, pack), original)

    def test_guild_and_non_template_duplicates_are_excluded(self):
        commands = make_commands()
        commands.append(
            {
                "type": 1,
                "name": "new",
                "description": "New",
                "guild_id": "synthetic-guild",
            }
        )
        commands.append({"type": 2, "name": "model", "description": "Model"})
        commands.append({"type": 1, "name": "ghost", "description": "Ghost"})

        self.assertEqual(status(commands, make_template(), make_pack()), EXPECTED)

    def test_status_tracks_merge_result(self):
        commands = make_commands()
        template = make_template()
        pack = make_pack()

        merged, changes, warnings = merge(commands, template, [pack])
        self.assertEqual(
            changes,
            ["ko:model.options.settings/mode", "ko:new.description"],
        )
        self.assertEqual(len(warnings), 2)

        self.assertEqual(
            status(merged, template, pack),
            {
                "eligible": 8,
                "matching": 5,
                "pending": 0,
                "untranslated": 1,
                "conflicts": 1,
                "drift": 1,
            },
        )

    def test_nested_option_paths_do_not_collide(self):
        template = {
            "locale": "en",
            "language": "English",
            "commands": {
                "settings": {
                    "description": "Settings",
                    "options": {
                        "group": {
                            "description": "Group",
                            "options": {"value": "Group value"},
                        }
                    },
                },
                "other": {
                    "description": "Other",
                    "options": {"value": "Other value"},
                },
            },
        }
        pack = {
            "locale": "ko",
            "language": "한국어",
            "commands": {
                "settings": {
                    "description": "설정",
                    "options": {
                        "group": "그룹",
                        "group/value": "그룹 값",
                    },
                },
                "other": {
                    "description": "기타",
                    "options": {"value": "다른 값"},
                },
            },
        }
        commands = [
            {
                "type": 1,
                "name": "settings",
                "description": "Settings",
                "description_localizations": {"ko": "설정"},
                "options": [
                    {
                        "type": 1,
                        "name": "group",
                        "description": "Group",
                        "description_localizations": {"ko": "그룹"},
                        "options": [
                            {
                                "type": 3,
                                "name": "value",
                                "description": "Group value",
                                "description_localizations": {"ko": "그룹 값"},
                            }
                        ],
                    }
                ],
            },
            {
                "type": 1,
                "name": "other",
                "description": "Other",
                "description_localizations": {"ko": "기타"},
                "options": [
                    {
                        "type": 3,
                        "name": "value",
                        "description": "Other value",
                    }
                ],
            },
        ]

        self.assertEqual(
            status(commands, template, pack),
            {
                "eligible": 5,
                "matching": 4,
                "pending": 1,
                "untranslated": 0,
                "conflicts": 0,
                "drift": 0,
            },
        )


class StatusCliTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.locales = self.root / "locales"
        self.locales.mkdir()
        (self.locales / "en.json").write_text(
            json.dumps(make_template(), ensure_ascii=False, indent=2),
            encoding="utf8",
        )
        (self.locales / "ko.json").write_text(
            json.dumps(make_flat_pack(), ensure_ascii=False, indent=2),
            encoding="utf8",
        )
        (self.locales / "fr.json").write_text(
            json.dumps(
                {
                    "locale": "fr",
                    "language": "Français",
                    "commands": {
                        "new": {"description": "Nouvelle conversation"}
                    },
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf8",
        )
        self.input = self.root / "commands.json"
        self.input.write_text(
            json.dumps(make_commands(), ensure_ascii=False, indent=2),
            encoding="utf8",
        )

    def snapshot(self):
        return {
            str(path.relative_to(self.root)): path.read_bytes()
            for path in sorted(self.root.rglob("*"))
            if path.is_file()
        }

    def run_cli(self, *args):
        return subprocess.run(
            [
                sys.executable,
                "-B",
                str(ROOT / "i18n.py"),
                "--locales",
                str(self.locales),
                *args,
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_status_cli_reports_counts_without_writing(self):
        before = self.snapshot()

        result = self.run_cli(
            "status", "ko", "--input", str(self.input)
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.strip().splitlines()
        self.assertEqual(lines[0], "ko 한국어")
        counts = {
            key: int(value)
            for key, value in (line.split(": ", 1) for line in lines[1:])
        }
        self.assertEqual(counts, EXPECTED)
        self.assertEqual(self.snapshot(), before)

    def test_status_cli_accepts_nested_pack(self):
        (self.locales / "ko.json").write_text(
            json.dumps(make_pack(), ensure_ascii=False, indent=2),
            encoding="utf8",
        )
        before = self.snapshot()

        result = self.run_cli(
            "status", "ko", "--input", str(self.input)
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("matching: 3", result.stdout)
        self.assertEqual(self.snapshot(), before)

    def test_status_cli_rejects_unknown_pack_without_writing(self):
        before = self.snapshot()

        result = self.run_cli("status", "xx", "--input", str(self.input))

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unknown translation pack", result.stderr)
        self.assertEqual(self.snapshot(), before)

    def test_status_cli_rejects_invalid_input_without_writing(self):
        self.input.write_text("{", encoding="utf8")
        before = self.snapshot()

        result = self.run_cli("status", "ko", "--input", str(self.input))

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("commands.json", result.stderr)
        self.assertEqual(self.snapshot(), before)


if __name__ == "__main__":
    unittest.main()
