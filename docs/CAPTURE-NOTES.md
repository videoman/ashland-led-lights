# Capture notes

## Setup

- Logic analyzer: DSLogic U3Pro32, DSView v1.3.2
- Probe: channel 0 on the controller's DO (data) line to the string
- **Ground: DSLogic GND tied to controller GND / string negative**
- Good settings: 100 MHz (50 MHz is enough), 50–100 ms, threshold ~1.6 V (3.3 V logic) or ~2.5 V (5 V logic)

## Catching frames

The controller only sends a frame when the content changes. To capture a color:

1. Arm a capture (rising-edge trigger on CH0 works once ground is good, or just a long 1–2 s window).
2. Press the color button on the remote.
3. Save as `.dsl`, named by mode.

Static colors captured without a change show an idle-LOW line and nothing else.

## Lesson learned: floating ground

The first captures (`captures/bad-ground/`) were taken with a bad ground connection. Symptoms:

- **60 Hz mains hum** on CH0: slow ~50% duty "square wave", half-periods ~8.33 ms (59.97–60.00 Hz).
- **Threshold chatter**: every "edge" of the hum was 0.7–1 ms of 20–200 ns glitches as the slow sine wandered across the logic threshold.
- **~71 kHz spike grid**: isolated 20–40 ns spikes at multiples of 14.07 µs — switching-supply noise coupling in.
- **Data visible only part of the time**: in `03-data-on-hum-50ms-50mhz.dsl` the WS281x frames only decoded while the hum offset held the signal near the threshold; about half of each frame was corrupted and later frames were invisible.
- **Edge ringing**: 20–40 ns high/low/high/low toggles at bit and gap edges — looks like structure in DSView at some zoom levels, but it's ringing, not protocol.

Fix: a solid, short ground connection at the controller. After that every frame decoded with zero glitches.

| File | Contents |
|---|---|
| `01-hum-only-20ms-50mhz.dsl` | Hum only |
| `02-hum-only-20ms-50mhz.dsl` | Hum only ("all red", no frame sent) |
| `03-data-on-hum-50ms-50mhz.dsl` | WS281x frames riding on hum, pixels `00 65 65`, ~15 ms frame spacing |
| `04/05/06-hum-only-*-50ms-50mhz.dsl` | Hum only (static red/green/blue, no frame sent) |
