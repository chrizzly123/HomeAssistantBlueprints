# Home Assistant Blueprints

Blueprints für Home Assistant, mit denen Heizkörperthermostate pro Raum einem Wochenplan folgen und bei offenem Fenster oder Abwesenheit absenken.

## Blueprints

| Blueprint | Typ | Import |
| --- | --- | --- |
| [Heizungssteuerung](blueprints/automation/heizungssteuerung.yaml) | Automation | [![Blueprint importieren](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fchrizzly123%2FHomeAssistantBlueprints%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fheizungssteuerung.yaml) |
| [Solltemperatur](blueprints/template/solltemperatur_sensor.yaml) | Template | [![Blueprint importieren](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fchrizzly123%2FHomeAssistantBlueprints%2Fblob%2Fmain%2Fblueprints%2Ftemplate%2Fsolltemperatur_sensor.yaml) |
| [Feste Temperatur](blueprints/template/feste_temperatur_sensor.yaml) | Template | [![Blueprint importieren](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fchrizzly123%2FHomeAssistantBlueprints%2Fblob%2Fmain%2Fblueprints%2Ftemplate%2Ffeste_temperatur_sensor.yaml) |
| [Climate mit virtuellem Auto-Modus](blueprints/template/auto_climate.yaml) | Template | [![Blueprint importieren](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fchrizzly123%2FHomeAssistantBlueprints%2Fblob%2Fmain%2Fblueprints%2Ftemplate%2Fauto_climate.yaml) |

Der Import legt die Dateien im Unterordner `chrizzly123/` ab. Für die Template-Blueprints gilt außerdem:

- Meldet der Import "Unsupported domain", ist die Template-Integration nicht geladen. Dafür genügt `template: []` in der `configuration.yaml` und ein Neustart.
- HA zeigt sie nicht in der Blueprint-Übersicht an. Zum Aktualisieren erneut über den Button hier importieren, HA lädt die Template-Entitäten dabei neu.

Die Blueprints arbeiten zusammen:

- `solltemperatur_sensor` entscheidet, welche Temperatur im Raum gilt: der oberste Vorrang-Sensor mit einem Wert, sonst der Zeitplan.
- `feste_temperatur_sensor` ist ein Vorrang-Sensor: Er liefert eine feste Temperatur, solange z. B. ein Fenster offen, niemand da oder Urlaub ist.
- `heizungssteuerung` überträgt diesen Wert ins Thermostat, solange es im Modus `auto` ist. Wann genau geschrieben wird und wie lange manuelle Änderungen gelten, steht in der Beschreibung des Blueprints.
- `auto_climate` stellt den Modus `auto` für Thermostate bereit, die ihn nicht haben.

## Template-Blueprints einbinden

Template-Blueprints werden im YAML eingebunden, nicht im UI. Zeitplan und `input_boolean` (Helfer für den Modus `auto`) müssen schon angelegt sein. Vorrang-Sensoren sind optional:

```yaml
template:
  - use_blueprint:
      path: chrizzly123/auto_climate.yaml
      input:
        thermostat: climate.wohnzimmer_thermostat
        auto_helper: input_boolean.wohnzimmer_automodus
    unique_id: wohnzimmer_heizung
  - use_blueprint:
      path: chrizzly123/feste_temperatur_sensor.yaml
      input:
        entity: [binary_sensor.wohnzimmer_fenster]
        temp: 5
    name: "Heizung Frostschutz"
    unique_id: wohnzimmer_heizung_frostschutz
  - use_blueprint:
      path: chrizzly123/feste_temperatur_sensor.yaml
      input:
        entity: [person.anna, person.ben]
        when: inactive
        temp: 17
    name: "Heizung Abwesenheit"
    unique_id: wohnzimmer_heizung_abwesenheit
  - use_blueprint:
      path: chrizzly123/solltemperatur_sensor.yaml
      input:
        schedule: schedule.wohnzimmer_heizplan
        # Der oberste mit einem Wert gilt
        override_sensor:
          - sensor.wohnzimmer_heizung_frostschutz
          - sensor.heizung_urlaub
          - sensor.wohnzimmer_heizung_abwesenheit
    unique_id: wohnzimmer_solltemperatur
  # Ohne Bereich, einer reicht für alle Räume
  - use_blueprint:
      path: chrizzly123/feste_temperatur_sensor.yaml
      input:
        entity: [calendar.urlaub]
        temp: 15
    name: "Heizung Urlaub"
    unique_id: heizung_urlaub
```

Danach im UI, in dieser Reihenfolge:

1. Die Entitäten des Raums dem Bereich zuordnen und ihre Entity-IDs neu erzeugen. HA bildet die Entity-ID aus Bereich und Name, z. B. `sensor.wohnzimmer_heizung_frostschutz`. Dafür brauchen sie die `unique_id`. Erst danach passen die IDs unter `override_sensor`.
2. Eine Automation aus dem Blueprint "Heizungssteuerung" anlegen, und zwar mit der Climate-Entität aus `auto_climate`, nicht mit dem echten Thermostat. Das kennt kein `auto`.

Zeigt die Automation auf das echte Thermostat oder auf eine alte Entity-ID, wird der Raum nicht geregelt, und im Log steht kein Hinweis darauf. Bei einer falschen Entity-ID unter `override_sensor` ist der Solltemperatur-Sensor `unavailable`, und der Raum wird ebenfalls nicht geregelt. Eine falsche Entity-ID unter `entity` fällt dagegen nicht auf: Der Vorrang-Sensor bleibt dann `unknown`, ein Frostschutz greift nie.

## Hinweise

- **Namen:** Die Template-Entitäten heißen "Heizung", "Solltemperatur" und "Feste Temperatur", ohne Raum, den liefert der Bereich. Einen anderen Namen setzt `name:` direkt neben `use_blueprint`, bei mehreren Vorrang-Sensoren pro Raum ist das nötig.
- **Optionale Inputs:** Schlüssel ohne Wert ganz weglassen, nicht leer lassen. Ein leerer `override_sensor` macht den Solltemperatur-Sensor `unavailable`, und der Raum wird nicht geregelt.
- **Reihenfolge der Vorrang-Sensoren:** Hat einer keinen Wert, gilt der nächste in der Liste, am Ende der Zeitplan. Der Frostschutz gehört nach ganz oben, die Abwesenheit nach ganz unten.
- **Temperatur bei Abwesenheit:** Sie sollte nicht über der niedrigsten im Zeitplan liegen, sonst wird bei Abwesenheit mehr geheizt als geplant.
- **Hängender Fenster-Sensor:** Bleibt einer auf "on", lässt sich der Frostschutz umgehen, indem das Thermostat von `auto` auf `heat` gestellt wird.
- **Aus und wieder an:** Am Gerät eingeschaltet, gilt der Modus von vorher. Über HA (`climate.toggle`, `climate.turn_on`) landet das Thermostat immer auf `heat`, also ohne Zeitplan und ohne Frostschutz bei offenem Fenster, bis jemand `auto` wählt. Das gibt HA so vor.
- **Zeitplan:** Jeder Block braucht die Solltemperatur als `temperature: 21`, im UI unter "Zusätzliche Daten", im YAML unter `data`. Ohne sie gibt es in diesem Block keine Solltemperatur, und das Thermostat behält seinen Wert. Der Zeitplan kann auch im UI angelegt werden (Einstellungen > Geräte & Dienste > Helfer > Zeitplan), und mehrere Räume können sich einen teilen. Nachtblöcke werden um Mitternacht geteilt.
- **Neu laden:** Nach Änderungen am Zeitplan im YAML reicht "Zeitpläne neu laden". Die Template-Entitäten neu zu laden, beendet auch manuelle Änderungen am Thermostat. Das passiert auch bei "Alle YAML-Konfigurationen" und beim Aktualisieren eines Template-Blueprints. Fragt ein Vorrang-Sensor eine andere Template-Entität ab, z. B. einen Fenster-Sensor, der selbst ein Template ist, kann danach die Temperatur aus dem Zeitplan stehen bleiben, auch bei offenem Fenster. Einmal `heat` und dann wieder `auto` wählen schreibt den richtigen Wert.

## Entwicklung

Bezeichner im Code (Inputs, Variablen, Trigger-IDs) sind englisch, alles, was in HA angezeigt wird (Namen, Beschreibungen, Attribute wie `naechster_wechsel`), ist deutsch.

CI prüft jeden Push und PR mit `yamllint`. Lokal:

```sh
pip install yamllint
yamllint -c .yamllint blueprints
```

## Lizenz

[MIT](LICENSE)
