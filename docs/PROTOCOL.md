# Protocol analysis

Captured on the DO line from the stock Ashland controller to the string, with a DSLogic U3Pro32 at 100 MHz (10 ns resolution), ground properly connected. All numbers below come from `captures/clean-100mhz/`.

## Physical layer

- Single wire, idle **LOW**, push-pull.
- No glitches in the clean captures: every frame is exactly 4,800 bits.

### Bit timing (median, p5–p95)

| Symbol | HIGH | LOW |
|---|---|---|
| `0` | 350 ns (290–360) | 770 ns (710–840) |
| `1` | 790–850 ns | 580–650 ns |

- Bit value is set by the HIGH pulse width; split at ~560 ns.
- MSB first.
- Bit period is **not** constant (`0` ≈ 1.06–1.12 µs, `1` ≈ 1.44 µs) — the firmware bit-bangs rather than using a hardware SPI/RMT peripheral.
- Fits WS2812B spec (T0H 0.4 µs ±150 ns, T1H 0.8 µs ±150 ns). SK6812 and WS2811 fast mode tolerate it too.

### Gaps

| Gap | Duration | Meaning |
|---|---|---|
| Inter-byte | ~2.0 µs (1.8–2.3) | Firmware overhead |
| Inter-pixel | ~5.1 µs (5.0–5.2) | Firmware overhead |
| Frame end | idle LOW until next change | Latch / reset |

All in-frame gaps are far below the WS2812 reset time, so the ICs ignore them.

## Framing

- **200 pixels × 24 bits = 4,800 bits per frame.**
- Frame duration: 6.98 ms (single colors), 7.22 ms (yellow), 7.58 ms (white) — longer when more bits are `1`.
- **Frames are only sent on change.** Each 50 ms capture of a static color contains exactly one frame (at the trigger) followed by ~42 ms of idle LOW. Captures taken without triggering on a change see nothing.
- One earlier capture (bad ground, `captures/bad-ground/03-data-on-hum-50ms-50mhz.dsl`) caught frames ~15.1 ms apart (~66 fps) while the controller was in an animated/transition state, with pixels `00 65 65`.

### Gap alignment quirk

The long ~5 µs gaps fall **after the first byte** of each pixel. Grouping bits by gaps gives:

```
[8 bits] [24] [24] ... [24] [16 bits]
```

If you group by gaps (as a naive decoder or visual inspection would), the order *looks* like standard GRB. But the ICs latch the first 24 bits from the start of the frame regardless of gaps, so the real wire order is **BGR**. `dsl_ws281x_decode.py` cuts from frame start for this reason.

## Color order

Pixels cut every 24 bits from frame start:

| Mode | Pixel 0 | Pixel 199 | Lit byte(s) |
|---|---|---|---|
| Red | `00 00 46` | `00 00 A0` | byte 2 |
| Green | `00 45 00` | `00 A0 00` | byte 1 |
| Blue | `45 00 00` | `A0 00 00` | byte 0 |
| Yellow (R+G) | `00 45 46` | `00 A0 A0` | bytes 1+2 |
| White | `36 36 37` | `7D 7D 7D` | all |

**Wire order: byte 0 = Blue, byte 1 = Green, byte 2 = Red → BGR.**

## Brightness behavior

### Spatial ramp
In every "solid" mode the brightness ramps along the string:

- Pixels 0–167: linear ramp, ~0.5 count per pixel (`0x46` → `0xA0` for single colors; `0x36` → `0x7D` for white).
- Pixels 168–199: flat at the cap.

Likely voltage-drop compensation on the thin copper wire (far end gets more drive), or a hard-coded gradient. Each channel ramps independently (in yellow, R leads G by about one count).

### Caps
- Single colors / yellow: max `0xA0` (160/255, 63%).
- White: max `0x7D` (125/255, 49%) per channel.

Firmware power/current limiting.

## Full dumps

See `decoded/*.txt` (hex dump, 16 px per line) and `decoded/*.csv` (`frame,start_ms,pixel,b0,b1,b2,B,G,R`).

Reproduce:

```bash
for c in red green blue white yellow; do
  python3 dsl_ws281x_decode.py captures/clean-100mhz/$c-50ms-100mhz.dsl --order BGR --timing
done
```
