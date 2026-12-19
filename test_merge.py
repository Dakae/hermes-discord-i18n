"""Self-contained tests for the offline merge engine (merge.py)."""

import copy
import unittest

from merge import merge


def make_template():
    return {
        "locale": "en",
        "language": "English",
        "commands": {
            "model": {
                "description": "View or change the current AI model",
                "options": {
                    "name": (
                        "Model name to switch to; leave empty to show the "
                        "current model"
                    )
                },
            },
            "new": {"description": "Start a new conversation"},
        },
    }


def make_commands():
    return [
        {
            "id": "1",
            "name": "model",
            "description": "View or change the current AI model",
            "type": 1,
            "options": [
                {
                    "type": 3,
                    "name": "name",
                    "description": (
                        "Model name to switch to; leave empty to show the "
                        "current model"
                    ),
                    "required": False,
                }
            ],
            "extra_metadata": {"keep": True},
        },
        {
            "id": "2",
            "name": "new",
            "description": "Start a new conversation",
            "type": 1,
        },
        {
            "id": "3",
            "name": "qwen",
            "description": "Personal qwen command",
            "type": 1,
            "options": [
                {
                    "type": 3,
                    "name": "prompt",
                    "description": "Prompt text",
                }
            ],
        },
    ]


def make_ko_pack():
    return {
        "locale": "ko",
        "language": "한국어",
        "commands": {
            "model": {
                "description": "현재 AI 모델 확인 또는 변경",
                "options": {
                    "name": "변경할 모델 이름. 비워 두면 현재 모델 표시"
                },
            },
            "new": {"description": "새 대화 시작"},
        },
    }


def make_ja_pack():
    return {
        "locale": "ja",
        "language": "日本語",
        "commands": {
            "model": {"description": "現在のAIモデルを確認・変更"},
            "new": {"description": "新しい会話を開始"},
        },
    }


