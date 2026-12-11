#!/usr/bin/env python3
"""Lightweight validator for Home Assistant blueprints.

Checks (per file under blueprints/):
  * YAML parses (HA tags like !input / !secret / !include are understood)
  * required blueprint header (name, domain, input)
  * every `!input x` refers to a declared input (also inside sections)
  * declared but unused inputs  -> warning
  * Jinja syntax of every template string ({{ ... }} / {% ... %})
  * domain specific basics (automation needs trigger(s) + action(s))
  * only *.yaml files (HA ignores *.yml)

Exit code 1 if at least one error was found.
"""
from __future__ import annotations

import pathlib
import sys

import yaml
from jinja2 import Environment, TemplateSyntaxError

ROOT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "blueprints")
DOMAINS = {"automation", "script", "template"}
INPUT_KEYS = {"name", "description", "default", "selector", "collapsed", "icon"}
ENV = Environment()  # parse only: HA-specific filters/tests are not needed


class Input:
    def __init__(self, name: str) -> None:
        self.name = name


class HALoader(yaml.SafeLoader):
    pass


HALoader.add_constructor("!input", lambda l, n: Input(l.construct_scalar(n)))


def _generic(loader, suffix, node):  # !secret, !include, !env_var, ...
    if isinstance(node, yaml.ScalarNode):
        return loader.construct_scalar(node)
    if isinstance(node, yaml.SequenceNode):
        return loader.construct_sequence(node)
    return loader.construct_mapping(node)


HALoader.add_multi_constructor("!", _generic)

errors = 0
warnings = 0


def report(level: str, path: pathlib.Path, msg: str) -> None:
    global errors, warnings
    if level == "error":
        errors += 1
    else:
        warnings += 1
    print(f"::{level} file={path}::{msg}")


def walk(node):
    """Yield every node of a nested structure."""
    yield node
    if isinstance(node, dict):
        for k, v in node.items():
            yield from walk(k)
            yield from walk(v)
    elif isinstance(node, list):
        for v in node:
            yield from walk(v)


def collect_inputs(block, path, prefix=""):
    """Return {input_name: definition}; descends into sections."""
    found = {}
    if not isinstance(block, dict):
        report("error", path, "'blueprint.input' muss ein Mapping sein")
        return found
    for key, definition in block.items():
        if definition is None:  # `my_input:` without anything is valid
            found[key] = {}
            continue
        if not isinstance(definition, dict):
            report("error", path, f"Input '{key}' muss ein Mapping sein")
            continue
        if "input" in definition:  # section
            found.update(collect_inputs(definition["input"], path, f"{key}."))
            continue
        unknown = set(definition) - INPUT_KEYS
        if unknown:
            report("error", path, f"Input '{key}': unbekannte Keys {sorted(unknown)}")
        sel = definition.get("selector")
        if sel is not None and not (isinstance(sel, dict) and len(sel) == 1):
            report("error", path, f"Input '{key}': selector braucht genau einen Typ")
        found[key] = definition
    return found


def check_file(path: pathlib.Path) -> None:
    try:
        data = yaml.load(path.read_text(encoding="utf-8"), Loader=HALoader)
    except yaml.YAMLError as exc:
        report("error", path, f"YAML-Fehler: {exc}")
        return
    if not isinstance(data, dict) or "blueprint" not in data:
        report("error", path, "Top-Level-Key 'blueprint' fehlt")
        return

    bp = data["blueprint"]
    for key in ("name", "domain"):
        if not bp.get(key):
            report("error", path, f"blueprint.{key} fehlt")
    domain = bp.get("domain")
    if domain and domain not in DOMAINS:
        report("error", path, f"blueprint.domain '{domain}' nicht in {sorted(DOMAINS)}")
    if domain and path.parts[-3:-1] != ("blueprints", domain):
        report("warning", path, f"Datei liegt nicht in blueprints/{domain}/")
    if not (bp.get("homeassistant") or {}).get("min_version"):
        report("warning", path, "blueprint.homeassistant.min_version fehlt (empfohlen)")

    inputs = collect_inputs(bp.get("input") or {}, path)

    body = {k: v for k, v in data.items() if k != "blueprint"}
    used = {n.name for n in walk(body) if isinstance(n, Input)}
    for name in sorted(used - set(inputs)):
        report("error", path, f"!input '{name}' ist nicht definiert")
    for name in sorted(set(inputs) - used):
        report("warning", path, f"Input '{name}' wird nirgends verwendet")

    # Jinja syntax (also in input defaults, e.g. template selectors)
    for n in walk(data):
        if isinstance(n, str) and ("{{" in n or "{%" in n):
            try:
                ENV.parse(n)
            except TemplateSyntaxError as exc:
                snippet = n.strip().replace("\n", " ")[:70]
                report("error", path, f"Jinja-Fehler '{exc.message}' in: {snippet}")

    if domain == "automation":
        if not ({"trigger", "triggers"} & set(body)):
            report("error", path, "automation: 'triggers' fehlt")
        if not ({"action", "actions"} & set(body)):
            report("error", path, "automation: 'actions' fehlt")
    elif domain == "script" and not ({"sequence"} & set(body)):
        report("error", path, "script: 'sequence' fehlt")


def main() -> int:
    if not ROOT.is_dir():
        print(f"{ROOT} nicht gefunden")
        return 1
    for bad in ROOT.rglob("*.yml"):
        report("error", bad, "Endung .yml wird von Home Assistant ignoriert -> .yaml")
    files = sorted(ROOT.rglob("*.yaml"))
    for f in files:
        check_file(f)
    print(f"\n{len(files)} Blueprint(s) geprueft: {errors} Fehler, {warnings} Warnungen")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
