# Home Assistant Blueprints

Blueprints für Home Assistant (Heizungssteuerung, virtueller Auto-Modus für Climate-Entitäten).

## Blueprints

| Blueprint | Typ | Import |
| --- | --- | --- |
| [Heizungssteuerung](blueprints/automation/heizungssteuerung.yaml) | Automation | [![Blueprint importieren](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fchrizzly123%2FHomeAssistantBlueprints%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fheizungssteuerung.yaml) |
| [Heizplan als Sensor](blueprints/template/heizplan_sensor.yaml) | Template | Manuell nach `config/blueprints/template/` kopieren (siehe Kommentar in der Datei) |
| [Solltemperatur](blueprints/template/solltemperatur_sensor.yaml) | Template | Manuell nach `config/blueprints/template/` kopieren (siehe Kommentar in der Datei) |
| [Climate mit virtuellem Auto-Modus](blueprints/template/auto_climate.yaml) | Template | Manuell nach `config/blueprints/template/` kopieren (siehe Kommentar in der Datei) |

Die Blueprints arbeiten zusammen:

- `heizplan_sensor` liefert die Temperatur laut Zeitplan-Helfer (Wochenplan im UI oder per YAML).
- `solltemperatur_sensor` entscheidet, was im Raum gilt: bei offenem Fenster der Frostschutz, sonst der Heizplan.
- `heizungssteuerung` überträgt diesen Wert ins Thermostat, wenn sich die Entscheidung ändert und das Thermostat im Modus `auto` ist. Manuelle Änderungen bleiben bis dahin stehen, höchstens bis zum nächsten HA-Start oder Wechsel auf `auto`.
- `auto_climate` stellt den Modus `auto` für Thermostate bereit, die ihn nicht haben.

## Entwicklung

Bezeichner im Code (Inputs, Variablen, Trigger-IDs) sind englisch, alles, was in HA angezeigt wird (Namen, Beschreibungen, Attribute wie `naechster_wechsel`), ist deutsch.

CI prüft jeden Push und PR mit `yamllint`. Lokal:

```sh
pip install yamllint
yamllint -c .yamllint blueprints
```

## Lizenz

[MIT](LICENSE)
