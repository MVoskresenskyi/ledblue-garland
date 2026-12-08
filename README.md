# LEDBlue garland control

Control for a cheap BLE Christmas garland (`LEDBlue-XXXXXXXX`, Triones-style protocol, 2 channels: white + coloured).

- **Phone / browser:** https://mvoskresenskyi.github.io/ledblue-garland/ (Web Bluetooth: Chrome on Android/desktop, Bluefy on iPhone)
- **Windows:** `py -m pip install bleak`, then `py garland.py` (or `Гірлянда.bat`)

## Protocol (write to `FFE9`, service `FFE5`; state notifications on `FFE4`)

| Action | Bytes |
|---|---|
| On / Off | `CC 23 33` / `CC 24 33` |
| Mode | `BB MM BR 44`, MM = `0x25`…`0x38`, BR = brightness `0x01`…`0xFF` |
| Query state | `EF 01 77` → `66 TT PP MM xx BR 00 00 00 00 VV 99` (PP `23` on / `24` off) |

This firmware ignores static RGB (`56 …`) commands and has no speed control: the usual speed byte is brightness.
Mode `0x26` = steady white, `0x27` = steady coloured, `0x38` freezes the current frame of the running mode. Steady half-coloured = start `0x2E` and freeze ~1.5 s later. To change brightness of a frozen frame, replay the source mode with the new brightness and freeze after the same delay. Labels for every mode are in `modes.json`.

Helper scripts: `scan.py` (BLE scan), `gatt.py` (list services), `scan_modes.py` (step through mode codes with a big on-screen number).
