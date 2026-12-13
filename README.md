# Smart Charging

A Home Assistant integration that decides, overnight, how far to charge a
battery from the grid. It compares the **predicted** solar production (from
Solar Forecast ML or any
other forecast sensor) with the load you expect, and works out the charge the
battery needs so that the sun can take over in the morning. The result is a
sensor, and it can be written to the charge limit of your inverter.

It never uses the actual production: the aim is to decide _before_ the sun
rises, while grid power is still cheap.

## How it works

1. **Evaluation period**, e.g. 18:00 → 06:00. In the evening it uses the
   prediction for **tomorrow**; after midnight, the prediction for **today**.
   Outside the period nothing is calculated or written, and the sensors keep
   their last values.
2. **Battery energy**: voltage × capacity (V × Ah), each a number or an
   entity.
3. **Potential battery available (BA)**: predicted production − expected load
   (the load in kWh, or in % of the battery energy).
4. **Required charge**: `RBCp = 1 − BA / battery energy`, kept between the
   minimum and maximum charge (50 % and 97 % by default).
5. **Targets**: the required charge is written to `number` or `input_number`
   entities, in % or as a fraction, when it differs from their value by at
   least the minimum change (5 points by default). So early in the evening,
   while the prediction still moves, the inverter follows it without being
   rewritten for every small change.

Example: a 48 V, 100 Ah battery holds 4.8 kWh. With 3.0 kWh predicted for
tomorrow and 1.2 kWh of expected load, BA = 1.8 kWh, and the required charge
is 1 − 1.8 / 4.8 = **62.5 %**.

The exact calculation, with every variable, is in
[docs/CALCULATION.md](docs/CALCULATION.md).

## Several systems

Each battery set with its inverter is one **system**. Add the integration once
per system; each has its own settings, period, targets and sensors.

## Install

### HACS

1. HACS → ⋮ → **Custom repositories** → add
   `https://github.com/max-lyulchenko/smart-charging`, type **Integration**.
2. Install **Smart Charging** and restart Home Assistant.

### By hand

Copy `custom_components/smart_charging` to `config/custom_components/` and
restart Home Assistant.

## Set-up

Settings → Devices & services → **Add integration** → **Smart Charging**. The
set-up has three steps; the same steps change the settings later
(**Configure**).

| Step                   | Setting                         | Default | Meaning                                                               |
| ---------------------- | ------------------------------- | ------- | --------------------------------------------------------------------- |
| Predicted production   | Name of the system              |         | e.g. _Home battery_                                                   |
|                        | Predicted production tomorrow   |         | a sensor in kWh (Wh, MWh converted)                                   |
|                        | Predicted production today      |         | a sensor in kWh                                                       |
|                        | Period start, Period end        | 18:00, 06:00 | the evaluation period                                            |
| Battery and load       | Battery capacity                |         | Ah: a number, or an entity                                            |
|                        | Battery voltage                 |         | V: a number, or an entity                                             |
|                        | Unit of the expected load       | kWh     | kWh, or % of the battery energy                                       |
|                        | Expected load                   |         | a number, or an entity, in that unit                                  |
| Charging and targets   | Minimum charge, Maximum charge  | 50 %, 97 % | the limits of the required charge                                  |
|                        | Minimum change to write         | 5       | percentage points                                                     |
|                        | Targets in %                    |         | `number` / `input_number` entities that get 0–100                     |
|                        | Targets as a fraction           |         | `number` / `input_number` entities that get 0–1                       |

An entity, when set, wins over the number next to it. Values written to a
target are rounded to its step and kept within its own minimum and maximum.

## Entities

For each system:

| Entity                      | Meaning                                                              |
| --------------------------- | -------------------------------------------------------------------- |
| Required charge             | the required charge, in %                                            |
| Required charge (fraction)  | the same, 0–1                                                        |
| Potential battery available | BA, in kWh                                                           |
| Predicted production used   | the prediction in the calculation (attribute: today or tomorrow)     |
| Battery energy              | V × Ah, in kWh                                                       |
| Expected load               | in kWh                                                               |
| Status                      | OK, outside the period, or why the calculation was skipped           |
| In evaluation period        | on during the period                                                 |

## Languages

English. Ukrainian, Belarusian and the other official languages of the EU are
to come.

## Development

Python 3.14, tests with `pytest-homeassistant-custom-component`:

```sh
pip install -r requirements_test.txt
pytest
ruff check . && ruff format --check .
python script/translations.py   # after editing strings.json
```

On Windows, see [AGENTS.md](AGENTS.md#tests-on-windows).

## License

Apache License 2.0.
