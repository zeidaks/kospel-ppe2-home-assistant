# The journey: how it was reverse-engineered

[← Back to overview](../README.md)

This page records how the project actually went, including the wrong turns, so you can repeat it on a similar heater.

## 1. Research

- There is an existing Kospel integration ([kospel-cmi-lib](https://pypi.org/project/kospel-cmi-lib/), [ha-kospel-cmi](https://github.com/JanKrl/ha-kospel-cmi)). It is for **EKCO electric boilers with the C.MI module**, not for the PPE2 flow heaters.
- The PPE2 service manual gave the knob operation and showed that the display panel connects through **NAST2**.

## 2. Options considered

1. **No opening:** a 3-phase energy meter such as a Shelly Pro 3EM. This gives power and kWh only, with no control.
2. **Knob emulation:**
   - drive the encoder lines through optocouplers;
   - know the setpoint by "homing" (turn far down to the minimum, then count steps up);
   - listen to the encoder to notice manual knob turns.
3. **Sniff the display link.** ✅ This is the approach that was taken, and it turned out to be Modbus.

## 3. Tracing pins

The board was removed and photographed, then traced with a multimeter in beeper mode. See [hardware.md](hardware.md#how-the-pins-were-traced). Key moments:

- **Pin numbering:** the PIC legs were counted clockwise from the top edge, so every number had to be converted with `real = 45 − counted`.
- **TEST pin 1** beeped with four PIC legs. These turned out to be both VSS pins plus two grounded unused pins, which showed that TEST 1 is GND and also confirmed the conversion.
- **NAST2 pins 2 and 3** went straight to **RX1/TX1** (PIC legs 1 and 44). This was the clue that the display link is a hardware UART.
- **The PIC VDD** connects to the 3.3 V LDO, so all signals are 3.3 V. The display's TX was later measured at **3.24 V**.
- **NAST1** is empty on this model.

## 4. Sniffing

- **Setup:** a CP2102 USB-UART adapter on a Mac, with GND → NAST2 pin 4 and RX → pin 3.

![Sniffing setup: heater open, main board reinstalled, CP2102 on NAST2 feeding the laptop](../images/sniffing-setup.jpg)

*The sniffing setup: the heater is open, the main board is reinstalled, and the two wires from NAST2 go to the CP2102 adapter (red LED) on the laptop. The display shows the setpoint.*

- **Baud scan:** the automatic score picked **2400 baud, which was wrong**.
- **Looking at the raw data at 9600 baud** showed `03 03 1A …` + CRC. **The CRC matched, so the protocol was Modbus RTU.**
- **Knob monitor:** register 6 followed the knob, and a `03 10 00 0B …` write appeared on each change.
- **Moving RX to pin 2** showed the display's requests: the poll `03 03 00 0F 00 0D` and the write `03 10 00 0B 00 01 00 XX`. The write has **no byte-count byte**.
- **Hot water and bucket tests** identified flow and power (see [protocol.md](protocol.md#evidence-and-calibration)).
- **The settings menu** produced no traffic, so those settings live in the display.

## 5. First write

- The display's TX was disconnected and the adapter's TX connected to the board side of pin 2.
- **First attempt failed:** RX was on the wrong line, so only the display's own requests came back.
- **Second attempt worked:** 30 → 48, then 48 → 32 °C, both acked by the heater.

## 6. The bridge (Pico 2 W)

- **MicroPython v1.29.0**, plus `umqtt.simple` installed with `mip`.
- **Firmware versions** (the full details and every file are in the [changelog](../CHANGELOG.md) and the [releases](https://github.com/zeidaks/kospel-ppe2-home-assistant/releases)):

| Version | Change | Outcome |
|---|---|---|
| 0.1 | Forwarding, parsing, injection, discovery, watchdog, safe mode | Mosquitto: **"malformed packet"**. `umqtt.simple` counted the string length in *characters*, but Latvian letters are 2 bytes in UTF-8. Fixed by encoding payloads to bytes |
| 0.1 + fix | — | Device and entities appeared. Then **"exceeded timeout"**: there was no keepalive while nothing changed |
| 0.2 | 30 s ping, `kospel/debug`, restart button, `sw_version` | Folded into 0.3 |
| 0.3 | OTA over MQTT and a rollback `main.py` | Normal operation OK. OTA always rolled back (bug 1) |
| 0.4 | **Display resync** (`MUTE_MS = 6000`) | **Setting the temperature from HA now held**, and knob changes still reached HA |
| 0.5 | `boot_log.txt` | Showed `trying=` (empty) (bug 2) |
| 0.6 / 0.6.1 | Marker file closed properly | No rollback, but `wifi False` after the OTA reset (bug 3) |
| 0.7 / 0.7.1 | `clean_reset()`, WiFi chip restart on each attempt | **OTA works end-to-end** |
| **0.8** | Flow calibration × 0.092, new `power_w` sensor | Installed over OTA. **This is the current version** |
| 0.9 | Optional buzzer on GP15 | Not wanted; rolled back to 0.8 over OTA |

## 7. The setpoint kept jumping back

After the first write from HA, the heater accepted 55 °C, but about 2 s later it was back at 42. The `kospel/debug` log showed the display writing 42 itself about 1 s after the bridge's write.

**The key observation** came from the earlier CPU-to-heater test: after losing contact, the display reboots and **takes** the heater's value. So the bridge now goes silent towards the heater for 6 s after each write, and the display re-syncs to the new value. See [bridge.md](bridge.md#display-resync-trick).

## Lessons

- **Check the CRC** to confirm the baud rate. Don't trust a "looks repetitive" heuristic.
- **Log events with timestamps** (`kospel/debug`, `boot_log.txt`). Every hard bug here was found from a log, not by guessing.
- **MicroPython on RP2:** always close files before `machine.reset()`, and shut WiFi down cleanly before a software reset.
- **`mpremote exec` stops the running program.** Always finish with `reset`. (During debugging, a test file once overwrote the firmware and the LED stopped blinking.)
- A **safe-mode file** (`nostart`) plus a **watchdog** that only trusts the time-critical core makes the device safe to experiment on.

## Tools in this repository

| Tool | Purpose |
|---|---|
| `tools/kospel_sniff.py` | `ports` / `scan <port>` / `log <port> <baud>` with note markers |
| `tools/monitor.py` | Live register changes (9600 baud) |
| `tools/setp.py` | Read and write the setpoint directly over a USB-UART adapter (display TX disconnected). Set the port with `KOSPEL_PORT` |
| `tools/sp_test.py` | Sends a setpoint over MQTT and prints `kospel/debug` and `kospel/state` |
| `tools/ota_send.py` | OTA update over MQTT |

The tools that talk MQTT read `secrets.py` from their own folder.

[← Back to overview](../README.md)
