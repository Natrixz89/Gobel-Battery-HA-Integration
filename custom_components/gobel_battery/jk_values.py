"""JK values that are read but never written. Nothing here depends on Home Assistant.

The settings come from the 0x161E setup frame, the diagnostics from the 0x1620
dynamic frame. The keys are part of the unique IDs, so do not rename them.
"""

from datetime import datetime, timedelta

# metric, pack dict key, unit, device class, icon, digits
JK_SETTINGS = (
    ("jk_cell_uvp_recovery", "view_vol_cell_uvpr", "V", "voltage", "mdi:battery-alert", 3),
    ("jk_cell_ovp_recovery", "view_vol_cell_ovpr", "V", "voltage", "mdi:battery-alert", 3),
    ("jk_soc_100_voltage", "view_vol_soc_100", "V", "voltage", "mdi:battery", 3),
    ("jk_soc_0_voltage", "view_vol_soc_0", "V", "voltage", "mdi:battery-outline", 3),
    ("jk_power_off_voltage", "view_vol_sys_pwr_off", "V", "voltage", "mdi:power", 3),
    ("jk_smart_sleep_voltage", "view_vol_smart_sleep", "V", "voltage", "mdi:sleep", 3),
    ("jk_smart_sleep_time", "view_tim_smart_sleep", "h", "duration", "mdi:sleep", 0),
    ("jk_balance_start_voltage", "view_vol_start_balan", "V", "voltage", "mdi:scale-balance", 3),
    ("jk_balance_trigger_voltage", "view_vol_balan_trig", "V", "voltage", "mdi:scale-balance", 3),
    ("jk_max_balance_current", "view_cur_balan_max", "A", "current", "mdi:scale-balance", 1),
    ("jk_charge_ocp_delay", "view_tim_bat_c_ocp_dly", "s", "duration", "mdi:timer-outline", 0),
    ("jk_charge_ocp_recovery", "view_tim_bat_c_ocpr_dly", "s", "duration", "mdi:timer-outline", 0),
    ("jk_discharge_ocp_delay", "view_tim_bat_dc_ocp_dly", "s", "duration", "mdi:timer-outline", 0),
    ("jk_discharge_ocp_recovery", "view_tim_bat_dc_ocpr_dly", "s", "duration", "mdi:timer-outline", 0),
    ("jk_short_circuit_delay", "view_scp_delay", "μs", "duration", "mdi:timer-outline", 0),
    ("jk_short_circuit_recovery", "view_tim_bat_scpr_dly", "s", "duration", "mdi:timer-outline", 0),
    ("jk_precharge_delay", "view_tim_precharge", "s", "duration", "mdi:timer-outline", 0),
    ("jk_charge_otp", "view_tmp_bat_cot", "°C", "temperature", "mdi:thermometer-high", 1),
    ("jk_charge_otp_recovery", "view_tmp_bat_cotpr", "°C", "temperature", "mdi:thermometer-high", 1),
    ("jk_charge_utp", "view_tmp_bat_cut", "°C", "temperature", "mdi:thermometer-low", 1),
    ("jk_charge_utp_recovery", "view_tmp_bat_cutpr", "°C", "temperature", "mdi:thermometer-low", 1),
    ("jk_discharge_otp", "view_tmp_bat_dot", "°C", "temperature", "mdi:thermometer-high", 1),
    ("jk_discharge_otp_recovery", "view_tmp_bat_dotpr", "°C", "temperature", "mdi:thermometer-high", 1),
    ("jk_mos_otp", "view_tmp_mos_otp", "°C", "temperature", "mdi:thermometer-high", 1),
    ("jk_mos_otp_recovery", "view_tmp_mos_otpr", "°C", "temperature", "mdi:thermometer-high", 1),
    ("jk_cell_count", "view_setup_cell_count", None, None, "mdi:battery-heart-variant", 0),
    ("jk_cell_capacity", "view_cap_bat_cell", "Ah", None, "mdi:battery-high", 1),
    ("jk_device_address", "view_dev_addr", None, None, "mdi:identifier", 0),
)

