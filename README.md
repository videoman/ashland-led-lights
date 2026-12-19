# ashland-led-lights

Docs on decoding and controlling Ashland LED string lights.

Target: **Ashland "100ct Color Changing Music Sync LED String Lights"** (Michaels SKU 10825360). Plug-in, remote, music sync.

## TL;DR

The stock controller drives the string with a **WS2812-compatible one-wire NRZ protocol**, bit-banged by its MCU.

| Item | Value |
|---|---|
| Encoding | High-pulse width, MSB first, idle LOW |
| `0` bit | ~350 ns HIGH / ~770 ns LOW |
| `1` bit | ~790–850 ns HIGH / ~580–650 ns LOW |
| Bits per pixel | 24 |
| **Wire color order** | **B, G, R** (as latched by the ICs) |
| Pixels per frame | **200** (string is sold as "100ct" — see open questions) |
| Frame duration | ~7.0 ms (single colors), ~7.6 ms (white) |
| Inter-byte gap | ~2.0 µs (firmware loop, ignored by ICs) |
| Inter-pixel gap | ~5.1 µs (falls after byte 0 of each pixel — see quirks) |
| Refresh | Only on change; static colors send one frame and go idle |
| Brightness cap | `0xA0` (63%) single colors, `0x7D` (49%) per channel for white |
| Spatial ramp | Pixels 0–167 ramp `0x46`→`0xA0`, pixels 168–199 flat at max |
| **Data logic level** | **3.3 V works; 5 V level-shifted outputs do not** |

Any WS2812B driver (WLED, FastLED, NeoPixel) works — set color order **BGR** and drive the data line with **3.3 V logic**.

> **GLEDOPTO users:** use the raw **IO13** GPIO for data, not the main IO16 LED terminal. IO16 is level-shifted to ~5 V and the string's ICs would not decode it. IO13 (3.3 V) works. See [`docs/WLED-SETUP.md`](docs/WLED-SETUP.md).

## Repo layout

```
dsl_ws281x_decode.py        Standalone DSView .dsl -> pixel decoder (no sigrok needed)
docs/PROTOCOL.md            Full protocol analysis and per-color decode results
docs/CAPTURE-NOTES.md       How the captures were taken, and the bad-ground lesson
docs/WLED-SETUP.md          Driving the string from a GLEDOPTO WLED controller (use IO13 / 3.3 V data)
captures/clean-100mhz/      Good captures: red, green, blue, white, yellow (DSLogic U3Pro32, 100 MHz, 50 ms)
captures/bad-ground/        Captures with a floating ground (60 Hz hum) — kept as a reference
decoded/                    Decoder output (.txt dumps + .csv) for each clean capture
```

## Decoder quick start

Requires Python 3 + numpy.

```bash
python3 dsl_ws281x_decode.py captures/clean-100mhz/red-50ms-100mhz.dsl --order BGR --timing
python3 dsl_ws281x_decode.py capture.dsl --csv pixels.csv
python3 dsl_ws281x_decode.py capture.dsl --bits 32        # RGBW strips
python3 dsl_ws281x_decode.py capture.dsl --probe 1        # other channel
```

Options: `--thresh` (0/1 split, ns, default 560), `--reset` (frame-ending LOW, µs, default 50), `--glitch` (drop pulses shorter than this, ns, default 100), `--quiet`.

The decoder cuts pixels every 24 bits from the start of each frame — the same way the LED ICs latch data — so short firmware gaps don't shift the alignment.

## Open questions

- **200 vs 100 pixels**: controller sends 200 slots. Either 2 ICs per bulb, a padded frame, or a generic firmware length. Test with a WLED chase effect (see `docs/WLED-SETUP.md`).
- **Music-sync / animated modes**: not yet captured. Expect continuous frames (~15 ms spacing was seen once during an animated/transition state).
- **Strip supply voltage / IC VDD**: confirm from the stock adapter before connecting another controller. 3.3 V data decoding cleanly while 5 V data fails suggests the ICs run at roughly ≤4.7 V. Measure V+ at the first bulb and record it in `docs/WLED-SETUP.md`.
- **Stock controller data amplitude**: not yet measured on a scope (the logic analyzer only records levels).
- **Controller IC / LED IC part numbers**: not yet identified.

## License

See [LICENSE](LICENSE).
