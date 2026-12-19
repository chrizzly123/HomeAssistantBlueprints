"""Logiktest für den Blueprint "Solltemperatur".

Rendert die Templates des Blueprints mit Jinja und bildet dabei die von HA
genutzten Filter und Tests nach (float mit Default, number). Ein simuliertes
Thermostat nimmt Schreibvorgänge der Heizungssteuerung in eine Warteschlange
und meldet sie verzögert zurück, wie ein schlafendes Funk-Thermostat.
"""

import ast
import math
from pathlib import Path

import pytest
import yaml
from jinja2.nativetypes import NativeEnvironment

BLUEPRINT = Path(__file__).parent.parent / "blueprints/template/solltemperatur.yaml"

CLIMATE = "climate.test"
SCHEDULE = "sensor.heizplan"
WINDOW = "binary_sensor.fenster"
FROST = 5.0


class _Loader(yaml.SafeLoader):
    pass


_Loader.add_constructor("!input", lambda loader, node: ("input", loader.construct_scalar(node)))


def _load():
    return yaml.load(BLUEPRINT.read_text(encoding="utf-8"), Loader=_Loader)


class State:
    def __init__(self, state, attributes=None):
        self.state = state
        self.attributes = dict(attributes or {})

    def get(self, key, default=None):
        return getattr(self, key, default)


def _float(value, default=None):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and not math.isnan(value)


def _parse(result):
    if not isinstance(result, str):
        return result
    text = result.strip()
    if text in ("", "None"):
        return None
    try:
        return ast.literal_eval(text)
    except (ValueError, SyntaxError):
        return text


class Home:
    """Zustandsmaschine mit Solltemperatur-Sensor, Thermostat und Heizungssteuerung."""

    def __init__(self, plan=20.0, block="A", thermostat=20.0):
        bp = _load()
        self.inputs = {
            "climate_entity": CLIMATE,
            "schedule_sensor": SCHEDULE,
            "window_sensor": WINDOW,
            "window_open_temp": FROST,
        }
        self.variables = bp["variables"]
        self.conditions = bp["conditions"]
        self.entity = bp["sensor"][0]
        self.env = NativeEnvironment()
        self.env.filters["float"] = _float
        self.env.tests["number"] = _is_number
        self.env.globals.update(
            none=None,
            states=lambda e: self.states[e].state if e in self.states else "unknown",
            state_attr=lambda e, a: self.states[e].attributes.get(a) if e in self.states else None,
            is_state=lambda e, s: e in self.states and self.states[e].state == s,
        )
        self.states = {
            CLIMATE: State("auto", {"temperature": thermostat}),
            SCHEDULE: State(str(plan), {"aktiv_seit": block}),
            WINDOW: State("off"),
            "sensor.soll": State("unknown"),
        }
        self.queue = []
        self._fire({"id": "start"})

    # ── Rendern ──────────────────────────────────────────────────────────────
    def _render(self, template, variables):
        return _parse(self.env.from_string(str(template)).render(**variables))

    def _fire(self, trigger):
        before = self.states["sensor.soll"]
        variables = {"trigger": trigger}
        for key, value in self.variables.items():
            if isinstance(value, tuple):
                variables[key] = self.inputs[value[1]]
            else:
                variables[key] = self._render(value, variables)
        if all(self._render(c, variables) for c in self.conditions):
            variables["this"] = before
            state = self._render(self.entity["state"], variables)
            attributes = {k: self._render(v, variables) for k, v in self.entity["attributes"].items()}
            self.states["sensor.soll"] = State("unknown" if state is None else str(float(state)), attributes)
        after = self.states["sensor.soll"]
        if (before.state, before.attributes) != (after.state, after.attributes):
            self._run_automation()

    def _run_automation(self):
        """Heizungssteuerung: im Modus auto abweichenden Sollwert schreiben."""
        target = _float(self.target)
        if self.states[CLIMATE].state != "auto" or target is None:
            return
        if _float(self.states[CLIMATE].attributes.get("temperature")) != target:
            self.queue.append(target)

    # ── Ereignisse ───────────────────────────────────────────────────────────
    def report(self, temperature, state="auto"):
        old = self.states[CLIMATE]
        new = State(state, dict(old.attributes, temperature=temperature))
        self.states[CLIMATE] = new
        self._fire({"id": "thermostat", "from_state": old, "to_state": new})

    def deliver(self):
        self.report(self.queue.pop(0))

    def deliver_all(self):
        while self.queue:
            self.deliver()

    def plan(self, temperature, block):
        old = self.states[SCHEDULE]
        self.states[SCHEDULE] = State("unknown" if temperature is None else str(temperature), {"aktiv_seit": block})
        self._fire({"id": "0", "from_state": old, "to_state": self.states[SCHEDULE]})

    def schedule_unavailable(self):
        self.states[SCHEDULE] = State("unavailable")
        self._fire({"id": "0"})

    def window(self, state):
        old = self.states[WINDOW]
        self.states[WINDOW] = State(state)
        self._fire({"id": "window", "from_state": old, "to_state": self.states[WINDOW]})

    def restart(self):
        self._fire({"id": "start"})

    # ── Abfragen ─────────────────────────────────────────────────────────────
    @property
    def target(self):
        return _float(self.states["sensor.soll"].state)

    @property
    def reason(self):
        return (self.states["sensor.soll"].attributes.get("steuerung") or {}).get("grund")

    @property
    def device(self):
        return self.states[CLIMATE].attributes["temperature"]


