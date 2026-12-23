"""Probe slots, the BMS clock and the setting bits, without Home Assistant."""

from custom_components.gobel_battery.jk_values import (
    battery_temperatures,
    clock_text,
    probe_3_differs,
    setting_flag,
    uptime_hours,
)


def test_a_missing_probe_does_not_shift_the_others():
    dynamic = {"temp_bat1": 12.0, "temp_bat4": 11.7, "temp_bat5": -200.0, "temp_mos": 14.6}
    assert battery_temperatures(dynamic, False) == [12.0, None, None, 11.7, None]


def test_probe_3_counts_only_when_it_is_not_the_mos_temperature():
    assert probe_3_differs({"temp_bat3": 14.6, "temp_mos": 14.6}) is False
    assert probe_3_differs({"temp_bat3": 14.5, "temp_mos": 14.6}) is False
    assert probe_3_differs({"temp_bat3": 12.0, "temp_mos": 14.6}) is True
    assert probe_3_differs({"temp_mos": 14.6}) is False


def test_a_real_probe_3_stays_when_it_happens_to_match_later(bms, dynamic_frames):
    import struct

    frame = bytearray(dynamic_frames[0][-1])
    struct.pack_into("<h", frame, 254, 120)
    bms._handle_valid_frame(bytes(frame), 0x1620, 0)
    assert bms.get_analog_data()[0]["temperatures"][2] == 12.0
    bms._handle_valid_frame(dynamic_frames[0][-1], 0x1620, 0)
    assert bms.get_analog_data()[0]["temperatures"][2] == 19.3


def test_missing_values_stay_missing():
    assert clock_text(None) is None
    assert clock_text(0) is None
    assert uptime_hours(None) is None
    assert setting_flag(None, "jk_charge_switch") is None
    assert setting_flag({"view_func_bit_field": 1 << 8}, "jk_timed_data_storage") is True
