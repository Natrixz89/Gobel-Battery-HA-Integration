# Tests

```bash
pip install pytest-homeassistant-custom-component pyserial
python -m pytest
```

`test_entities.py` sets the integration up in a real Home Assistant core.

`fixtures/waveshare-jk-raw-frames-2026-10-30_22-12-04.json` is a 30 s passive
capture of two JK_PB packs behind an RS485/Ethernet bridge, made by
francismacomber: twelve 300-byte frames, three dynamic (0x1620) and three setup
(0x161E) per pack. No static (0x161C) frame, so no serial number.