# metric -> (pack dict key, bit); bit None means the whole value is on or off.
JK_SETTING_FLAGS = {
    "jk_charge_switch": ("view_bat_charge_en", None),
    "jk_discharge_switch": ("view_bat_discharge_en", None),
    "jk_balance_switch": ("view_balan_en", None),
    "jk_heating_function": ("view_func_bit_field", 0),
    "jk_temp_sensors_disabled": ("view_func_bit_field", 1),
    "jk_gps_heartbeat": ("view_func_bit_field", 2),
    "jk_port_switch_rs485": ("view_func_bit_field", 3),
    "jk_lcd_always_on": ("view_func_bit_field", 4),
    "jk_special_charger": ("view_func_bit_field", 5),
    "jk_smart_sleep_function": ("view_func_bit_field", 6),
    "jk_pcl_module_disabled": ("view_func_bit_field", 7),
    "jk_timed_data_storage": ("view_func_bit_field", 8),
    "jk_charging_float_mode": ("view_func_bit_field", 9),
}

# Alarm bits that the shared protection sensors do not cover: key -> bit of the alarm field.
# "2nd" is the second, more severe protection level of the BMS.
JK_ALARM_BITS = {
    "alarm_aux_cpu": 10,
    "alarm_cell_uvp_2": 11,
    "alarm_battery_ovp_2": 12,
    "alarm_battery_uvp_2": 13,
    "alarm_charge_ocp_2": 14,
    "alarm_discharge_ocp_2": 15,
    "alarm_gps": 18,
    "alarm_password": 19,
    "alarm_discharge_activation": 20,
    "alarm_parallel_module": 23,
}

# The BMS counts its clock in seconds from this moment.
_CLOCK_START = datetime(2020, 1, 1)

# Probe 3 counts as a real probe once it differs this much from the MOS temperature.
PROBE_3_DIFFERENCE = 1.0


def setting_flag(pack, metric):
    """On, off or None when the BMS did not send this setting."""
    key, bit = JK_SETTING_FLAGS[metric]
    value = (pack or {}).get(key)
    if value is None:
        return None
    return bool(value) if bit is None else bool(value >> bit & 1)


def alarm_state(dynamic):
    """The alarms of JK_ALARM_BITS plus the balance wires. Empty when the frame has no alarm field."""
    bits = dynamic.get("alarm_bits")
    state = {} if bits is None else {key: bool(bits >> bit & 1) for key, bit in JK_ALARM_BITS.items()}
    if dynamic.get("wire_alarm") is not None:
        state["alarm_balance_wire"] = dynamic["wire_alarm"] != 0
    return state


def clock_text(seconds):
    """The BMS clock as text, or None when it was never sent or makes no sense."""
    if not seconds:
        return None
    try:
        return (_CLOCK_START + timedelta(seconds=seconds)).strftime("%Y-%m-%d %H:%M:%S")
    except OverflowError:
        return None


def uptime_hours(ticks):
    """Hours since the BMS started. The frame counts tenths of a second."""
    return None if ticks is None else round(ticks / 36000, 1)


def _plausible(value):
    return round(value, 1) if value is not None and -50 <= value <= 150 else None


def battery_temperatures(dynamic, probe_3_is_real):
    """Probes 1 to 5 in fixed slots, None where there is no probe.

    Many JK models repeat the MOS temperature in the field of probe 3. The MOS
    temperature has its own sensor, so slot 3 stays empty unless probe_3_is_real.
    """
    probes = [_plausible(dynamic.get(f"temp_bat{number}")) for number in range(1, 6)]
    if not probe_3_is_real:
        probes[2] = None
    return probes


def probe_3_differs(dynamic):
    """True when this frame proves that probe 3 is not a copy of the MOS temperature."""
    probe, mos = _plausible(dynamic.get("temp_bat3")), _plausible(dynamic.get("temp_mos"))
    if probe is None:
        return False
    return mos is None or abs(probe - mos) >= PROBE_3_DIFFERENCE