class MergeStage1Tests(unittest.TestCase):
    def test_stage1_acceptance_and_idempotency(self):
        commands = make_commands()
        template = make_template()
        packs = [make_ko_pack(), make_ja_pack()]

        result, changes, warnings = merge(commands, template, packs)

        self.assertEqual(warnings, [])
        self.assertEqual(
            changes,
            [
                "ko:model.description",
                "ko:model.options.name",
                "ko:new.description",
                "ja:model.description",
                "ja:new.description",
            ],
        )

        model, new, qwen = result
        self.assertEqual(
            model["description_localizations"],
            {
                "ko": "현재 AI 모델 확인 또는 변경",
                "ja": "現在のAIモデルを確認・変更",
            },
        )
        self.assertEqual(
            model["options"][0]["description_localizations"],
            {"ko": "변경할 모델 이름. 비워 두면 현재 모델 표시"},
        )
        self.assertEqual(
            new["description_localizations"],
            {"ko": "새 대화 시작", "ja": "新しい会話を開始"},
        )
        # Personal command is untouched: no localizations, no drift warnings.
        self.assertNotIn("description_localizations", qwen)
        self.assertNotIn("description_localizations", qwen["options"][0])

        # Second run has zero changes and no warnings.
        second, second_changes, second_warnings = merge(
            result, template, packs
        )
        self.assertEqual(second_changes, [])
        self.assertEqual(second_warnings, [])
        self.assertEqual(second, result)

    def test_inputs_not_mutated_and_output_deep_copied(self):
        commands = make_commands()
        template = make_template()
        packs = [make_ko_pack(), make_ja_pack()]
        original_commands = copy.deepcopy(commands)
        original_template = copy.deepcopy(template)
        original_packs = copy.deepcopy(packs)

        result, _, _ = merge(commands, template, packs)

        self.assertEqual(commands, original_commands)
        self.assertEqual(template, original_template)
        self.assertEqual(packs, original_packs)
        self.assertIsNot(result, commands)
        self.assertIsNot(result[0], commands[0])
        self.assertIsNot(result[0]["options"][0], commands[0]["options"][0])
        self.assertIsNot(
            result[0]["options"], commands[0]["options"]
        )
        self.assertEqual(result[0]["extra_metadata"], {"keep": True})

    def test_nested_and_flat_subcommand_paths(self):
        commands = [
            {
                "name": "settings",
                "description": "Settings",
                "type": 1,
                "options": [
                    {
                        "type": 1,
                        "name": "language",
                        "description": "Language settings",
                        "options": [
                            {
                                "type": 3,
                                "name": "code",
                                "description": "Language code",
                            }
                        ],
                    },
                    {
                        "type": 2,
                        "name": "advanced",
                        "description": "Advanced",
                        "options": [
                            {
                                "type": 1,
                                "name": "reset",
                                "description": "Reset settings",
                                "options": [
                                    {
                                        "type": 3,
                                        "name": "scope",
                                        "description": "Reset scope",
                                    }
                                ],
                            }
                        ],
                    },
                ],
            }
        ]
        template = {
            "locale": "en",
            "commands": {
                "settings": {
                    "description": "Settings",
                    "options": {
                        "language": {
                            "description": "Language settings",
                            "options": {"code": "Language code"},
                        },
                        "advanced": {
                            "description": "Advanced",
                            "options": {
                                "reset": {
                                    "description": "Reset settings",
                                    "options": {"scope": "Reset scope"},
                                }
                            },
                        },
                    },
                }
            },
        }
        ko = {
            "locale": "ko",
            "commands": {
                "settings": {
                    "description": "설정",
                    "options": {
                        "language": {
                            "description": "언어 설정",
                            "options": {"code": "언어 코드"},
                        },
                        "advanced": {
                            "description": "고급",
                            "options": {
                                "reset": {
                                    "description": "설정 초기화",
                                    "options": {"scope": "초기화 범위"},
                                }
                            },
                        },
                    },
                }
            },
        }
        ja = {
            "locale": "ja",
            "commands": {
                "settings": {
                    "description": "設定",
                    "options": {
                        "language": {"description": "言語設定"},
                        "language/code": "言語コード",
                        "advanced/reset": {"description": "設定をリセット"},
                        "advanced/reset/scope": "リセット範囲",
                    },
                }
            },
        }

        result, changes, warnings = merge(commands, template, [ko, ja])

        self.assertEqual(warnings, [])
        self.assertEqual(
            changes,
            [
                "ko:settings.description",
                "ko:settings.options.language",
                "ko:settings.options.language/code",
                "ko:settings.options.advanced",
                "ko:settings.options.advanced/reset",
                "ko:settings.options.advanced/reset/scope",
                "ja:settings.description",
                "ja:settings.options.language",
                "ja:settings.options.language/code",
                "ja:settings.options.advanced/reset",
                "ja:settings.options.advanced/reset/scope",
            ],
        )

        settings = result[0]
        self.assertEqual(
            settings["description_localizations"],
            {"ko": "설정", "ja": "設定"},
        )
        language, advanced = settings["options"]
        self.assertEqual(
            language["description_localizations"],
            {"ko": "언어 설정", "ja": "言語設定"},
        )
        self.assertEqual(
            language["options"][0]["description_localizations"],
            {"ko": "언어 코드", "ja": "言語コード"},
        )
        self.assertEqual(
            advanced["description_localizations"], {"ko": "고급"}
        )
        reset = advanced["options"][0]
        self.assertEqual(
            reset["description_localizations"],
            {"ko": "설정 초기화", "ja": "設定をリセット"},
        )
        self.assertEqual(
            reset["options"][0]["description_localizations"],
            {"ko": "초기화 범위", "ja": "リセット範囲"},
        )

        # Nested idempotency.
        _, again_changes, again_warnings = merge(
            result, template, [ko, ja]
        )
        self.assertEqual(again_changes, [])
        self.assertEqual(again_warnings, [])

    def test_matching_by_name_and_order_preserved(self):
        template = {
            "locale": "en",
            "commands": {
                "model": {
                    "description": "Model",
                    "options": {
                        "name": "Name",
                        "temperature": "Temperature",
                    },
                },
                "new": {"description": "New"},
            },
        }
        # Commands and options deliberately reordered relative to template.
        commands = [
            {"name": "new", "description": "New", "type": 1},
            {
                "name": "model",
                "description": "Model",
                "type": 1,
                "options": [
                    {
                        "type": 4,
                        "name": "temperature",
                        "description": "Temperature",
                    },
                    {
                        "type": 3,
                        "name": "name",
                        "description": "Name",
                    },
                ],
            },
        ]
        pack = {
            "locale": "ko",
            "commands": {
                "model": {
                    "description": "모델",
                    "options": {
                        "name": "이름",
                        "temperature": "온도",
                    },
                },
                "new": {"description": "새로 만들기"},
            },
        }

        result, changes, warnings = merge(commands, template, [pack])

        self.assertEqual(warnings, [])
        self.assertEqual([c["name"] for c in result], ["new", "model"])
        self.assertEqual(
            [o["name"] for o in result[1]["options"]],
            ["temperature", "name"],
        )
        self.assertEqual(
            result[0]["description_localizations"], {"ko": "새로 만들기"}
        )
        self.assertEqual(
            result[1]["description_localizations"], {"ko": "모델"}
        )
        self.assertEqual(
            result[1]["options"][0]["description_localizations"],
            {"ko": "온도"},
        )
        self.assertEqual(
            result[1]["options"][1]["description_localizations"],
            {"ko": "이름"},
        )
        self.assertEqual(
            changes,
            [
                "ko:new.description",
                "ko:model.description",
                "ko:model.options.temperature",
                "ko:model.options.name",
            ],
        )