@pytest.fixture
def home():
    h = Home()
    h.deliver_all()
    return h


def test_plan(home):
    assert (home.target, home.reason, home.device) == (20.0, "plan", 20.0)


def test_manual_until_boundary(home):
    home.report(23.0)
    assert (home.target, home.reason) == (23.0, "manuell")
    home.plan(18.0, "B")
    home.deliver_all()
    assert (home.target, home.reason, home.device) == (18.0, "plan", 18.0)


def test_manual_back_to_previous_value_after_boundary(home):
    home.plan(18.0, "B")
    home.deliver_all()
    home.report(20.0)
    assert (home.target, home.reason) == (20.0, "manuell")


def test_manual_back_to_plan(home):
    home.report(23.0)
    home.report(20.0)
    assert (home.target, home.reason) == (20.0, "plan")


def test_window_keeps_manual(home):
    home.report(23.0)
    home.window("on")
    home.deliver_all()
    assert (home.target, home.reason, home.device) == (FROST, "fenster", FROST)
    home.window("off")
    home.deliver_all()
    assert (home.target, home.reason, home.device) == (23.0, "manuell", 23.0)


def test_manual_while_window_open_is_reverted(home):
    home.window("on")
    home.deliver_all()
    home.report(25.0)
    home.deliver_all()
    assert (home.target, home.device) == (FROST, FROST)
    home.window("off")
    home.deliver_all()
    assert (home.target, home.reason, home.device) == (25.0, "manuell", 25.0)


def test_window_toggle_faster_than_echo(home):
    home.window("on")
    home.window("off")
    home.deliver_all()
    assert (home.target, home.reason, home.device) == (20.0, "plan", 20.0)


def test_boundary_and_window_with_late_echo(home):
    home.plan(15.0, "C")
    home.window("on")
    home.deliver_all()
    assert (home.target, home.reason, home.device) == (FROST, "fenster", FROST)
    home.window("off")
    home.deliver_all()
    assert (home.target, home.reason, home.device) == (15.0, "plan", 15.0)


def test_heat_to_auto_is_not_manual(home):
    home.report(24.0, state="heat")
    home.report(24.0, state="auto")
    assert (home.target, home.reason) == (20.0, "plan")


def test_thermostat_back_from_unavailable_is_not_manual(home):
    home.report(None, state="unavailable")
    home.report(19.0)
    assert (home.target, home.reason) == (20.0, "plan")


def test_schedule_unavailable_keeps_manual_and_window_works(home):
    home.report(23.0)
    home.schedule_unavailable()
    assert (home.target, home.reason) == (23.0, "manuell")
    home.window("on")
    assert home.target == FROST
    home.window("off")
    assert (home.target, home.reason) == (23.0, "manuell")


def test_restart_ends_manual(home):
    home.report(23.0)
    home.restart()
    home.deliver_all()
    assert (home.target, home.reason, home.device) == (20.0, "plan", 20.0)


def test_gap_in_schedule(home):
    home.plan(None, "D")
    assert (home.target, home.reason) == (None, None)
    home.report(21.0)
    assert (home.target, home.reason) == (21.0, "manuell")


def test_state_and_attribute_share_decision():
    """Zustand und Attribut müssen dieselbe Entscheidung rechnen."""
    entity = _load()["sensor"][0]
    state = entity["state"].splitlines()
    attribute = entity["attributes"]["steuerung"].splitlines()
    assert state[:-1] == attribute[: len(state) - 1]
