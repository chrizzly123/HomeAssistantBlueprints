#!/usr/bin/env python3
"""Lightweight validator for Home Assistant blueprints.

Usage: validate_blueprints.py [ROOT]   (default: blueprints)

Checks (per file under ROOT):
  * YAML parses (HA tags like !input / !secret / !include are understood)
  * duplicate YAML keys (PyYAML would silently let the last one win)
  * blueprint header: name, domain, homeassistant.min_version, source_url
  * every `!input x` refers to a declared input (also inside sections)
  * duplicate input names across sections, declared but unused inputs
  * Jinja syntax of every template string ({{ ... }} / {% ... %})
  * domain specific basics (automation needs non-empty trigger(s) + action(s))
  * only *.yaml files (HA ignores *.yml)

One broken file never aborts the scan. Exit code 1 if at least one error
was found; warnings never fail the run.
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys
from collections.abc import Iterator

import yaml
from jinja2 import Environment, TemplateSyntaxError

DOMAINS = {"automation", "script", "template"}
INPUT_KEYS = {"name", "description", "default", "selector", "collapsed", "icon"}
MIN_VERSION_RE = re.compile(r"^\d{4}\.\d{1,2}\.\d+$")  # HA docs: major.minor.patch, all required
ENV = Environment()  # parse only: HA-specific filters/tests are not needed
MERGE_TAG = "tag:yaml.org,2002:merge"


class Input:
    """Marker for an `!input name` reference."""

    def __init__(self, name: str) -> None:
        self.name = name


class HALoader(yaml.SafeLoader):
    """SafeLoader that understands HA tags and rejects duplicate mapping keys."""

    def construct_mapping(self, node, deep=False):
        seen = set()
        for key_node, _ in node.value:
            if key_node.tag == MERGE_TAG or not isinstance(key_node, yaml.ScalarNode):
                continue
            ident = (key_node.tag, key_node.value)
            if ident in seen:
                raise yaml.constructor.ConstructorError(
                    "while constructing a mapping",
                    node.start_mark,
                    f"doppelter Key '{key_node.value}'",
                    key_node.start_mark,
                )
            seen.add(ident)
        return super().construct_mapping(node, deep=deep)


HALoader.add_constructor("!input", lambda l, n: Input(l.construct_scalar(n)))


def _generic(loader, suffix, node):  # !secret, !include, !env_var, ...
    if isinstance(node, yaml.ScalarNode):
        return loader.construct_scalar(node)
    if isinstance(node, yaml.SequenceNode):
        return loader.construct_sequence(node)
    return loader.construct_mapping(node)


HALoader.add_multi_constructor("!", _generic)


def _escape_data(text: str) -> str:
    return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def _escape_prop(text: str) -> str:
    return _escape_data(text).replace(":", "%3A").replace(",", "%2C")


class Report:
    """Prints GitHub Actions annotations and counts findings."""

    def __init__(self) -> None:
        self.errors = 0
        self.warnings = 0

    def add(self, level: str, path: pathlib.Path, msg: str, line: int | None = None) -> None:
        if level == "error":
            self.errors += 1
        else:
            self.warnings += 1
        where = f"file={_escape_prop(str(path))}"
        if line:
            where += f",line={line}"
        print(f"::{level} {where}::{_escape_data(msg)}")


def walk(node) -> Iterator:
    """Yield every node of a nested structure (iterative: no recursion limit)."""
    stack = [node]
    while stack:
        current = stack.pop()
        yield current
        children: list = []
        if isinstance(current, dict):
            for key, value in current.items():
                children.extend((key, value))
        elif isinstance(current, list):
            children = current
        stack.extend(reversed(children))


def collect_inputs(block, path, report, found=None):
    """Return {input_name: definition}; descends into sections."""
    found = {} if found is None else found
    if not isinstance(block, dict):
        report.add("error", path, "'blueprint.input' muss ein Mapping sein")
        return found
    for key, definition in block.items():
        if definition is None:  # `my_input:` without anything is valid
            definition = {}
        elif not isinstance(definition, dict):
            report.add("error", path, f"Input '{key}' muss ein Mapping sein")
            continue
        if "input" in definition:  # section
            collect_inputs(definition["input"], path, report, found)
            continue
        if key in found:
            report.add("error", path, f"Input '{key}' ist mehrfach definiert")
        unknown = set(definition) - INPUT_KEYS
        if unknown:
            report.add("error", path, f"Input '{key}': unbekannte Keys {sorted(unknown)}")
        sel = definition.get("selector")
        if sel is not None and not (isinstance(sel, dict) and len(sel) == 1):
            report.add("error", path, f"Input '{key}': selector braucht genau einen Typ")
        found[key] = definition
    return found


def check_header(bp: dict, path: pathlib.Path, root: pathlib.Path, report: Report):
    """Validate blueprint.* metadata; return the domain if it is usable."""
    for key in ("name", "domain"):
        if not bp.get(key):
            report.add("error", path, f"blueprint.{key} fehlt")

    domain = bp.get("domain")
    if domain is not None and not isinstance(domain, str):
        report.add("error", path, "blueprint.domain muss ein String sein")
        domain = None
    elif domain and domain not in DOMAINS:
        report.add("error", path, f"blueprint.domain '{domain}' nicht in {sorted(DOMAINS)}")
    if domain and path.relative_to(root).parts[0] != domain:
        report.add("warning", path, f"Datei liegt nicht in {root}/{domain}/")

    ha = bp.get("homeassistant")
    min_version = ha.get("min_version") if isinstance(ha, dict) else None
    if min_version is None:
        report.add("warning", path, "blueprint.homeassistant.min_version fehlt (empfohlen)")
    elif not isinstance(min_version, str):
        report.add(
            "error", path,
            f"min_version muss ein String in Anführungszeichen sein (gelesen: {min_version!r}; "
            "z. B. 2024.10 würde als Zahl 2024.1 interpretiert)",
        )
    elif not MIN_VERSION_RE.match(min_version):
        report.add("error", path, f"min_version '{min_version}' muss das Format JJJJ.M.P haben (alle Teile Pflicht)")

    if not bp.get("source_url"):
        report.add("warning", path, "blueprint.source_url fehlt (ermöglicht Updates über die UI)")
    return domain


def check_file(path: pathlib.Path, root: pathlib.Path, report: Report) -> None:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        report.add("error", path, f"Datei nicht lesbar: {exc}")
        return
    try:
        data = yaml.load(text, Loader=HALoader)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        problem = getattr(exc, "problem", None) or str(exc)
        report.add("error", path, f"YAML-Fehler: {problem}", mark.line + 1 if mark else None)
        return
    if not isinstance(data, dict) or "blueprint" not in data:
        report.add("error", path, "Top-Level-Key 'blueprint' fehlt")
        return

    bp = data["blueprint"]
    if not isinstance(bp, dict):
        report.add("error", path, "'blueprint' muss ein Mapping sein")
        return
    domain = check_header(bp, path, root, report)

    inputs = collect_inputs(bp.get("input") or {}, path, report)

    body = {k: v for k, v in data.items() if k != "blueprint"}
    used = {n.name for n in walk(body) if isinstance(n, Input)}
    for name in sorted(used - set(inputs)):
        report.add("error", path, f"!input '{name}' ist nicht definiert")
    for name in sorted(set(inputs) - used):
        report.add("warning", path, f"Input '{name}' wird nirgends verwendet")

    # Jinja syntax (also in input defaults, e.g. template selectors)
    for n in walk(data):
        if isinstance(n, str) and ("{{" in n or "{%" in n):
            if "!input" in n:  # tags are not evaluated inside strings
                report.add("error", path, "'!input' innerhalb eines Templates wird nicht aufgelöst "
                                          "(Wert über 'variables:' bereitstellen)")
            try:
                ENV.parse(n)
            except TemplateSyntaxError as exc:
                snippet = n.strip().replace("\n", " ")[:70]
                report.add("error", path, f"Jinja-Fehler '{exc.message}' in: {snippet}", exc.lineno)

    if domain == "automation":
        for label, keys in (("triggers", ("trigger", "triggers")), ("actions", ("action", "actions"))):
            if not any(body.get(k) for k in keys):
                report.add("error", path, f"automation: '{label}' fehlt oder ist leer")
    elif domain == "script" and not body.get("sequence"):
        report.add("error", path, "script: 'sequence' fehlt oder ist leer")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate Home Assistant blueprints.")
    parser.add_argument("root", nargs="?", default="blueprints", type=pathlib.Path)
    root: pathlib.Path = parser.parse_args(argv).root

    if not root.is_dir():
        print(f"::error::{_escape_data(str(root))} nicht gefunden")
        return 1

    report = Report()
    for bad in sorted(root.rglob("*.yml")):
        report.add("error", bad, "Endung .yml wird von Home Assistant ignoriert -> .yaml")
    files = sorted(root.rglob("*.yaml"))
    if not files:
        report.add("error", root, "keine *.yaml-Blueprints gefunden")
    for f in files:
        try:
            check_file(f, root, report)
        except Exception as exc:  # noqa: BLE001 - one broken file must not abort the scan
            report.add("error", f, f"Interner Validator-Fehler ({type(exc).__name__}): {exc}")

    print(f"\n{len(files)} Blueprint(s) geprueft: {report.errors} Fehler, {report.warnings} Warnungen")
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main())
