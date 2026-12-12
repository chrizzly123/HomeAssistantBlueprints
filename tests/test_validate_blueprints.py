"""Tests for scripts/validate_blueprints.py (stdlib unittest, no extra deps)."""
import contextlib
import importlib.util
import io
import pathlib
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "validate_blueprints.py"
spec = importlib.util.spec_from_file_location("validate_blueprints", SCRIPT)
vb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vb)

VALID = """\
blueprint:
  name: Test
  domain: automation
  source_url: https://example.invalid/test.yaml
  homeassistant:
    min_version: "2024.10.0"
  input:
    sensor:
      name: Sensor
      selector:
        entity: {}
triggers:
  - trigger: state
    entity_id: !input sensor
actions:
  - action: persistent_notification.create
    data:
      message: "{{ now() }}"
"""


def run(files: dict[str, str | bytes]) -> tuple[int, str]:
    """Write files below <tmp>/blueprints, run the validator, return (rc, stdout)."""
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp) / "blueprints"
        for name, content in files.items():
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(content, bytes):
                target.write_bytes(content)
            else:
                target.write_text(content, encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = vb.main([str(root)])
        return rc, out.getvalue()


class ValidatorTests(unittest.TestCase):
    def test_valid_blueprint_passes_cleanly(self):
        rc, out = run({"automation/ok.yaml": VALID})
        self.assertEqual(rc, 0, out)
        self.assertIn("0 Fehler, 0 Warnungen", out)

    def test_undefined_input_is_error(self):
        rc, out = run({"automation/x.yaml": VALID.replace("!input sensor", "!input nope")})
        self.assertEqual(rc, 1)
        self.assertIn("!input 'nope' ist nicht definiert", out)

    def test_unused_input_is_only_warning(self):
        rc, out = run({"automation/x.yaml": VALID.replace("!input sensor", "sensor.fixed")})
        self.assertEqual(rc, 0, out)
        self.assertIn("::warning", out)

    def test_duplicate_yaml_key_is_error(self):
        rc, out = run({"automation/x.yaml": VALID + "actions: []\n"})
        self.assertEqual(rc, 1)
        self.assertIn("doppelter Key 'actions'", out)

    def test_duplicate_input_across_sections_is_error(self):
        dup = VALID.replace(
            "  input:\n    sensor:\n      name: Sensor\n      selector:\n        entity: {}\n",
            "  input:\n"
            "    a:\n      name: A\n      input:\n        sensor:\n          selector:\n            entity: {}\n"
            "    b:\n      name: B\n      input:\n        sensor:\n          selector:\n            entity: {}\n",
        )
        rc, out = run({"automation/x.yaml": dup})
        self.assertEqual(rc, 1)
        self.assertIn("mehrfach definiert", out)

    def test_non_mapping_blueprint_does_not_crash(self):
        rc, out = run({"automation/x.yaml": "blueprint: text\n"})
        self.assertEqual(rc, 1)
        self.assertIn("muss ein Mapping sein", out)

    def test_unhashable_domain_does_not_crash(self):
        rc, out = run({"automation/x.yaml": "blueprint:\n  name: x\n  domain: [a, b]\n"})
        self.assertEqual(rc, 1)
        self.assertIn("domain muss ein String sein", out)

    def test_invalid_utf8_does_not_abort_scan(self):
        rc, out = run({"automation/bad.yaml": b"\xff\xfe\x00", "automation/ok.yaml": VALID})
        self.assertEqual(rc, 1)
        self.assertIn("nicht lesbar", out)
        self.assertIn("2 Blueprint(s)", out)

    def test_invalid_jinja_is_error(self):
        rc, out = run({"automation/x.yaml": VALID.replace("{{ now() }}", "{{ now( }}")})
        self.assertEqual(rc, 1)
        self.assertIn("Jinja-Fehler", out)

    def test_input_tag_inside_template_is_error(self):
        rc, out = run({"automation/x.yaml": VALID.replace("{{ now() }}", "{{ !input sensor }}")})
        self.assertEqual(rc, 1)
        self.assertIn("'!input' innerhalb eines Templates", out)

    def test_min_version_must_be_full_string(self):
        for bad in ("2024.10", '"2024.10"'):
            rc, out = run({"automation/x.yaml": VALID.replace('"2024.10.0"', bad)})
            self.assertEqual(rc, 1, bad)
            self.assertIn("min_version", out)

    def test_empty_triggers_is_error(self):
        rc, out = run({"automation/x.yaml": VALID.replace(
            "triggers:\n  - trigger: state\n    entity_id: !input sensor\n", "triggers: []\n")})
        self.assertEqual(rc, 1)
        self.assertIn("'triggers' fehlt oder ist leer", out)

    def test_yml_extension_is_error(self):
        rc, out = run({"automation/x.yml": VALID, "automation/ok.yaml": VALID})
        self.assertEqual(rc, 1)
        self.assertIn(".yml", out)

    def test_wrong_folder_is_warning_but_subfolders_are_fine(self):
        rc, out = run({"script/x.yaml": VALID})
        self.assertEqual((rc, "liegt nicht in" in out), (0, True), out)
        rc, out = run({"automation/vendor/x.yaml": VALID})
        self.assertNotIn("liegt nicht in", out)

    def test_empty_root_is_error(self):
        rc, out = run({"README.txt": "x"})
        self.assertEqual(rc, 1)
        self.assertIn("keine *.yaml-Blueprints", out)

    def test_annotation_messages_are_escaped(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            vb.Report().add("error", pathlib.Path("a:b,c.yaml"), "x\ny", line=3)
        self.assertEqual(buf.getvalue().strip(), "::error file=a%3Ab%2Cc.yaml,line=3::x%0Ay")


if __name__ == "__main__":
    unittest.main()
