# Hardware: main board, connectors, pinout

[← Back to overview](../README.md)

> ⚠️ All measurements below were made with the board **removed** or with **all three phases switched off**. Use the beeper (continuity) and Ω settings only on an unpowered board.

## The heater

- **Kospel PPE2 09/12/15 kW LCD 380V**, an electronic instantaneous water heater. The power level (9 / 12 / 15 kW) is selected with DIP switches; this unit is on **15 kW**.
- The front has an LCD and one **knob** (rotate and push). From the service manual:
  - heating starts automatically above **2.5 l/min** of flow;
  - to set the temperature: push and hold the knob ~3 s until the value flashes, turn it, then push to save;
  - holding for ~5 s opens the parameter menu. On this unit the menu is reached by turning the temperature down to 30 °C and holding.
- The display panel is connected to the main board with a cable on connector **NAST2**.

## Main board ("MSP 3.0v16")

![Main board front](../images/board-front.jpg)

| Part | Detail |
|---|---|
| MCU | **Microchip PIC18F45K22-I/PT**, TQFP-44 (date code 2033W40) |
| Clock | 4 MHz ceramic resonator, marked "400" |
| Power supply | A **mains transformer** (grey block printed "400V") feeds a **78M05G** 5 V regulator (DPAK), which feeds a **TC1108-33** 3.3 V LDO (SOT-223, marked "1108-33") |
| MCU supply voltage | **3.3 V** (VDD pins connect to the 1108-33 output) |
| Relay | Finder 43.41.7.009.2000, 9 V coil, 10 A 250 V. It drives terminal **BLOK** |
| Second green terminal | Has a wire loop, and is fed through an **optocoupler** with an M4 (1N4004) diode. It looks like an AC-voltage input. **Treat it as mains until proven otherwise.** |
| DIP switches | 2 × 4-way. Includes the power level setting |
| Other | Jumper JP2 (OFF), LEDs Q and E |

The supply is transformer-based, so the logic **appears to be galvanically isolated** from mains. Verify this yourself before connecting a computer: with the beeper, logic GND must show **OL** against every pin of the mains connector, and against BLOK and the wire-loop terminal.

| | |
|---|---|
| ![MCU, relay and DIP switches](../images/board-mcu-relay-dip.jpg) | ![PIC18F45K22](../images/mcu-pic18f45k22.jpg) |
| ![NAST connectors and regulators](../images/board-nast-regulators.jpg) | ![Board back side](../images/board-back.jpg) |

![Mains connector "MSP.81A" to the transformer](../images/board-mains-connector.jpg)

## Connectors

Pins are counted **from the top**: front side (chip side) facing you, transformer at the top. On the back side, the picture is mirrored.

| Connector | Pins | Function |
|---|---|---|
| **NAST2** | 4 | **Display / knob panel. 3.3 V UART, Modbus RTU** |
| NAST1 | 6 | **Not used** on the PPE2 (empty) |
| TEST | 3 | 1 = GND, 2 = PIC RC4 (pin 42), 3 = +5 V |
| PROG | 5 holes | PIC ICSP programming header |
| Tin / Tout | 2 + 2 | Inlet and outlet NTC temperature sensors |
| Q | 3 | Flow sensor |
| 10-pin IDC | 2×5 | To the power board (traces run to the MCU) |
| 6-pin clear connector ("MSP.81A") | 6 | Mains, to the transformer |

### NAST2 pinout (the important one)

| NAST2 pin | Signal | PIC pin (TQFP-44) |
|---|---|---|
| 1 | **+5 V** (78M05 output; powers the display) | — |
| 2 | **RX1**: display → heater | 1 (RC7/RX1) |
| 3 | **TX1**: heater → display | 44 (RC6/TX1) |
| 4 | **GND** | — |

- Measured idle level on the display's TX line: **3.24 V**. It's directly compatible with 3.3 V MCUs (ESP32, RP2040/RP2350).

### NAST1 (unused on the PPE2)

| pin | Connected to |
|---|---|
| 1 | 3.3 V (1108-33 output) |
| 2 | PIC pin 24 (RA5) |
| 3 | GND |
| 4 | nothing found by the beeper |
| 5 | PIC pin 26 (RE1) |
| 6 | not measured |

### Regulator pinouts

Hold the part with the marking readable and the legs pointing down.

- **78M05G (DPAK):** left = input (raw DC from the transformer), middle and metal tab = **GND**, right = **+5 V out**.
- **1108-33 (SOT-223):** left = input (from 5 V), middle and big tab = GND, right = **+3.3 V out**.

## How the pins were traced

1. **Beeper mode, power off.** One probe on the connector pin; with the other, walk along the PIC legs (press on the foot of the leg, not between legs).
2. **If nothing beeps**, switch to Ω mode and look for the lowest resistance. Data lines often have series resistors.
3. **The pin-numbering trap.** Pins were first counted **clockwise**, starting at the top edge with the pin-1 dot in the top-left corner. Microchip numbers them **counter-clockwise** from pin 1. Conversion for that counting:

   **real pin = 45 − counted number**

   This was confirmed when both VSS pins (6 and 29) came out right.
4. **Results:**
   - TEST 1 beeped with PIC pins 6, 9, 29 and 36: VSS plus two grounded unused pins. **So TEST 1 = GND.**
   - TEST 2 → **pin 42 (RC4/SDA1)**.
   - TEST 3 → no PIC pin. It's wired straight to NAST2 pin 1 and the 78M05 output. **So TEST 3 = +5 V.**
   - 1108-33 output → **pins 7 and 28 (VDD)**. **So the PIC runs at 3.3 V.**
   - NAST2 pin 2 → **pin 1 (RX1)**; NAST2 pin 3 → **pin 44 (TX1)**; NAST2 pin 4 → GND; NAST2 pin 1 → +5 V.

### Useful PIC18F45K22 TQFP-44 pins

| Pin | Function |
|---|---|
| 1 | RC7 / RX1 |
| 44 | RC6 / TX1 |
| 4 / 5 | RD6 / TX2, RD7 / RX2 |
| 37 / 42 | RC3 / SCL1, RC4 / SDA1 |
| 16 / 17 / 18 | PGC / PGD / MCLR (ICSP) |
| 6, 29 | VSS |
| 7, 28 | VDD |

Next: [Protocol →](protocol.md)
