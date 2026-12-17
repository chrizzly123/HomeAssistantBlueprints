# Home Assistant Blueprints

Blueprints für Home Assistant (Heizungssteuerung, virtueller Auto-Modus für Climate-Entitäten).

## Blueprints

| Blueprint | Typ | Import |
| --- | --- | --- |
| [Heizungssteuerung mit Fenstererkennung](blueprints/automation/heizungssteuerung.yaml) | Automation | [![Blueprint importieren](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fchrizzly123%2FHomeAssistantBlueprints%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fheizungssteuerung.yaml) |
| [Heizplan als Sensor](blueprints/template/heizplan_sensor.yaml) | Template | Manuell nach `config/blueprints/template/` kopieren (siehe Kommentar in der Datei) |
| [Climate mit virtuellem Auto-Modus](blueprints/template/auto_climate.yaml) | Template | Manuell nach `config/blueprints/template/` kopieren (siehe Kommentar in der Datei) |

Die Blueprints arbeiten zusammen: `auto_climate` stellt den Modus `auto` bereit, `heizplan_sensor` liefert die Solltemperatur aus einem Zeitplan-Helfer (Wochenplan im UI oder per YAML), `heizungssteuerung` schreibt sie, solange `auto` aktiv ist.

## Entwicklung

CI prüft jeden Push und PR mit `yamllint`. Lokal:

```sh
pip install yamllint
yamllint -c .yamllint blueprints
```

## Lizenz

[MIT](LICENSE)
