# Changelog: Pico 2 W bridge firmware

[← Back to overview](README.md)

Every version is kept, byte-exact, in [`firmware/history/`](firmware/history/). Each version also has a matching [GitHub Release](https://github.com/zeidaks/kospel-ppe2-home-assistant/releases) with its files attached.

- **The current version is v0.8:** `firmware/kospel.py` + `firmware/main.py`.
- **Verification:** sizes and CRC32 checksums (see the end of this page) are the ones confirmed by the OTA transfers to the Pico (v0.3, v0.5, v0.6.1, v0.7.1, v0.8), by backups on the development Mac (v0.4, v0.7.1, v0.8, v0.9), or by the original upload (v0.1, 8626 bytes).
- **`main.py`** changed less often than `kospel.py`; each release says which `main.py` goes with it.

---

## v0.9 (not used)

*Prerelease. Never meant for use.*

- Adds an optional active buzzer on **GP15**, which double-beeps when the setpoint is changed from HA.
- Adds an HA switch, "Pīkstiens pie HA izmaiņām" (beep on HA changes).

It was installed over OTA by an interrupted command, then **rolled back to v0.8**. The buzzer was not wanted.

## v0.8 (current)

- **Flow calibration:** `flow = r4 × 0.092` L/min (`FLOW_K`). The bucket test showed the raw r4 / 10 reads 8 % high.
- **New sensor "Sildīšanas jauda W"** (heating power): `power_w = r5 × RATED_W / 100`, with `RATED_W = 15000` and `device_class: power`, so it can feed an energy (kWh) integral.
- **First update installed purely over OTA.**
- `main.py`: `main_v0.6.py`.

## v0.7.1 (and v0.7)

- **`clean_reset()`:** MQTT disconnect, `wlan.disconnect()`, `wlan.active(False)`, 1 s pause, then `machine.reset()`. Before this, the WiFi chip didn't reconnect after a reset triggered from inside the program (`boot_log`: `wifi False`).
- `wifi()` restarts the WiFi chip (`active(False)` → `active(True)`) before every connection attempt.
- The "Restartēt Pico" button now uses `clean_reset()` instead of a raw `machine.reset()`.
- **OTA confirmed working end-to-end:** v0.7 installed v0.7.1 over MQTT and reported `OK running 0.7.1`. v0.7 and v0.7.1 differ only in the version string.
- `main.py`: `main_v0.6.py`.

## v0.6.1 (and v0.6)

- The OTA marker file is written with `with open("trying", "w") as tf: tf.write("0")`. The earlier `open(...).write(...)` was never closed, so the file was **empty** after the immediate reset, and `main.py` rolled back.
- `main.py` (`main_v0.6.py`): the same fix for the `1` marker.
- Result: no more false rollback, which exposed the WiFi-after-reset bug fixed in v0.7. v0.6 and v0.6.1 differ only in the version string.

## v0.5

- **`boot_log.txt`** on the Pico, which records `start`, `wifi True/False`, `mqtt connecting/connected`, `mqtt err`, `ota installed`; the file rotates above 3 kB.
- `main.py` (`main_v0.5.py`) logs `main: trying=…` and `main: ROLLBACK`.
- This log found the empty-marker bug (`main: trying=` followed by `ROLLBACK`).

## v0.4

- **Display resync trick (`MUTE_MS = 6000`):**
  - after the heater acks a setpoint written by the Pico, the Pico stops forwarding display → heater traffic for 6 s;
  - this swallows the display's "correction" write;
  - the display loses contact, reboots, and adopts the heater's new value.
  - **Fixes the setpoint jumping back** (for example 55 → 42 about 2 s after a change from HA).
- New debug events: `mute_start`, `mute_end`, `disp_write_muted`.
- `main.py`: `main_v0.4.py`. This is the two-stage rollback `main.py` (`trying` `0` → `1`), plus logging of import errors to `err.txt`.

## v0.3 (and the "trying-fix")

- **OTA over MQTT:**
  - topics `kospel/ota/begin|chunk|end`, status on `kospel/ota_status`;
  - 768-byte base64 chunks, then a size and CRC32 check, then `compile()`;
  - `kospel.py` → `kospel_old.py`, then a reset.
- After the update, the new version deletes `trying` and publishes `OK running <version>`.
- Includes everything from v0.2. **This was the first version uploaded from the Mac.**
- **Known bug:** `main_v0.3.py` rolled back as soon as it saw `trying` together with `kospel_old.py`, so every OTA update was undone at its very first boot.
- **`kospel_v0.3_trying-fix.py`:** the same version string, but it writes `trying = "0"`. It goes with the two-stage `main_v0.4.py`.

## v0.2 (never installed)

*Prerelease. It couldn't be uploaded: the Pico wasn't reachable over USB at the time. All of it went into v0.3.*

- **MQTT keepalive:** `client.ping()`, plus a re-published availability, every 30 s. Fixes Mosquitto's "exceeded timeout" disconnects while nothing changes.
- **`kospel/debug`:** time-stamped `disp_write <frame>` (setpoint writes from the display) and `pico_write XX`.
- **"Restartēt Pico" button** (`kospel/restart`).
- `sw_version` in the HA device info.

## v0.1.1

- **UTF-8 fix:** discovery and state payloads are encoded to bytes before `publish()`. `umqtt.simple` computes the packet length with `len()` of the *string*, and Latvian letters (ā, ī, ū, ē, ģ) are 2 bytes in UTF-8. Mosquitto rejected the packets with **"malformed packet"**.
- After this the device and its entities appeared in HA. **Known issue:** "exceeded timeout" after ~90 s without changes (fixed in v0.2/v0.3).
- `main.py`: `main_v0.1.py`.

## v0.1

- **First version.**
  - Core 1: display → heater forwarding, heater reply parsing (CRC, 13 registers), and setpoint injection 20 ms after a reply, with ack and 3 retries.
  - Core 0: WiFi, MQTT with HA auto-discovery (setpoint number, Tin, Tout, flow, power %, "hot water running", diagnostic registers).
  - An 8 s watchdog, fed only while core 1 is alive.
- `main_v0.1.py`: safe mode. If a file called `nostart` exists, nothing starts.
- **Known issue:** "malformed packet" (fixed in v0.1.1).

---

## File checksums

| File | Bytes | CRC32 |
|---|---|---|
| `kospel_v0.1.py` | 8626 | `6d9483a4` |
| `main_v0.1.py` | 146 | `c7d30566` |
| `kospel_v0.1.1.py` | 8658 | `cae0993a` |
| `kospel_v0.2.py` | 9971 | `f1fccb42` |
| `kospel_v0.3.py` | 12193 | `f55e2560` |
| `main_v0.3.py` | 549 | `b203789c` |
| `kospel_v0.3_trying-fix.py` | 12193 | `3f67d058` |
| `main_v0.4.py` | 1032 | `eb5a0aaa` |
| `kospel_v0.4.py` | 12716 | `1003e873` |
| `kospel_v0.5.py` | 13235 | `150b1da4` |
| `main_v0.5.py` | 1216 | `3820853d` |
| `kospel_v0.6.py` | 13266 | `831f9635` |
| `kospel_v0.6.1.py` | 13268 | `a76c7d28` |
| `main_v0.6.py` | 1243 | `b1e742ae` (same as `firmware/main.py`) |
| `kospel_v0.7.py` | 13689 | `12ea2ab8` |
| `kospel_v0.7.1.py` | 13691 | `1bdec59b` |
| `kospel_v0.8.py` | 14102 | `db61f6b3` (same as `firmware/kospel.py`) |
| `kospel_v0.9.py` | 15482 | `d7f656de` |

*Note: on the device, `main_v0.1.py` was originally written with Windows (CRLF) line endings. The copy here uses LF, which makes no difference to MicroPython.*
