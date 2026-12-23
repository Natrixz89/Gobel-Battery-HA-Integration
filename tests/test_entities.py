"""The JK entities in a real Home Assistant core, fed with frames captured from two JK packs."""

from unittest.mock import patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from conftest import EXPECTED_AVG, EXPECTED_MAX_CELL, EXPECTED_MIN_CELL, EXPECTED_RESISTANCES, EXPECTED_RUNTIME
from custom_components.gobel_battery import async_remove_config_entry_device, coordinator as coordinator_module
from custom_components.gobel_battery.const import DOMAIN
from custom_components.gobel_battery.jk_values import JK_ALARM_BITS, JK_SETTING_FLAGS, JK_SETTINGS


@pytest.fixture
async def jk(hass, enable_custom_integrations, loaded_bms):
    """The loaded integration: (config entry, coordinator, driver)."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Gobel Battery",
        data={
            "device_name": "Gobel Battery",
            "bms_type": "JK_PB",
            "connection_type": "ethernet",
            "battery_port": "rs232",  # what the setup dialog offers first; JK must work with it
            "ip_address": "192.0.2.10",
            "ip_port": 8899,
        },
    )
    entry.add_to_hass(hass)
    with (
        patch.object(coordinator_module.BMSCommunication, "connect", return_value=True),
        patch.object(coordinator_module, "JKBMS485", return_value=loaded_bms),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.LOADED
        yield entry, hass.data[DOMAIN][entry.entry_id], loaded_bms
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


def _state(hass, entry, platform, unique_suffix):
    entity_id = er.async_get(hass).async_get_entity_id(platform, DOMAIN, f"{entry.entry_id}_{unique_suffix}")
    assert entity_id, f"{unique_suffix} was not created"
    return hass.states.get(entity_id)


@pytest.mark.parametrize("pack", [0, 1])
async def test_jk_telemetry(hass, jk, pack):
    entry, _coordinator, _bms = jk
    for cell in range(1, 17):
        state = _state(hass, entry, "sensor", f"pack_{pack}_cell_{cell}_resistance")
        assert float(state.state) == EXPECTED_RESISTANCES[pack][cell - 1]
        assert state.attributes["unit_of_measurement"] == "mΩ"
        assert state.name.endswith(f"Cell {cell:02d} Resistance")
    for suffix, value in (
        ("cell_voltage_avg", EXPECTED_AVG[pack]),
        ("run_time", EXPECTED_RUNTIME[pack]),
        ("cell_voltage_max_index", EXPECTED_MAX_CELL[pack]),
        ("cell_voltage_min_index", EXPECTED_MIN_CELL[pack]),
    ):
        assert float(_state(hass, entry, "sensor", f"pack_{pack}_{suffix}").state) == value
    assert _state(hass, entry, "binary_sensor", f"pack_{pack}_charge_mos").state == "on"
    assert _state(hass, entry, "binary_sensor", f"pack_{pack}_discharge_mos").state == "on"
    assert _state(hass, entry, "binary_sensor", f"pack_{pack}_balance_mos").state == "off"


@pytest.mark.parametrize("pack", [0, 1])
async def test_values_from_the_other_fork_are_there_too(hass, jk, pack):
    entry, _coordinator, _bms = jk
    # Both captured packs were discharging.
    assert float(_state(hass, entry, "sensor", f"pack_{pack}_current").state) < 0
    assert float(_state(hass, entry, "sensor", f"pack_{pack}_power").state) < 0
    for suffix in (
        "energy_charged",
        "energy_discharged",
        "charge_current_limit",
        "discharge_current_limit",
        "cell_ovp",
        "mos_temperature",
    ):
        float(_state(hass, entry, "sensor", f"pack_{pack}_{suffix}").state)


async def test_an_unreadable_resistance_only_affects_its_own_cell(hass, jk):
    entry, coordinator, bms = jk
    bms.dynamic_cache = dict(bms.dynamic_cache)
    real = bms.get_analog_data

    def one_bad_cell():
        packs = real()
        for pack in packs:
            pack["cell_resistances"] = [None, *pack["cell_resistances"][1:]]
        return packs

    with patch.object(bms, "get_analog_data", one_bad_cell):
        await coordinator.async_refresh()
        await hass.async_block_till_done()
    assert _state(hass, entry, "sensor", "pack_1_cell_1_resistance").state == "unknown"
    assert float(_state(hass, entry, "sensor", "pack_1_cell_2_resistance").state) == 105


async def test_the_stale_cleanup_keeps_every_jk_entity(hass, jk):
    """The cleanup after a load decides after five rounds. It must not take the new entities."""
    entry, coordinator, _bms = jk
    registry = er.async_get(hass)
    before = {item.unique_id for item in er.async_entries_for_config_entry(registry, entry.entry_id)}
    for _round in range(8):
        await coordinator.async_refresh()
        await hass.async_block_till_done()
    after = {item.unique_id for item in er.async_entries_for_config_entry(registry, entry.entry_id)}
    assert after == before


async def test_every_entity_has_a_translated_name(hass, jk):
    entry, _coordinator, _bms = jk
    registry = er.async_get(hass)
    unnamed = [
        item.unique_id
        for item in er.async_entries_for_config_entry(registry, entry.entry_id)
        if not item.original_name
    ]
    assert unnamed == []
    assert dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)


async def test_only_a_pack_that_is_gone_can_be_deleted(hass, jk):
    entry, _coordinator, _bms = jk
    devices = dr.async_get(hass)
    ghost = devices.async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={(DOMAIN, f"{entry.entry_id}_pack_7")}
    )
    assert await async_remove_config_entry_device(hass, entry, ghost) is True
    for suffix in ("pack_0", "pack_1", "total"):
        ident = (DOMAIN, f"{entry.entry_id}_{suffix}")
        device = next(
            item for item in dr.async_entries_for_config_entry(devices, entry.entry_id) if ident in item.identifiers
        )
        assert await async_remove_config_entry_device(hass, entry, device) is False


@pytest.mark.parametrize("pack", [0, 1])
async def test_every_pack_shows_all_its_settings(hass, jk, pack):
    entry, _coordinator, bms = jk
    for metric, key, unit, *_rest in JK_SETTINGS:
        state = _state(hass, entry, "sensor", f"pack_{pack}_{metric}")
        assert float(state.state) == float(next(
            item for item in bms.get_analog_data() if item["pack_id"] == pack)[key]), metric
        assert state.attributes.get("unit_of_measurement") == unit
    for metric in JK_SETTING_FLAGS:
        assert _state(hass, entry, "binary_sensor", f"pack_{pack}_{metric}").state in ("on", "off")
    # The captured packs have LCD always on (bit 4) set and heating (bit 0) clear.
    assert _state(hass, entry, "binary_sensor", f"pack_{pack}_jk_lcd_always_on").state == "on"
    assert _state(hass, entry, "binary_sensor", f"pack_{pack}_jk_heating_function").state == "off"


async def test_diagnostics(hass, jk):
    entry, _coordinator, _bms = jk
    expected = {
        "fault_count": "43",
        "system_uptime": "6820.8",
        "bms_clock": "2026-10-30 21:21:07",
        "cycle_capacity": "27335.4",
    }
    assert {key: _state(hass, entry, "sensor", f"pack_0_{key}").state for key in expected} == expected


async def test_the_copy_of_the_mos_temperature_is_not_a_probe(hass, jk):
    entry, _coordinator, _bms = jk
    registry = er.async_get(hass)
    probes = [
        number
        for number in range(1, 7)
        if registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_pack_0_temp_{number}")
    ]
    assert probes == [1, 2, 4, 5]
    assert _state(hass, entry, "sensor", "pack_0_temp_5").state == "18.7"
    assert _state(hass, entry, "sensor", "pack_0_mos_temperature").state == "19.3"


async def test_each_missing_alarm_bit_turns_on_its_own_sensor_only(hass, jk, dynamic_frames):
    import struct

    entry, coordinator, bms = jk
    keys = [*JK_ALARM_BITS, "alarm_balance_wire"]
    assert {_state(hass, entry, "binary_sensor", f"pack_0_alarm_state_{key}").state for key in keys} == {"off"}
    for key in keys:
        frame = bytearray(dynamic_frames[0][-1])
        if key == "alarm_balance_wire":
            struct.pack_into("<I", frame, 146, 1 << 4)
        else:
            struct.pack_into("<I", frame, 166, 1 << JK_ALARM_BITS[key])
        bms._handle_valid_frame(bytes(frame), 0x1620, 0)
        await coordinator.async_refresh()
        await hass.async_block_till_done()
        on = [k for k in keys if _state(hass, entry, "binary_sensor", f"pack_0_alarm_state_{k}").state == "on"]
        assert on == [key]
