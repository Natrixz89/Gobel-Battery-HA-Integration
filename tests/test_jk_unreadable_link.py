"""The JK listener opens a new connection on silence and on data without a readable frame."""

import types

import pytest

from custom_components.gobel_battery import jkbms_rs485


class _Link:
    """Each read takes one second and returns what read(second) gives."""

    def __init__(self, bms, clock, read, seconds):
        self.bms, self.clock, self.read, self.seconds = bms, clock, read, seconds
        self.connects = []

    def receive_jkbms_passive(self, read_timeout):
        self.clock.now += read_timeout
        if self.clock.now >= self.seconds:
            self.bms.running = False
        return self.read(self.clock.now)

    def problem_note(self, _kind):
        return None

    def disconnect(self):
        return None

    def connect(self):
        self.connects.append(self.clock.now)
        return True


def _run(bms, monkeypatch, read, seconds):
    clock = types.SimpleNamespace(now=0.0)

    def sleep(duration):
        clock.now += duration

    monkeypatch.setattr(jkbms_rs485, "time", types.SimpleNamespace(time=lambda: clock.now, sleep=sleep))
    bms.bms_comm = _Link(bms, clock, read, seconds)
    bms.running = True
    bms._read_loop()
    return bms.bms_comm.connects


@pytest.fixture
def message(bms, dynamic_frames):
    """A captured frame with the acknowledgement that follows it on the bus."""
    ack = bytes([0, 0x10, 0x16, 0x20, 0, 1])
    crc = bms.calculate_crc16_modbus(ack)
    return dynamic_frames[0][-1] + ack + crc.to_bytes(2, "little") + bytes(60)


def test_silence_reconnects_after_15_seconds(bms, monkeypatch):
    connects = _run(bms, monkeypatch, lambda _now: b"", 20)
    assert len(connects) == 1 and 15 < connects[0] < 19


def test_unreadable_data_reconnects_after_45_seconds(bms, monkeypatch):
    connects = _run(bms, monkeypatch, lambda _now: b"\x55\xaa" + b"\x12" * 400, 60)
    assert len(connects) == 1 and 45 < connects[0] < 49


def test_a_link_with_readable_frames_is_left_alone(bms, monkeypatch, message):
    assert _run(bms, monkeypatch, lambda _now: message, 300) == []
    assert 0 in bms.dynamic_cache


def test_a_slow_link_is_left_alone(bms, monkeypatch, message):
    """One frame in ten reads, about every ten seconds, and nothing in between."""
    reads = iter(range(1000))
    assert _run(bms, monkeypatch, lambda _now: message if next(reads) % 10 == 0 else b"", 300) == []