class MergeDriftAndConflictTests(unittest.TestCase):
    def test_source_drift_skipped_with_warning(self):
        template = {
            "locale": "en",
            "commands": {
                "model": {
                    "description": "Model v1",
                    "options": {"name": "Name v1"},
                },
                "config": {
                    "description": "Config",
                    "options": {
                        "key": "Key v1",
                        "value": "Value v1",
                    },
                },
                "new": {"description": "New"},
            },
        }
        commands = [
            {
                "name": "model",
                "description": "Model v2",  # drifted
                "type": 1,
                "description_localizations": {"fr": "Modèle"},
                "options": [
                    {
                        "type": 3,
                        "name": "name",
                        "description": "Name v1",  # matches
                    }
                ],
            },
            {
                "name": "config",
                "description": "Config",  # matches
                "type": 1,
                "options": [
                    {
                        "type": 3,
                        "name": "key",
                        "description": "Key v2",  # drifted
                    },
                    {
                        "type": 3,
                        "name": "value",
                        "description": "Value v1",  # matches
                    },
                ],
            },
            {"name": "new", "description": "New", "type": 1},
        ]
        pack = {
            "locale": "ko",
            "commands": {
                "model": {
                    "description": "모델",
                    "options": {"name": "이름"},
                },
                "config": {
                    "description": "설정",
                    "options": {"key": "키", "value": "값"},
                },
                "new": {"description": "새 대화"},
            },
        }

        result, changes, warnings = merge(commands, template, [pack])

        self.assertEqual(
            changes,
            [
                "ko:model.options.name",
                "ko:config.description",
                "ko:config.options.value",
                "ko:new.description",
            ],
        )
        self.assertEqual(len(warnings), 2)
        self.assertTrue(
            any(
                "ko:model.description" in w and "source drift" in w
                for w in warnings
            )
        )
        self.assertTrue(
            any(
                "ko:config.options.key" in w and "source drift" in w
                for w in warnings
            )
        )

        model, config, new = result
        self.assertEqual(
            model["description_localizations"], {"fr": "Modèle"}
        )
        self.assertNotIn(
            "ko", model["description_localizations"]
        )
        self.assertEqual(
            model["options"][0]["description_localizations"],
            {"ko": "이름"},
        )
        self.assertEqual(
            config["description_localizations"], {"ko": "설정"}
        )
        key_opt, value_opt = config["options"]
        self.assertNotIn("description_localizations", key_opt)
        self.assertEqual(
            value_opt["description_localizations"], {"ko": "값"}
        )
        self.assertEqual(
            new["description_localizations"], {"ko": "새 대화"}
        )

    def test_manual_translation_preserved_and_conflict_warned(self):
        template = make_template()
        commands = make_commands()
        commands[0]["description_localizations"] = {"ko": "수동 모델"}
        commands[0]["options"][0]["description_localizations"] = {
            "ko": "수동 이름"
        }
        commands[1]["description_localizations"] = {"ko": "새 대화 시작"}

        result, changes, warnings = merge(
            commands, template, [make_ko_pack()]
        )

        self.assertEqual(changes, [])
        self.assertEqual(len(warnings), 2)
        self.assertTrue(
            any("ko:model.description" in w and "conflict" in w for w in warnings)
        )
        self.assertTrue(
            any(
                "ko:model.options.name" in w and "conflict" in w
                for w in warnings
            )
        )
        self.assertFalse(
            any("ko:new.description" in w for w in warnings)
        )

        model, new, _ = result
        self.assertEqual(
            model["description_localizations"], {"ko": "수동 모델"}
        )
        self.assertEqual(
            model["options"][0]["description_localizations"],
            {"ko": "수동 이름"},
        )
        self.assertEqual(
            new["description_localizations"], {"ko": "새 대화 시작"}
        )

    def test_pack_conflict_keeps_first_and_warns(self):
        template = make_template()
        commands = make_commands()
        pack1 = {
            "locale": "ko",
            "commands": {
                "model": {
                    "description": "모델 하나",
                    "options": {"name": "이름 하나"},
                },
                "new": {"description": "새 대화"},
            },
        }
        pack2 = {
            "locale": "ko",
            "commands": {
                "model": {
                    "description": "모델 둘",
                    "options": {"name": "이름 하나"},
                },
                "new": {"description": "새 대화"},
            },
        }

        result, changes, warnings = merge(
            commands, template, [pack1, pack2]
        )

        self.assertEqual(
            changes,
            [
                "ko:model.description",
                "ko:model.options.name",
                "ko:new.description",
            ],
        )
        self.assertEqual(len(warnings), 1)
        self.assertIn("ko:model.description", warnings[0])
        self.assertIn("conflict", warnings[0])

        model, new, _ = result
        self.assertEqual(
            model["description_localizations"], {"ko": "모델 하나"}
        )
        self.assertEqual(
            model["options"][0]["description_localizations"],
            {"ko": "이름 하나"},
        )
        self.assertEqual(
            new["description_localizations"], {"ko": "새 대화"}
        )


