"""Per-cell balancing of Pace and TDT packs: bit 0 of each byte is its first cell."""

import pytest

from custom_components.gobel_battery.binary_sensor import GobelBatteryCellBalancingSensor
from custom_components.gobel_battery.pacebms_rs232 import PACEBMS232
from custom_components.gobel_battery.tdtbms_rs232 import TDTBMS232
from fake_hass import make_coordinator


@pytest.mark.parametrize("driver", [PACEBMS232, TDTBMS232])
def test_the_two_bytes_become_one_flag_per_cell(driver):
    flags = driver.balancing_cells(None, 0b00000101, 0b10000000, 16)
    assert [cell for cell, on in enumerate(flags, start=1) if on] == [1, 3, 16]
    assert len(driver.balancing_cells(None, 0xFF, 0xFF, 15)) == 15


def test_the_entity_follows_its_own_cell():
    coordinator = make_coordinator()
    coordinator.data = {"analog": [], "warning": [{"pack_id": 0, "cell_balancing": [True, False]}]}
    first, second, third = (GobelBatteryCellBalancingSensor(coordinator, 0, cell) for cell in (1, 2, 3))
    assert (first.is_on, second.is_on, third.is_on) == (True, False, None)
    assert third.available is False
