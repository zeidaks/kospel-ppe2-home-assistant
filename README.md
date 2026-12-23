# Kospel PPE2 → Home Assistant

Reverse-engineering the **Kospel PPE2** electronic instantaneous (flow) water heater, and connecting it to **Home Assistant** with a Raspberry Pi Pico 2 W.

With this project you can:
- read the **set temperature, inlet and outlet temperature, flow and heating power** in Home Assistant;
- **change the set temperature from Home Assistant**, while the original knob and display keep working.

The heater speaks plain **Modbus RTU** between its main board and its display panel. This repository documents the protocol, the board, the wiring and a working MicroPython firmware with MQTT auto-discovery and over-the-air updates.

> ⚠️ **Danger: 400 V three-phase, up to 15 kW.** The heater is connected to mains. Only open it with **all three phases switched off and verified dead**. Anything you connect is at your own risk, and it may void your warranty. This project is not affiliated with Kospel.

![The result: Kospel PPE2 dashboard in Home Assistant](images/ha-dashboard.jpg)

*The result: the heater in Home Assistant. You can see the set temperature, inlet and outlet temperatures, flow, power, energy and cost today, and the last 24 hours.*

---

## What was found (short version)

| Item | Result |
|---|---|
| Heater | Kospel PPE2 09/12/15 kW LCD 380V (this unit is set to 15 kW) |
| Main board MCU | Microchip **PIC18F45K22**, running at 3.3 V |
| Display ↔ board link | Connector **NAST2**: 4 wires (+5 V, RX, TX, GND), **3.3 V UART** |
| Protocol | **Modbus RTU, 9600 baud, 8N1**. The heater is slave address **3**; the display is the master |
| Read | The display polls 13 registers from address 15 every ~0.5 s: Tin, Tout, flow, power %, setpoint, … |
| Write | `03 10 00 0B 00 01 00 XX` + CRC sets the temperature to XX °C. **Non-standard:** there's no byte-count byte |
| Quirk | The display keeps its own copy of the setpoint and overwrites external changes. Solved: the bridge mutes the display for 6 s, the display re-syncs, then takes the new value |
| Bridge | Raspberry Pi Pico 2 W placed inline on the display's TX wire. MicroPython, MQTT discovery, watchdog, OTA |

## Documentation

1. **[Hardware: board, connectors, pinout](docs/hardware.md)**: what is on the board, and how every pin was traced.
2. **[Protocol: Modbus frames and register map](docs/protocol.md)**: everything needed to talk to the heater, including calibration.
3. **[Bridge: Pico 2 W wiring and firmware design](docs/bridge.md)**: how the inline bridge works, how it's powered and the fail-safe.
4. **[Home Assistant: MQTT topics and entities](docs/home-assistant.md)**.
5. **[OTA: updating the firmware over WiFi](docs/ota.md)**.
6. **[The journey: how it was reverse-engineered, the bugs and the version history](docs/journey.md)**.
7. **[Changelog: every firmware version and what changed](CHANGELOG.md)**. Every version is also a [GitHub Release](https://github.com/zeidaks/kospel-ppe2-home-assistant/releases) with its files.

## Repository layout

```
firmware/   MicroPython code for the Pico 2 W (kospel.py, main.py, secrets.example.py)
firmware/history/  every earlier firmware version, byte-exact (see CHANGELOG.md)
tools/      PC-side tools: UART sniffer, live monitor, direct setpoint writer, OTA sender, MQTT test
docs/       documentation
images/     board photos
```

## Quick start

1. Read the [hardware](docs/hardware.md) and [bridge](docs/bridge.md) pages **completely** before opening the heater.
2. Flash **MicroPython** (v1.29 was used) to a Raspberry Pi Pico 2 W.
3. Install the MQTT library on the Pico: `mpremote mip install umqtt.simple`.
4. Copy `firmware/secrets.example.py` to `secrets.py` and fill in your WiFi and MQTT details.
5. Upload all three files:
   ```
   mpremote cp firmware/kospel.py :kospel.py
   mpremote cp firmware/main.py :main.py
   mpremote cp secrets.py :secrets.py
   mpremote reset
   ```
6. Wire the Pico into the NAST2 cable as described in [bridge.md](docs/bridge.md).
7. The device **"Kospel PPE2"** appears in Home Assistant automatically through MQTT discovery. You need the Mosquitto broker and the MQTT integration.

## Status

Working and in daily use: reading, setting the temperature from HA, knob changes showing up in HA, and OTA updates. Firmware **v0.8**.

Open points:
- the permanent power supply for the Pico inside the heater;
- a bypass jumper (see [bridge.md](docs/bridge.md));
- a few registers whose meaning is still unknown (see [protocol.md](docs/protocol.md)).

Contributions from other Kospel owners are welcome: other models (PPE2 variants, PPVE, KDE …), register meanings, photos.

## License

MIT. See [LICENSE](LICENSE). Some code comments are in Latvian.
