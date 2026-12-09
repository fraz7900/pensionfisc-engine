"""Scheme rules stored as dated, cited versions (rules as data)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from importlib import resources
from typing import Any

import yaml

VALID_SOURCE_TYPES = frozenset({"primary", "secondary"})


class SchemeError(ValueError):
    """Raised when a scheme file is malformed or a rule cannot be resolved."""


@dataclass(frozen=True)
class RuleVersion:
    effective_from: date
    value: Any
    source: str
    source_type: str


@dataclass(frozen=True)
class Rule:
    name: str
    test: str
    versions: tuple[RuleVersion, ...]

    def version_on(self, on: date) -> RuleVersion:
        applicable = [v for v in self.versions if v.effective_from <= on]
        if not applicable:
            raise SchemeError(f"rule '{self.name}' has no version in force on {on.isoformat()}")
        return applicable[-1]


@dataclass(frozen=True)
class Scheme:
    name: str
    country: str
    archetype: str
    disclaimer: str
    rules: dict[str, Rule]

    def rule(self, name: str) -> Rule:
        if name not in self.rules:
            raise SchemeError(f"scheme '{self.name}' has no rule '{name}'")
        return self.rules[name]

    def value(self, name: str, on: date) -> Any:
        """Value of a rule in force on a date (the date of the rule's own `test` event)."""
        return self.rule(name).version_on(on).value


def _parse_version(rule_name: str, raw: dict) -> RuleVersion:
    missing = {"effective_from", "value", "source", "source_type"} - raw.keys()
    if missing:
        raise SchemeError(f"rule '{rule_name}' version is missing {sorted(missing)}")
    if raw["source_type"] not in VALID_SOURCE_TYPES:
        raise SchemeError(f"rule '{rule_name}' has invalid source_type '{raw['source_type']}'")
    effective = raw["effective_from"]
    if not isinstance(effective, date):
        raise SchemeError(f"rule '{rule_name}' effective_from must be a date, got {effective!r}")
    return RuleVersion(effective, raw["value"], str(raw["source"]), raw["source_type"])


def parse_scheme(document: dict) -> Scheme:
    rules = {}
    for name, raw in document.get("rules", {}).items():
        versions = tuple(_parse_version(name, v) for v in raw.get("versions", []))
        if not versions:
            raise SchemeError(f"rule '{name}' has no versions")
        dates = [v.effective_from for v in versions]
        if dates != sorted(dates) or len(set(dates)) != len(dates):
            raise SchemeError(f"rule '{name}' versions must have strictly increasing effective_from dates")
        rules[name] = Rule(name, str(raw.get("test", "")), versions)
    return Scheme(document["scheme"], document["country"], document["archetype"],
                  document.get("disclaimer", ""), rules)


def load_scheme(country: str, name: str) -> Scheme:
    """Load a bundled scheme, e.g. load_scheme("pakistan", "federal_civil_db")."""
    path = resources.files("pensionfisc") / "schemes" / country / f"{name}.yaml"
    if not path.is_file():
        raise SchemeError(f"no bundled scheme {country}/{name}")
    return parse_scheme(yaml.safe_load(path.read_text(encoding="utf-8")))
