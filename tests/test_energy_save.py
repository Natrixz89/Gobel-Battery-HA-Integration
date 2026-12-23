"""The energy file is written once a minute, not after every 5 s poll.

17,280 writes a day per battery wear out an SD card. Unload and Home Assistant
stop still write at once (async_unload_entry and a stop listener in __init__.py).
"""

from types import SimpleNamespace

import pytest

from custom_components.gobel_battery import coordinator as coordinator_module
from fake_hass import make_coordinator


class _Store:
    def __init__(self):
        self.delayed_saves = 0

    def async_delay_save(self, data_func, delay=0):
        self.delayed_saves += 1
        assert data_func() == {"packs": {}}


@pytest.mark.parametrize("watts", [20, 115, 360, 500, 3000])
@pytest.mark.parametrize("direction", [1, -1])
def test_one_hour_of_constant_power_counts_that_energy(monkeypatch, watts, direction):
    """Every 5 s poll adds less than 1 Wh at low power. None of it may be lost."""
    clock = SimpleNamespace(now=1000.0)
    monkeypatch.setattr(coordinator_module, "time", SimpleNamespace(monotonic=lambda: clock.now))
    coordinator = make_coordinator(bms_type="JK_PB")
    for _poll in range(721):  # the first poll only starts the clock
        pack = {"pack_id": 0, "view_power": direction * watts / 1000, "cell_voltages": [3300] * 16}
        coordinator._apply_energy_totals([pack])
        clock.now += 5
    counted = (pack["view_energy_charged"], pack["view_energy_discharged"])
    expected = (watts / 1000, 0) if direction > 0 else (0, watts / 1000)
    assert counted == pytest.approx(expected, rel=1e-3)


def test_three_minutes_of_5s_polls_write_three_times(monkeypatch):
    clock = SimpleNamespace(now=1000.0)
    monkeypatch.setattr(coordinator_module, "time", SimpleNamespace(monotonic=lambda: clock.now))
    coordinator = make_coordinator()
    coordinator._store = _Store()

    for _poll in range(36):  # 36 polls x 5 s = 180 s
        coordinator._schedule_energy_save()
        clock.now += 5

    assert coordinator._store.delayed_saves == 3
