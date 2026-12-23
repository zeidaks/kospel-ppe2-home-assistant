# Firmware updates over WiFi (OTA)

[← Back to overview](../README.md)

Once v0.7 or newer is on the Pico, new versions of `kospel.py` can be sent **over MQTT**. No cable is needed, and the heater doesn't have to be opened.

## Usage

On a PC with Python and `paho-mqtt` (`pip install paho-mqtt`), with `secrets.py` (the same format as on the Pico) in the same folder as `ota_send.py`:

```
python3 tools/ota_send.py firmware/kospel.py
```

Expected output:

```
Pico: OK running 0.7.1
Sūta firmware/kospel.py: 14102 B, crc db61f6b3
Pico: begin 14102
Pico: OK installed, restarting
Pico: OK running 0.8
Atjaunināts un darbojas ✅
```

("Sūta" = sending, "Atjaunināts un darbojas" = updated and running.)

## Message format

This is exactly what `tools/ota_send.py` sends. All messages use **QoS 1** and are **not retained**. The Pico subscribes to `kospel/ota/#`.

1. **`kospel/ota/begin`**: payload `"<size> <crc32 as 8 lowercase hex digits>"`, e.g. `"14102 db61f6b3"`.
   - The CRC is `zlib.crc32(data) & 0xFFFFFFFF`.
   - The Pico opens `kospel_new.py` and replies `begin <size>` on `kospel/ota_status`.
2. **`kospel/ota/chunk`**: payload `b"<n>:" + base64(data[n*768:(n+1)*768])`.
   - `n` starts at 0 and goes strictly in order; the sender waits 0.15 s between chunks.
   - If a chunk is out of order, the Pico answers `ERR seq <n>`.
3. **`kospel/ota/end`**: payload `"1"`. The Pico then:
   1. checks the size and CRC32. On failure it reports `ERR size/crc …`, and the old version stays;
   2. runs `compile()` on the new file. A syntax error gives `ERR …`, and the old version stays;
   3. renames `kospel.py` → `kospel_old.py` and `kospel_new.py` → `kospel.py`;
   4. writes the marker file `trying` = `0`;
   5. publishes `OK installed, restarting`, then does a **clean reset**.

Any MQTT client can do this, including Home Assistant's `mqtt.publish` service. The Pico doesn't care which client the messages come from.

## Automatic rollback (`main.py`)

| Boot | `trying` | Action |
|---|---|---|
| First boot after the update | `0` | Set it to `1`, then start the new version |
| The new version reaches MQTT | — | It deletes `trying` and publishes `OK running <version>` |
| Another boot while `trying` = `1` | `1` | **Rollback:** `kospel.py` → `kospel_bad.py`, `kospel_old.py` → `kospel.py` |

`boot_log.txt` on the Pico records `start`, `wifi True/False`, `mqtt connecting/connected`, `ota installed`, `clean reset`, `main: trying=…` and `main: ROLLBACK`.

> Limitation: if WiFi or the broker happens to be down during that first boot, even a good version is rolled back. Just send it again.

## Recovery over USB

```
P=/dev/cu.usbmodemXXXX      # COMx on Windows
mpremote connect $P exec "open('nostart','w').write('1')" + reset
sleep 4
mpremote connect $P fs cp firmware/kospel.py :kospel.py + exec "import os; os.remove('nostart')" + reset
```

> Any `mpremote exec` interrupts the running program and leaves the Pico at the REPL; the LED stops blinking. **Always end with `reset`.**

**Last resort:** hold **BOOTSEL** while plugging in the USB cable, and copy the MicroPython `.uf2` to the `RP2350` drive.

## Bugs found while building OTA

Each one was found with `boot_log.txt`:

1. The rollback logic treated the very first boot of a new version as a failure. Fixed with the two-stage `trying` marker (`0` → `1`).
2. The marker was written with `open(...).write(...)` and never closed, so it was **empty** after the immediate reset. Fixed with `with open(...)`.
3. After a reset triggered from inside the program while WiFi was connected, the WiFi chip **didn't reconnect** (`wifi False`). Fixed with `clean_reset()` (MQTT disconnect, `wlan.active(False)`, then reset) and by restarting the WiFi chip before each attempt.

Next: [The journey →](journey.md)
