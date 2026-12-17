# Driving the string with WLED (GLEDOPTO Elite 1D2P-EXMU)

GLEDOPTO Elite controllers ship with WLED preconfigured for their own board. **Keep the factory data GPIO, relay, button and mic pin assignments.** Screenshot each config page before changing anything.

## Before connecting: power

- The controller passes its input voltage straight to the strip. **Feed it the same voltage as the original Ashland adapter** (check the label or measure V+ at the stock controller output). These strings are likely 5 V — 12/24 V will destroy them.
- Strip GND and controller GND must be common.

## Config → LED Preferences

| Setting | Value | Notes |
|---|---|---|
| LED type | WS281x | Timing matches WS2812B; WLED's 800 kHz output is compatible |
| **Color order** | **BGR** | Byte 0 = B, byte 1 = G, byte 2 = R (see `PROTOCOL.md`) |
| Length | 200 to start | Stock controller sends 200; adjust after the test below |
| Data GPIO | Factory default | Use the output terminal it is mapped to |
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

Put the DSLogic on the GLEDOPTO data output (ground connected) and run:

```bash
python3 dsl_ws281x_decode.py wled-red.dsl --order BGR --timing
```

Solid red should decode as `00 00 FF` (scaled by brightness) with WS2812B timing.
