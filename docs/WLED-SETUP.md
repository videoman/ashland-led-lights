# Driving the string with WLED (GLEDOPTO controllers)

Tested on a GLEDOPTO ESP32 WLED controller (product page referenced: [GL-C-620WL](https://www.gledopto.com/gl-c-620wl.html); originally planned on an Elite 1D2P-EXMU).

GLEDOPTO controllers ship with WLED preconfigured for their own board. **Keep the factory relay, button and mic pin assignments. Change only the LED data pin to IO13** (see below). Screenshot each config page before changing anything.

## Data pin: use IO13 (3.3 V), not IO16 (5 V)

**Confirmed working: IO13. Not working: IO16.**

| Pin | Path on board | Data HIGH level | Result |
|---|---|---|---|
| IO16 (main LED terminal) | Through onboard level shifter | ~5 V (expected) | String did not decode the data |
| IO13 (DIY / expansion GPIO) | Raw ESP32 GPIO | 3.3 V | Works |

### Why (working theory)

- GLEDOPTO's main LED terminals typically pass the ESP32 signal through a buffer that outputs ~5 V logic. IO13 is the bare ESP32 pin at 3.3 V.
- WS2812-class ICs accept data up to about **VDD + 0.5 V**. Cheap fairy-light strings often run their ICs at ~3–4 V (series dropper resistor, or voltage drop along the thin wire). A 5 V data HIGH then exceeds the input limit and forward-biases the first IC's input clamp diode, which corrupts decoding and can back-power the IC through its data pin.
- Supporting evidence: with an IC at a true 5 V, a valid HIGH needs ≥ 0.7 × VDD ≈ 3.5 V, so 3.3 V data would be marginal or fail. Since 3.3 V decodes cleanly, the ICs are most likely running at roughly ≤ 4.7 V.
- The stock Ashland controller bit-bangs the line from its MCU, which most likely drives 3.3 V logic as well.

### To confirm (scope)

Record results here when measured:

| Measurement | Value |
|---|---|
| V+ to GND at first bulb, string lit | _TBD_ |
| Stock Ashland controller DO, HIGH level | _TBD_ |
| GLEDOPTO IO16, HIGH level | _TBD_ (expected ~5 V) |
| GLEDOPTO IO13, HIGH level | _TBD_ (expected ~3.3 V) |

Scope setup: DC coupled, ~1 V/div, ~500 ns/div, ground clipped at the controller. If IO16's HIGH > first-bulb V+ + ~0.5 V, the theory is confirmed.

### Notes

- **Check the first bulb** if the string was driven from IO16 for any length of time: over-voltage on DIN usually damages the first IC first. Make sure it still lights and passes data downstream.
- **IO13 is unbuffered.** Fine for a short lead. For longer data runs, add a **100–330 Ω series resistor** close to IO13 to tame ringing, and keep the ground solid.
- In WLED, set the LED output's data GPIO to **13** (Config → LED Preferences). If IO13 was assigned to a button/sensor in the factory config, clear that assignment first.

## Before connecting: power

- The controller passes its input voltage straight to the strip. **Feed it the same voltage as the original Ashland adapter** (check the label or measure V+ at the stock controller output). These strings are likely 5 V — 12/24 V will destroy them.
- Strip GND and controller GND must be common.

## Config → LED Preferences

| Setting | Value | Notes |
|---|---|---|
| LED type | WS281x | Timing matches WS2812B; WLED's 800 kHz output is compatible |
| **Color order** | **BGR** | Byte 0 = B, byte 1 = G, byte 2 = R (see `PROTOCOL.md`) |
| Length | 200 to start | Stock controller sends 200; adjust after the test below |
| **Data GPIO** | **13** | 3.3 V raw GPIO. Do not use IO16 (5 V level-shifted) — see above |
| Second output | Disable / length 0 if unused | "2P" = two ports |
| Max current (ABL) | Original adapter rating minus ~20% | Thin wire |
| LED current | WS2812 (55 mA) or lower | Fairy-light dies are often 20–30 mA at full white |
| Reverse | As needed | If effects run backward |

Do not derive color order from DSView gap grouping — it falsely suggests GRB because of the one-byte gap offset.

## Brightness

The stock firmware never exceeded `0xA0` (63%) for single colors or `0x7D` (49%) per channel for white. Start with default brightness ~128–160/255 and/or a conservative ABL limit.

WLED drives all pixels evenly. The stock controller ramped brightness along the string (likely voltage-drop compensation), so at high brightness expect the far end to be slightly dimmer/warmer. Fix with far-end power injection, or keep brightness capped.

## Pixel count test (200 vs 100)

1. Length 200, effect **Chase** or **Running**, slow speed, one color.
2. Watch:
   - Every bulb lights once per step, dot disappears for half the lap → 100 real pixels, firmware padded. Set length 100.
   - Two bulbs per step / 200 distinct positions → 200 ICs. Keep 200; use segment grouping = 2 if desired.
   - First bulb dark or odd → dummy/buffer IC. Set **Skip first LEDs = 1**.

## Optional

- **Audio reactive** ("MU" = mic): Config → Usermods → AudioReactive; mic pins should be prefilled by the factory config. Tune Gain/Squelch.
- **IR remote**: the Ashland remote won't map to WLED. Use GLEDOPTO's remote or a custom `ir.json`.

## Verify

Put the DSLogic on IO13 (ground connected) and run:

```bash
python3 dsl_ws281x_decode.py wled-red.dsl --order BGR --timing
```

Solid red should decode as `00 00 FF` (scaled by brightness) with WS2812B timing.
