# Smart Charging: calculation

> **Prediction only.** Smart Charging calculates from the _predicted_ solar
> production (Solar Forecast ML or another forecast sensor) and the
> _expected_ load. It never reads the actual or measured production. The aim
> is to decide, before the sun rises, how far to charge the battery from the
> grid.

One **system** is one battery set and its inverter. Each system is a separate
entry in Home Assistant, with its own settings and sensors; add as many as
needed.

The code follows this document: `calculation.py` holds sections 2–4 and 6 as
plain functions, `engine.py` reads the inputs and runs them (section 5).

## 1. Settings (per system)

| Variable          | Setting                       | Unit              | Source                                                         | Option                                          |
| ----------------- | ----------------------------- | ----------------- | -------------------------------------------------------------- | ----------------------------------------------- |
| `T_start`         | Period start                  | time              | setting, default 18:00                                         | `period_start`                                  |
| `T_end`           | Period end                    | time              | setting, default 06:00                                         | `period_end`                                    |
| `E_pred_today`    | Predicted production today    | kWh               | sensor (Solar Forecast ML)                                     | `pred_today_entity`                             |
| `E_pred_tomorrow` | Predicted production tomorrow | kWh               | sensor (Solar Forecast ML)                                     | `pred_tomorrow_entity`                          |
| `C_Ah`            | Battery capacity              | Ah                | a number, or an entity                                         | `battery_capacity`, `battery_capacity_entity`   |
| `U_V`             | Battery voltage               | V                 | a number, or an entity                                         | `battery_voltage`, `battery_voltage_entity`     |
| `L`               | Expected load                 | kWh or %          | a number, or an entity                                         | `expected_load`, `expected_load_entity`         |
| `L_unit`          | Unit of the expected load     | `kwh` / `percent` | setting                                                        | `expected_load_unit`                            |
| `RBC_min`         | Minimum charge                | %                 | setting, default 50                                            | `charge_min`                                    |
| `RBC_max`         | Maximum charge                | %                 | setting, default 97                                            | `charge_max`                                    |
| `Δ_min`           | Minimum change to write       | percentage points | setting, default 5                                             | `min_change`                                    |
| `targets[]`       | Targets                       |                   | `number` / `input_number` entities, each in `%` or `fraction`  | `targets_percent`, `targets_fraction`           |

An entity, when set, wins over the number. Energy sensors in Wh or MWh are
converted to kWh. The settings are checked: `T_start ≠ T_end`,
`RBC_min < RBC_max`, a capacity and a voltage above 0, and each value given as
a number or an entity.

## 2. Evaluation period

`t` is the current local time.

```
crosses_midnight = T_start > T_end

in_period(t) =
    T_start ≤ t  or  t < T_end     if crosses_midnight
    T_start ≤ t < T_end            otherwise
```

## 3. Choosing the predicted production

```
E_pred = E_pred_tomorrow   if crosses_midnight and t ≥ T_start   (evening, before midnight)
E_pred = E_pred_today      otherwise                             (after midnight, until T_end)
```

## 4. Calculation

```
E_batt  = U_V × C_Ah / 1000                  [kWh]  battery energy

E_load  = L                       if L_unit = kwh
E_load  = L / 100 × E_batt        if L_unit = percent   [kWh]

BA      = E_pred − E_load                    [kWh]  potential battery available

RBC_raw = 1 − BA / E_batt                           required charge, unlimited

RBCp    = min( max( RBC_raw, RBC_min / 100 ), RBC_max / 100 )   fraction 0…1
RBC_pct = RBCp × 100                                            %, 1 decimal
```

The limits:

- **BA < 0** (the expected load is larger than the predicted production):
  `RBC_raw > 1`, so the charge is `RBC_max` (97 %).
- `RBC_raw` below `RBC_min` (much sun predicted): the charge is `RBC_min`
  (50 %).
- In between, `RBCp` as calculated.

**Example:** `U_V = 48`, `C_Ah = 100` → `E_batt = 4.8 kWh`.
`E_pred = 3.0 kWh`, `E_load = 1.2 kWh` → `BA = 1.8 kWh` →
`RBC_raw = 1 − 1.8 / 4.8 = 0.625` → `RBCp = 0.625`, `RBC_pct = 62.5 %`.

## 5. When the integration calculates

- **In the period:** at `T_start`, at midnight (when the prediction used turns
  from tomorrow to today), at start-up, and whenever `E_pred_today`,
  `E_pred_tomorrow`, or the entities of `C_Ah`, `U_V` or `L` change. So it
  follows the prediction while it still moves at the start of the period.
- **Outside the period:** no calculation and no writing. The sensors keep
  their last values; the status is _Outside the period_. The end of the period
  needs no care: by then the sun is up.
- **Invalid input:** when an input is unavailable or not a number, or
  `E_batt ≤ 0`: no calculation, the sensors keep their last values, nothing is
  written, and the status gives the reason.

## 6. Writing to targets

Only in the period, after each calculation, for each target `k`:

```
value_k   = RBC_pct   if scale_k = %
value_k   = RBCp      if scale_k = fraction

value_k   = rounded to the step of the target, within its own min…max

current_k = state of target k, in %   (× 100 if scale_k = fraction)
new_k     = value_k, in %             (the same way)

write  if  current_k is not a number  or  | new_k − current_k | ≥ Δ_min
skip   otherwise
```

A write calls `number.set_value` or `input_number.set_value`. `Δ_min` is in
percentage points, whatever the scale of the target.

## 7. Entities (per system)

| Entity                     | Value                                                  |
| -------------------------- | ------------------------------------------------------ |
| Required charge            | `RBC_pct` (%)                                          |
| Required charge (fraction) | `RBCp`                                                 |
| Potential battery available| `BA` (kWh)                                             |
| Predicted production used  | `E_pred` (kWh), diagnostic; attribute `source`: `today` or `tomorrow` |
| Battery energy             | `E_batt` (kWh), diagnostic                             |
| Expected load              | `E_load` (kWh), diagnostic                             |
| Status                     | `ok`, `outside_period` or the reason, diagnostic       |
| In evaluation period       | on/off (binary sensor), diagnostic                     |

The sensors of values keep their last value outside the period and over a
restart of Home Assistant.
