# Home Assistant Blueprints

Blueprints für Home Assistant (Heizungssteuerung, virtueller Auto-Modus für Climate-Entitäten).

## Blueprints

| Blueprint | Typ | Import |
| --- | --- | --- |
| [Heizungssteuerung mit Fenstererkennung](blueprints/automation/heizungssteuerung.yaml) | Automation | [![Blueprint importieren](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fchrizzly123%2FHomeAssistantBlueprints%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fheizungssteuerung.yaml) |
| [Climate mit virtuellem Auto-Modus](blueprints/template/auto_climate.yaml) | Template | Manuell nach `config/blueprints/template/` kopieren (siehe Kommentar in der Datei) |

Beide Blueprints arbeiten zusammen: `auto_climate` stellt den Modus `auto` bereit, `heizungssteuerung` regelt nur, solange dieser aktiv ist.

## Entwicklung

CI prüft jeden Push und PR mit `yamllint` und `scripts/validate_blueprints.py`. Lokal:

```sh
pip install yamllint pyyaml jinja2
yamllint -c .yamllint blueprints
python scripts/validate_blueprints.py blueprints
```

## Lizenz

[MIT](LICENSE)
