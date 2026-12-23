# Bridge: Raspberry Pi Pico 2 W inline on NAST2

[← Back to overview](../README.md)

## Why inline, and why a Pico 2 W

- The link is a **point-to-point UART**, not a bus. The display actively drives its TX line, so a second device can't simply "talk" on it as well.
- To inject commands, the bridge must sit **in series** on the display → heater line. It forwards everything from the display, and adds its own frames in the quiet gaps.
- The Pico 2 W (RP2350) has two hardware UARTs, WiFi, 3.3 V I/O that matches the PIC, and a second CPU core. That core is dedicated to the time-critical forwarding.

| | |
|---|---|
| ![Pico 2 W front](../images/pico2w-front.jpg) | ![Pico 2 W back with pin labels](../images/pico2w-back.jpg) |

## Wiring

**Cut NAST2 pin 2** between the display and the board (or better, make an adapter harness so the original cable stays intact).

| Pico pin (label) | Pin no. | Connects to |
|---|---|---|
| **GP5** (UART1 RX) | 7 | NAST2 pin 2, **display side** (display TX) |
| **GP0** (UART0 TX) | 1 | NAST2 pin 2, **board side** (heater RX1) |
| **GP1** (UART0 RX) | 2 | NAST2 pin 3 (heater TX1). **It stays connected to the display too** |
| **GND** | 3 | NAST2 pin 4 |
| GP4 (UART1 TX) | 6 | Unused. Reserved in case pin 3 is ever routed through the Pico (`PIC_TO_DISPLAY_THROUGH_PICO = True`) |
| VSYS | 39 | Power, see below |

```
Display TX ──(pin 2, display side)──► GP5
                                      GP0 ──► pin 2, board side ──► heater RX1
Display RX ◄──────── pin 3 ───────────┬──── heater TX1
                                      └──► GP1
GND ─────────────── pin 4 ─────────────── Pico GND
+5 V ────────────── pin 1 ─────────────── display only (not the Pico, see power)
```

- Every signal is 3.3 V, so **no level shifting** is needed. A 220 Ω–1 kΩ series resistor on each data line is optional protection against wiring mistakes.
- **Check with the beeper before powering on:**
  - GP5 ↔ display side of pin 2: beeps;
  - GP0 ↔ board side of pin 2: beeps;
  - **GP5 ↔ GP0: must NOT beep** (proves the cut is real);
  - GP1 ↔ pin 3: beeps;
  - GND ↔ pin 4: beeps.

### Bypass jumper (recommended)

If the Pico dies or loses power, the display can't reach the heater, and the knob stops working.

- Put a **2-pin header with a removable jumper** (or a small switch) between the two cut ends of pin 2.
- Normal operation: jumper **off**.
- Pico broken: jumper **on**, and unplug the GP0 wire so it doesn't fight the display. Everything is factory-wired again.

## Powering the Pico (still open)

The Pico 2 W draws about 50–100 mA on average, with short WiFi peaks of about 200–300 mA. Options:

1. **NAST2 pin 1 (+5 V) → VSYS.** Simplest, but it loads the board's 78M05 (max ~500 mA, no heatsink). After ~30 min, check that pin 1 stays ≥ 4.8 V and the regulator isn't too hot.
2. **Recommended:** a small buck module (Mini-360 / MP1584) set to **5.0 V before connecting**, fed from the 78M05 **input** (raw transformer DC, probably 10–15 V; measure first) → VSYS.
3. An isolated 230 V → 5 V module (HLK-PM01) from mains. **This is mains wiring; only if you are competent.**

Do **not** use the board's 3.3 V rail; its small LDO also feeds the PIC. The Pico has a diode between VBUS and VSYS, so USB can stay connected while testing.

## Firmware design (`firmware/kospel.py`)

### Core 1: the time-critical loop (`_thread`)

- **Forwarding:** every byte from the display (UART1 RX) is written straight to the heater (UART0 TX).
- **Parsing:**
  - collects heater replies from UART0 RX and splits frames on a **4 ms gap**;
  - checks the CRC;
  - decodes the 13 registers.
- **Setpoint injection:**
  - waits until **20 ms after a heater reply** and **20 ms of silence** from the display;
  - sends `03 10 00 0B 00 01 00 XX` + CRC;
  - waits up to **150 ms** for the ack, and retries up to **3 times**.
- **Logging:** every display write and every Pico write goes to the MQTT topic `kospel/debug`.

### Display resync trick

The display overwrites external changes (see [protocol.md](protocol.md#the-display-fights-external-writes)). So after the heater acks the bridge's write:

1. The bridge **stops forwarding display → heater for `MUTE_MS = 6000`**. This also swallows the display's "correction" write.
2. The display gets no replies, loses communication and **reboots** (it shows its firmware-version screen).
3. Forwarding resumes. The display reconnects, reads the heater's new value, and **takes it as its own**.

Side effects:
- the display restarts for a few seconds after each change from HA;
- the HA entities go "unavailable" briefly, because the link is quiet.

Hot water keeps running. Turning the knob is unaffected; the display behaves as before.

### Core 0: network

- WiFi plus MQTT (`umqtt.simple`), with Home Assistant **auto-discovery**.
- State is published as JSON when it changes (at most every 2 s), and re-sent every 60 s.
- **Keepalive:** `ping()` and a re-published status every 30 s. Without it, Mosquitto drops the client after 90 s of silence ("exceeded timeout").
- **Watchdog, 8 s:** it's only fed while core 1's heartbeat is less than 3 s old, so a hang on either core resets the Pico.
- **Clean reset:** MQTT disconnect, `wlan.disconnect()`, `wlan.active(False)`, then `machine.reset()`. Without this, the WiFi chip did not reconnect after a soft-triggered reset. The WiFi chip is also restarted before every reconnect attempt.

### `firmware/main.py`

- **Safe mode:** if a file called `nostart` exists, nothing starts. Use this for maintenance over USB.
- **OTA rollback:** see [ota.md](ota.md).
- An exception at import is logged to `err.txt`, then the Pico waits 5 s and resets.

### Configuration constants

| Constant | Value | Meaning |
|---|---|---|
| `ADDR` | 3 | Modbus slave address |
| `SP_MIN`, `SP_MAX` | 30, 60 | Allowed setpoint range |
| `MUTE_MS` | 6000 | Display resync pause after a write. It could probably be shorter; not tuned yet |
| `FLOW_K` | 0.092 | r4 → L/min |
| `RATED_W` | 15000 | 100 % power in W (match your DIP setting) |
| `PIC_TO_DISPLAY_THROUGH_PICO` | False | Pin 3 is only listened to; it's not routed through the Pico |

### Known limitation

Pin 3 goes directly to the display, so the heater's **ack for the bridge's own write also reaches the display**. In practice this has been harmless.

Next: [Home Assistant →](home-assistant.md)
