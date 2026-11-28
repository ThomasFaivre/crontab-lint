"""The JSON Schema and the example of the configuration file match the code."""

import json
import re
from pathlib import Path
from typing import Any

from crontab_lint.config import KEYS, load_config
from crontab_lint.dialects import DEFAULT_DIALECT, DIALECTS
from crontab_lint.linter import Settings
from crontab_lint.rules import RULES

CONFIG = Path(__file__).parent.parent / "config"
EXAMPLE = CONFIG / "crontab-lint.example.toml"
# Any: the decoded JSON has no static type, and the tests check its shape.
SCHEMA: dict[str, Any] = json.loads((CONFIG / "crontab-lint.schema.json").read_text())


def test_keys() -> None:
    assert SCHEMA["additionalProperties"] is False
    assert list(SCHEMA["properties"]) == list(KEYS)


def test_dialects() -> None:
    dialect = SCHEMA["properties"]["dialect"]
    assert dialect["enum"] == list(DIALECTS)
    assert dialect["default"] == DEFAULT_DIALECT.name


def test_selector_pattern() -> None:
    pattern = SCHEMA["definitions"]["selector"]["pattern"]
    for code in RULES:
        for end in range(1, len(code) + 1):
            assert re.fullmatch(pattern, code[:end]), code[:end]


def test_example_is_the_defaults() -> None:
    config = load_config(EXAMPLE)
    assert config.settings == Settings(DEFAULT_DIALECT, False, (), False)
    assert config.diagnostics == ()
    # Every key appears, with its default value in the schema.
    text = EXAMPLE.read_text()
    for key, value in SCHEMA["properties"].items():
        assert f"\n{key} = {json.dumps(value['default'])}\n" in text, key


def test_example_uses_the_schema() -> None:
    assert EXAMPLE.read_text().startswith("#:schema ./crontab-lint.schema.json\n")