class MergeScopeAndUnknownTests(unittest.TestCase):
    def test_guild_command_does_not_shadow_global(self):
        guild = dict(name='new', description='New', guild_id='synthetic', type=1)
        source = dict(name='new', description='New')
        template = {'commands': {'new': {'description': 'New'}}}
        pack = {'locale': 'ko', 'commands': {'new': {'description': '새 대화'}}}
        result, changes, _ = merge([guild, source], template, [pack])
        self.assertEqual(result[0], guild)
        self.assertEqual(result[1]['description_localizations'], {'ko': '새 대화'})
        self.assertEqual(len(changes), 1)

    def test_only_type1_and_missing_type_defaults_to_1(self):
        template = {
            "locale": "en",
            "commands": {
                "ping": {"description": "Ping"},
                "useronly": {"description": "User only"},
                "new": {"description": "New"},
            },
        }
        commands = [
            {"name": "ping", "description": "Ping"},  # type missing -> 1
            {"name": "useronly", "description": "User only", "type": 2},
            {"name": "new", "description": "New", "type": 1},
        ]
        pack = {
            "locale": "ko",
            "commands": {
                "ping": {"description": "핑"},
                "useronly": {"description": "사용자 전용"},
                "new": {"description": "새 대화"},
            },
        }

        result, changes, warnings = merge(commands, template, [pack])

        self.assertEqual(warnings, [])
        self.assertEqual(
            changes, ["ko:ping.description", "ko:new.description"]
        )
        ping, useronly, new = result
        self.assertEqual(ping["description_localizations"], {"ko": "핑"})
        self.assertNotIn("description_localizations", useronly)
        self.assertEqual(new["description_localizations"], {"ko": "새 대화"})

    def test_unknowns_preserved_and_unmatched_pack_entries_ignored(self):
        template = {
            "locale": "en",
            "commands": {
                "model": {
                    "description": "Model",
                    "options": {"name": "Name"},
                }
            },
        }
        commands = [
            {
                "name": "model",
                "description": "Model",
                "type": 1,
                "permissions": [{"id": "x"}],
                "options": [
                    {
                        "type": 3,
                        "name": "name",
                        "description": "Name",
                    },
                    {
                        "type": 3,
                        "name": "extra",
                        "description": "Extra",
                        "description_localizations": {"de": "Extra DE"},
                    },
                ],
            }
        ]
        pack = {
            "locale": "ko",
            "commands": {
                "model": {
                    "description": "모델",
                    "options": {
                        "name": "이름",
                        "extra": "엑스트라",  # exists, but absent from template
                        "ghost": "유령",  # not in command
                    },
                },
                "ghostcmd": {"description": "유령 명령"},
            },
        }

        result, changes, warnings = merge(commands, template, [pack])

        self.assertEqual(warnings, [])
        self.assertEqual(
            changes,
            ["ko:model.description", "ko:model.options.name"],
        )
        model = result[0]
        self.assertEqual(
            model["description_localizations"], {"ko": "모델"}
        )
        self.assertEqual(model["permissions"], [{"id": "x"}])
        name_opt, extra_opt = model["options"]
        self.assertEqual(
            name_opt["description_localizations"], {"ko": "이름"}
        )
        # Option not present in the template is left untouched.
        self.assertEqual(
            extra_opt["description_localizations"], {"de": "Extra DE"}
        )


if __name__ == "__main__":
    unittest.main()
