# Protocol: Modbus RTU on NAST2

[← Back to overview](../README.md)

## Summary

| Parameter | Value |
|---|---|
| Physical layer | 3.3 V TTL UART, point-to-point (**not** a shared bus) |
| Framing | **9600 baud, 8N1** |
| Protocol | **Modbus RTU** (CRC-16/MODBUS, little-endian) |
| Roles | The display is the **master**; the heater's main board is **slave address 3** |
| Poll rate | About every **0.5 s** |

Both 8N1 and 8E1 decode the same frames. Writes sent as **8N1** are accepted.

## Frames

### 1. Display → heater: read 13 holding registers from address 0x000F

```
03 03 00 0F 00 0D B5 EE
```

### 2. Heater → display: reply (31 bytes)

```
03 03 1A  <26 data bytes = 13 big-endian registers>  <CRC lo> <CRC hi>
```

Example (idle, setpoint 43 °C, both sensors at 22 °C):

```
03 03 1A 00 00 00 01 00 16 00 16 00 00 00 00 00 2B 00 96 00 96 00 00 00 00 00 00 00 62 26 CF
→ [0, 1, 22, 22, 0, 0, 43, 150, 150, 0, 0, 0, 98]
```

### 3. Display → heater: set temperature

The display sends this **only when the knob changes the value**.

```
03 10 00 0B 00 01 00 XX  <CRC lo> <CRC hi>          XX = temperature in °C
```

> ⚠️ This is **not standard Modbus**. Function 0x10 (write multiple registers) normally carries a **byte-count** byte (`02`) before the data. Kospel leaves it out. A standard Modbus library (including ESPHome's) would send a different frame, so build this frame by hand.

Examples:

| °C | Frame |
|---|---|
| 32 | `03 10 00 0B 00 01 00 20 E4 06` |
| 42 | `03 10 00 0B 00 01 00 2A 64 01` |
| 47 | `03 10 00 0B 00 01 00 2F A4 02` |
| 48 | `03 10 00 0B 00 01 00 30 E5 CA` |

### 4. Heater → display: acknowledge

```
03 10 00 0B 00 01 71 E9
```

### What does not appear on the bus

The display's **settings menu** (turn to 30 °C, then hold) produces **no bus traffic at all**. Those settings are stored in the display itself.

## Register map

The setpoint is **written to address 11 (0x0B)** and **read back at address 21**.

| Index in reply | Address | Meaning | Confidence |
|---|---|---|---|
| 0 | 15 | 0 | unknown |
| 1 | 16 | 1 | unknown |
| 2 | 17 | **Inlet water temperature (Tin), °C** | confirmed |
| 3 | 18 | **Outlet water temperature (Tout), °C** | confirmed |
| 4 | 19 | **Flow, 0.1 L/min** (reads ~8 % high; × 0.092 gives real L/min) | confirmed by bucket test |
| 5 | 20 | **Heating power, % of rated power** (15 kW here) | confirmed by calculation |
| 6 | 21 | **Setpoint, °C** | confirmed |
| 7 | 22 | 150; seen 160 and 162 | unknown (power limit?) |
| 8 | 23 | 150 | unknown |
| 9–11 | 24–26 | 0 | unknown |
| 12 | 27 | 98 | unknown |

## Evidence and calibration

### Knob test
- r6 went 45 → 52 → 50 as the knob was turned.
- Each change produced one display write `03 10 00 0B 00 01 00 XX`.

### Hot water test (setpoint 47 °C)

| Register | Idle | Water running |
|---|---|---|
| r2 (Tin) | 22 | 19 → 12 (cold mains water arriving) |
| r3 (Tout) | 22 | 48–50 |
| r4 | 0 | 43 / 44 |
| r5 | 0 | 55 → 68 (rising as Tin dropped) |

### Bucket test (setpoint 60 °C)

| Test | Bucket | Real flow | r4 | r4 / 10 |
|---|---|---|---|---|
| Full tap | 6 L in 81 s | **4.44 L/min** | 48 | 4.8 (+8 %) |
| Half tap | 8 L in 186 s | **2.58 L/min** | 28 | 2.8 (+8 %) |

So r4 is proportional to flow, with a constant +8 % error. The firmware uses `r4 × 0.092`.

### Power check

The power needed is flow × 4.19 kJ/(kg·°C) × temperature rise.

| Test | Water | Power needed | r5 | Implies 100 % = |
|---|---|---|---|---|
| Full | 4.44 L/min, 16 → 60 °C | 13.6 kW | 93 % | 14.7 kW |
| Half | 2.58 L/min, 7 → 60 °C | 9.5 kW | 67 % | 14.2 kW |

So **r5 is the percentage of rated power** (15 kW), and power in W = r5 × 150.

## The display fights external writes

If anything other than the display writes a new setpoint, the display notices the difference on its next poll and **writes its own value back** about 1 s later:

```
4.26 s  external write 55 (0x37)
4.81 s  heater reports setpoint 55
5.17 s  display writes 03 10 00 0B 00 01 00 2A 64 01   (42)
6.79 s  heater reports setpoint 42
```

The display does take the heater's value when it **reconnects** after losing communication; it shows its boot or firmware screen and then the heater's value. The bridge uses this: see [bridge.md](bridge.md#display-resync-trick).

## Sniffing it yourself

You need any 3.3 V USB-UART adapter (a CP2102 was used here).

![CP2102 adapter: use only GND and RXI for listening](../images/cp2102.jpg)

- **Listen:** adapter **GND → NAST2 pin 4** and **RX → NAST2 pin 3** (heater replies) or **pin 2** (display requests). **Do not connect TX or VCC.**
- `tools/kospel_sniff.py scan <port>` tries the common baud rates.
  - Note: its score heuristic preferred 2400 baud, which was **wrong**. Slow baud rates always produce clean-looking repeats.
  - The right speed (9600) is the one where the frames decode **and the CRC matches**.
- `tools/kospel_sniff.py log <port> 9600` records packets. Type a note and press Enter to insert a marker, e.g. `40 -> 41`.
- `tools/monitor.py <port>` prints only the registers that changed.
- **To see both directions on one adapter:** diode-OR the two lines. Two 1N4148 / BAT54 diodes, cathodes towards the NAST pins, joined at the adapter's RX, with a 10 kΩ pull-up to 3.3 V. The display and the heater take turns, so they never collide.
- **To write from a PC** (`tools/setp.py`):
  - the display's TX must be **disconnected**, because it actively drives the line;
  - adapter TX → NAST2 pin 2 on the **board side**, RX → pin 3.
  - While disconnected, the display shows no value. After reconnecting, it reboots and shows the heater's value.

Next: [Bridge →](bridge.md)
