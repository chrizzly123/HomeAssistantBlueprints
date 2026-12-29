# Home Assistant Blueprints

Blueprints für Home Assistant, mit denen Heizkörperthermostate pro Raum einem Wochenplan folgen und bei offenem Fenster oder Abwesenheit absenken.

## Blueprints

| Blueprint | Typ | Import |
| --- | --- | --- |
| [Heizungssteuerung](blueprints/automation/heizungssteuerung.yaml) | Automation | [![Blueprint importieren](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fchrizzly123%2FHomeAssistantBlueprints%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fheizungssteuerung.yaml) |
| [Solltemperatur](blueprints/template/solltemperatur_sensor.yaml) | Template | [![Blueprint importieren](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fchrizzly123%2FHomeAssistantBlueprints%2Fblob%2Fmain%2Fblueprints%2Ftemplate%2Fsolltemperatur_sensor.yaml) |
| [Climate mit virtuellem Auto-Modus](blueprints/template/auto_climate.yaml) | Template | [![Blueprint importieren](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fchrizzly123%2FHomeAssistantBlueprints%2Fblob%2Fmain%2Fblueprints%2Ftemplate%2Fauto_climate.yaml) |

Der Import legt die Dateien im Unterordner `chrizzly123/` ab. Für die Template-Blueprints gilt außerdem:

- Meldet der Import "Unsupported domain", ist die Template-Integration nicht geladen. Dafür genügt `template: []` in der `configuration.yaml` und ein Neustart.
- HA zeigt sie nicht in der Blueprint-Übersicht an. Zum Aktualisieren erneut über den Button hier importieren, HA lädt die Template-Entitäten dabei neu.

Die Blueprints arbeiten zusammen:

- `solltemperatur_sensor` entscheidet, was im Raum gilt: der Frostschutz, solange mindestens ein Fenster offen ist, sonst die Temperatur aus dem Zeitplan-Helfer (Wochenplan im UI oder per YAML). Ist niemand da, wird sie auf die Temperatur bei Abwesenheit begrenzt.
- `heizungssteuerung` überträgt diesen Wert ins Thermostat, wenn sich die Entscheidung ändert oder der nächste Block beginnt, und das Thermostat im Modus `auto` ist. Manuelle Änderungen bleiben bis dahin stehen, höchstens bis zum nächsten HA-Start, Neuladen der Template-Entitäten oder Wechsel auf `auto`.
- `auto_climate` stellt den Modus `auto` für Thermostate bereit, die ihn nicht haben.

## Beispiel: ein Raum

Als Package, z. B. `packages/wohnzimmer.yaml`:

```yaml
input_boolean:
  wohnzimmer_heizung_automodus:
    name: Heizung Automodus

schedule:
  wohnzimmer_heizplan:
    name: Heizplan
    monday:
      - { from: "00:00:00", to: "06:00:00", data: { temperature: 18 } }
      - { from: "06:00:00", to: "22:00:00", data: { temperature: 21 } }
      - { from: "22:00:00", to: "24:00:00", data: { temperature: 18 } }
    tuesday:
      - { from: "00:00:00", to: "06:00:00", data: { temperature: 18 } }
      - { from: "06:00:00", to: "22:00:00", data: { temperature: 21 } }
      - { from: "22:00:00", to: "24:00:00", data: { temperature: 18 } }
    wednesday:
      - { from: "00:00:00", to: "06:00:00", data: { temperature: 18 } }
      - { from: "06:00:00", to: "22:00:00", data: { temperature: 21 } }
      - { from: "22:00:00", to: "24:00:00", data: { temperature: 18 } }
    thursday:
      - { from: "00:00:00", to: "06:00:00", data: { temperature: 18 } }
      - { from: "06:00:00", to: "22:00:00", data: { temperature: 21 } }
      - { from: "22:00:00", to: "24:00:00", data: { temperature: 18 } }
    friday:
      - { from: "00:00:00", to: "06:00:00", data: { temperature: 18 } }
      - { from: "06:00:00", to: "22:00:00", data: { temperature: 21 } }
      - { from: "22:00:00", to: "24:00:00", data: { temperature: 18 } }
    saturday:
      - { from: "00:00:00", to: "08:00:00", data: { temperature: 18 } }
      - { from: "08:00:00", to: "23:00:00", data: { temperature: 21 } }
      - { from: "23:00:00", to: "24:00:00", data: { temperature: 18 } }
    sunday:
      - { from: "00:00:00", to: "08:00:00", data: { temperature: 18 } }
      - { from: "08:00:00", to: "23:00:00", data: { temperature: 21 } }
      - { from: "23:00:00", to: "24:00:00", data: { temperature: 18 } }

template:
  - use_blueprint:
      path: chrizzly123/auto_climate.yaml
      input:
        thermostat: climate.wohnzimmer_heizkorperthermostat
        auto_helper: input_boolean.wohnzimmer_heizung_automodus
        humidity_sensor: sensor.wohnzimmer_luftfeuchtigkeit # optional, sonst Schlüssel weglassen
    unique_id: wohnzimmer_heizung
  - use_blueprint:
      path: chrizzly123/solltemperatur_sensor.yaml
      input:
        schedule: schedule.wohnzimmer_heizplan
        window_sensor: # optional, sonst Schlüssel weglassen
          - binary_sensor.wohnzimmer_fenster_links
          - binary_sensor.wohnzimmer_fenster_rechts
        presence_sensor: # optional, sonst Schlüssel weglassen
          - person.anna
          - person.ben
    unique_id: wohnzimmer_solltemperatur

automation:
  - id: wohnzimmer_heizungssteuerung
    alias: Wohnzimmer Heizungssteuerung
    use_blueprint:
      path: chrizzly123/heizungssteuerung.yaml
      input:
        climate_entity: climate.wohnzimmer_heizung
        target_sensor: sensor.wohnzimmer_solltemperatur
```

- **Namen und Bereich:** Die Template-Entitäten heißen "Heizung" und "Solltemperatur". Einen anderen Namen setzt `name:` direkt neben `use_blueprint`. Die Namen enthalten den Raum nicht, den liefert der Bereich. HA bildet die Entity-ID aus Bereich und Name. Beide Template-Entitäten deshalb im UI dem Bereich zuordnen und ihre Entity-IDs neu erzeugen; die `unique_id` macht das möglich.
- **Zeitplan:** Er kann auch im UI angelegt werden (Einstellungen > Geräte & Dienste > Helfer > Zeitplan), und mehrere Räume können sich einen teilen. Nachtblöcke werden um Mitternacht geteilt.
- **Neu laden:** Nach Änderungen am Zeitplan im YAML reicht "Zeitpläne neu laden". Alle YAML-Konfigurationen neu zu laden, beendet auch manuelle Änderungen am Thermostat.

## Entwicklung

Bezeichner im Code (Inputs, Variablen, Trigger-IDs) sind englisch, alles, was in HA angezeigt wird (Namen, Beschreibungen, Attribute wie `naechster_wechsel`), ist deutsch.

CI prüft jeden Push und PR mit `yamllint`. Lokal:

```sh
pip install yamllint
yamllint -c .yamllint blueprints
```

## Lizenz

[MIT](LICENSE)
