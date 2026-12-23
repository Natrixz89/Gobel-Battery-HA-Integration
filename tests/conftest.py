"""Tests import the integration as the package custom_components.gobel_battery.

pyserial is a requirement of the integration but not part of the Home Assistant
test environment. No test opens a serial port, so a stub is enough.
"""

import json
import logging
import sys
import threading
import types
from pathlib import Path

import pytest

try:
    import serial  # noqa: F401
except ImportError:
    serial_stub = types.ModuleType("serial")
    serial_stub.Serial = object
    serial_stub.SerialException = OSError
    sys.modules["serial"] = serial_stub

FIXTURE = Path(__file__).parent / "fixtures" / "waveshare-jk-raw-frames-2026-10-30_22-12-04.json"


# ---------------------------------------------------------------------------
# Capture fixture helpers
# ---------------------------------------------------------------------------

def load_capture():
    with FIXTURE.open() as fh:
        return json.load(fh)


def frames_of(capture, kind, pack_id):
    """All frames of one kind for one pack, in capture order, as bytes."""
    return [
        bytes.fromhex(f["frame_hex"])
        for f in capture["frames"]
        if f["kind"] == kind and f["pack_id"] == pack_id
    ]


@pytest.fixture(scope="session")
def capture():
    return load_capture()


@pytest.fixture(scope="session")
def dynamic_frames(capture):
    """pack_id -> list of dynamic (0x1620) frames."""
    return {pid: frames_of(capture, "dynamic", pid) for pid in (0, 1)}


@pytest.fixture(scope="session")
def setup_frames(capture):
    """pack_id -> list of setup (0x161E) frames."""
    return {pid: frames_of(capture, "setup", pid) for pid in (0, 1)}


def make_bms():
    """A JKBMS485 with its caches but without the listener thread or a port."""
    from custom_components.gobel_battery.jkbms_rs485 import JKBMS485

    bms = JKBMS485.__new__(JKBMS485)
    bms.bms_comm = None
    bms.ha_comm = None
    bms.ha_comm_jk = None
    bms.bms_type = "JK_PB"
    bms.data_refresh_interval = 5
    bms.debug = 0
    bms.if_random = 0
    bms.pack_index_start = 0
    bms.logger = logging.getLogger("tests.jkbms")
    bms.REG_STATIC = 0x161C
    bms.REG_SETUP = 0x161E
    bms.REG_DYNAMIC = 0x1620
    bms.pack_energy = {}
    bms.real_probe_3 = set()
    bms.setup_cache = {}
    bms.static_cache = {}
    bms.dynamic_cache = {}
    bms.cache_lock = threading.Lock()
    bms.is_first_poll = False
    bms.running = False
    return bms


@pytest.fixture
def bms():
    return make_bms()


@pytest.fixture
def loaded_bms(bms, dynamic_frames, setup_frames):
    """A BMS whose caches hold every captured frame, last frame winning."""
    for pid in (0, 1):
        for frame in dynamic_frames[pid]:
            bms._handle_valid_frame(frame, 0x1620, pid)
        for frame in setup_frames[pid]:
            bms._handle_valid_frame(frame, 0x161E, pid)
    return bms


# Values decoded independently from the capture (section 7 of the P4b notes).
EXPECTED_RESISTANCES = {
    0: [58, 60, 69, 69, 83, 88, 100, 106, 92, 76, 84, 69, 66, 63, 61, 53],
    1: [122, 105, 84, 66, 67, 65, 64, 60, 64, 62, 66, 62, 64, 63, 67, 86],
}
# From the last dynamic frame of each pack (the one the cache keeps).
EXPECTED_AVG = {0: 3178, 1: 3189}
EXPECTED_DELTA = {0: 21, 1: 21}
EXPECTED_MAX_CELL = {0: 15, 1: 2}   # 1-based
EXPECTED_MIN_CELL = {0: 1, 1: 7}    # 1-based
EXPECTED_RUNTIME = {0: 24558769, 1: 71392852}
EXPECTED_MOS = {"charge": True, "discharge": True, "balance": False}
