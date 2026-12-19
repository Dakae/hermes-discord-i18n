"""Offline merge engine for Hermes Discord localization packs.

Standard library only.  The public API is:

    merge(commands, template, packs) -> (commands_copy, changes, warnings)

* ``commands`` is a list of Discord application command dicts (JSON shape).
* ``template`` is the English (``en``) pack dict: ``{"locale": "en",
  "commands": {...}}``.  It is the source of truth for the English text that
  translations were written against.
* ``packs`` is a list of locale pack dicts following PLAN.md.

The input objects are never mutated.  The returned command list is a deep copy
with only ``description_localizations`` entries added/updated.

Matching rules
--------------
* Only global slash commands are touched: ``type == 1``.  A missing ``type``
  defaults to ``1``; any other type is skipped.
* Commands and options are matched by name, never by list position.  Options
  are matched by their full slash-separated path, including subcommands and
  subcommand groups (for example ``settings/language/code``).
* A pack option key may itself be slash-separated and/or nested via
  ``{"description": ..., "options": {...}}`` dicts.
* Fields absent from the template are ignored (unknowns are preserved).
* Source drift (the command's current English ``description`` differs from the
  template's English text) skips the field and records a warning.
* Existing ``description_localizations`` entries are treated as manual
  translations: they are preserved, and a differing pack value produces a
  conflict warning.
* When several packs target the same locale/field with different values, the
  first pack wins and a conflict warning is recorded.

Change entries are strings of the form::

    <locale>:<command>.description
    <locale>:<command>.options.<slash/separated/option/path>

Warnings are strings containing the locale, field path, and reason (source
drift or conflict).
"""

import copy


def _field_label(command_name, option_path):
    """Return the human-readable path for a localizable field."""
    if not option_path:
        return "{}.description".format(command_name)
    return "{}.options.{}".format(command_name, "/".join(option_path))


def _flatten_pack_options(options, prefix=()):
    """Flatten a pack/template ``options`` mapping into {path_tuple: string}.

    Nested dict values may carry ``description`` and further ``options``.
    Slash-separated keys expand into path segments.
    """
    flat = {}
    if not isinstance(options, dict):
        return flat
    for key, value in options.items():
        if not isinstance(key, str):
            continue
        parts = tuple(part for part in key.split("/") if part)
        if not parts:
            continue
        path = prefix + parts
        if isinstance(value, str):
            flat[path] = value
        elif isinstance(value, dict):
            description = value.get("description")
            if isinstance(description, str):
                flat[path] = description
            nested = value.get("options")
            if isinstance(nested, dict):
                flat.update(_flatten_pack_options(nested, path))
    return flat


def _build_template_map(template):
    """Build {command_name: {option_path_tuple: english_string}}."""
    result = {}
    if not isinstance(template, dict):
        return result
    commands = template.get("commands")
    if not isinstance(commands, dict):
        return result
    for name, entry in commands.items():
        if not isinstance(name, str) or not isinstance(entry, dict):
            continue
        fields = {}
        description = entry.get("description")
        if isinstance(description, str):
            fields[()] = description
        fields.update(_flatten_pack_options(entry.get("options"), ()))
        result[name] = fields
    return result


def _collect_options(options, prefix=()):
    """Collect current command options as {full_path_tuple: option_dict}."""
    result = {}
    if not isinstance(options, list):
        return result
    for option in options:
        if not isinstance(option, dict):
            continue
        name = option.get("name")
        if not isinstance(name, str):
            continue
        path = prefix + (name,)
        result[path] = option
        nested = option.get("options")
        if isinstance(nested, list):
            result.update(_collect_options(nested, path))
    return result


def _apply_field(
    obj,
    translation,
    locale,
    command_name,
    option_path,
    template_fields,
    changes,
    warnings,
    applied,
):
    """Apply one translation to one command/option dict if it is safe."""
    # Unknown: not present in the English template.
    if option_path not in template_fields:
        return

    label = _field_label(command_name, option_path)
    prefix = "{}:{}".format(locale, label)

    # Source drift: translation was authored against different English text.
    expected_source = template_fields[option_path]
    if obj.get("description") != expected_source:
        warnings.append(
            "{} source drift: template description does not match command; "
            "translation skipped".format(prefix)
        )
        return

    applied_key = (locale, command_name, option_path)
    if applied_key in applied:
        if applied[applied_key] != translation:
            warnings.append(
                "{} conflict: multiple packs disagree; kept first "
                "translation".format(prefix)
            )
        return

    localizations = obj.get("description_localizations")
    if localizations is not None and not isinstance(localizations, dict):
        warnings.append(
            "{} conflict: existing description_localizations is not an "
            "object; preserved".format(prefix)
        )
        return

    if isinstance(localizations, dict) and locale in localizations:
        existing = localizations[locale]
        if existing == translation:
            applied[applied_key] = translation
            return
        warnings.append(
            "{} conflict: existing manual translation differs; preserved "
            "manual translation".format(prefix)
        )
        return

    if not isinstance(localizations, dict):
        localizations = {}
        obj["description_localizations"] = localizations
    localizations[locale] = translation
    applied[applied_key] = translation
    changes.append(prefix)


def merge(commands, template, packs):
    """Merge locale packs into Discord slash commands offline.

    Returns ``(deep_copied_commands, changes, warnings)``.
    """
    result = copy.deepcopy(commands)
    changes = []
    warnings = []
    applied = {}

    template_map = _build_template_map(template)

    if not isinstance(result, list):
        return result, changes, warnings

    for pack in packs if isinstance(packs, (list, tuple)) else []:
        if not isinstance(pack, dict):
            continue
        locale = pack.get("locale")
        if not isinstance(locale, str) or not locale:
            continue
        pack_commands = pack.get("commands")
        if not isinstance(pack_commands, dict):
            continue

        for command in result:
            if not isinstance(command, dict):
                continue
            if command.get("type", 1) != 1 or command.get("guild_id") is not None:
                continue
            command_name = command.get("name")
            if not isinstance(command_name, str):
                continue
            entry = pack_commands.get(command_name)
            if not isinstance(entry, dict):
                continue
            template_fields = template_map.get(command_name)
            if not isinstance(template_fields, dict):
                continue

            command_description = entry.get("description")
            if isinstance(command_description, str):
                _apply_field(
                    command,
                    command_description,
                    locale,
                    command_name,
                    (),
                    template_fields,
                    changes,
                    warnings,
                    applied,
                )

            pack_options = _flatten_pack_options(entry.get("options"), ())
            if not pack_options:
                continue
            current_options = _collect_options(command.get("options"))
            for option_path, option in current_options.items():
                if option_path not in pack_options:
                    continue
                _apply_field(
                    option,
                    pack_options[option_path],
                    locale,
                    command_name,
                    option_path,
                    template_fields,
                    changes,
                    warnings,
                    applied,
                )

    return result, changes, warnings
