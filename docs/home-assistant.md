# Home Assistant integration (MQTT)

[← Back to overview](../README.md)

![Kospel PPE2 dashboard in Home Assistant](../images/ha-dashboard.jpg)

*An example dashboard built from these entities. It also has cost per hour and today's kWh / €, calculated in HA from the power sensor and the electricity price.*

## Requirements

- The **Mosquitto broker** add-on, and the **MQTT integration** enabled in Home Assistant.
- An HA user for the Pico. Its name and password go into `secrets.py` on the Pico.
- Why not ESPHome? ESPHome support for the RP2350 (Pico 2 W) was limited, and the heater's write frame isn't standard Modbus anyway. So the bridge uses **MicroPython + MQTT discovery**.

## MQTT topics

| Topic | Direction | Content |
|---|---|---|
| `kospel/status` | Pico → | Retained availability. `online` = a valid heater reply within the last 5 s; otherwise `offline`. It's also the LWT |
| `kospel/state` | Pico → | Retained JSON, e.g. `{"setpoint": 55, "tin": 16, "tout": 54, "flow": 4.42, "power": 93, "power_w": 13950, "regs": [...]}` |
| `kospel/setpoint/set` | → Pico | `30`–`60`; anything else is ignored |
| `kospel/restart` | → Pico | `1` = clean restart |
| `kospel/debug` | Pico → | `<ms> pico_write XX`, `<ms> disp_write <frame>`, `disp_write_muted …`, `mute_start`, `mute_end` |
| `kospel/ota/begin`, `kospel/ota/chunk`, `kospel/ota/end` | → Pico | Firmware update (see [ota.md](ota.md)) |
| `kospel/ota_status` | Pico → | Retained: `begin …`, `OK installed, restarting`, `OK running X`, `ERR …` |

- **Discovery topics:** `homeassistant/<component>/kospel_ppe2/<object>/config`, with `unique_id` = `kospel_<object>`.
- **Device:** "Kospel PPE2", manufacturer Kospel, model "PPE2 09/12/15 kW", `sw_version` = firmware version.

## Entities

The names are in Latvian; rename them in HA if you like.

| Entity | Name | Unit | Source |
|---|---|---|---|
| `number.kospel_ppe2_iestatita_temperatura` | Iestatītā temperatūra (set temperature) | °C, 30–60, step 1 | r6, writes to reg 11 |
| `sensor.kospel_ppe2_ieejas_temperatura` | Ieejas temperatūra (inlet temperature) | °C | r2 |
| `sensor.kospel_ppe2_izejas_temperatura` | Izejas temperatūra (outlet temperature) | °C | r3 |
| `sensor.kospel_ppe2_plusma` | Plūsma (flow) | L/min | r4 × 0.092 |
| `sensor.kospel_ppe2_sildisanas_jauda` | Sildīšanas jauda (heating power) | % | r5 |
| `sensor.kospel_ppe2_sildisanas_jauda_w` | Sildīšanas jauda W (heating power) | W, device_class power | r5 × 150 |
| `binary_sensor.kospel_ppe2_karstais_udens_tek` | Karstais ūdens tek (hot water running) | on/off | flow > 0 or power > 0 |
| `button.…restart` | Restartēt Pico (restart Pico) | | `kospel/restart` |
| `sensor.kospel_ppe2_registri_diagnostika` | Reģistri (registers, diagnostic) | | all 13 registers |

All entities share `kospel/status` for availability.

## Energy dashboard

1. Create a **Riemann sum integral** helper on the W sensor: method **left**, unit prefix **k**, time unit **hours**. This gives kWh.
2. Add it to the Energy dashboard as individual device consumption.
3. With an electricity price sensor (e.g. Nord Pool), you also get the cost of hot water.

## Tested behaviour

| Action | Result |
|---|---|
| Set 55 °C from HA | The heater accepts it; the display reboots once and then shows 55; the value holds |
| Turn the knob to 54 | HA shows 54 within about 1 s |
| Hot water running | Flow, power and "running" update; Tout follows the setpoint |
| Idle, nothing changing | The connection stays up. Checked well past Mosquitto's 90 s timeout, thanks to the 30 s keepalive |

Next: [OTA →](ota.md)
