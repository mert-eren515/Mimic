import threading
import time

import pytest
from pynput import keyboard, mouse

import common
import recorder as recorder_module
from recorder import Recorder


class FakeClock:
    def __init__(self):
        self.now = 100.0

    def perf_counter(self):
        return self.now


@pytest.fixture
def clock(monkeypatch):
    fake = FakeClock()
    monkeypatch.setattr(recorder_module, "time", fake)
    return fake


def test_events_are_ignored_when_not_recording():
    r = Recorder()
    r.on_move(1, 1)
    r.on_click(1, 1, mouse.Button.left, True)
    r.on_scroll(1, 1, 0, 1)
    r.on_press(keyboard.KeyCode.from_char("a"))
    r.on_release(keyboard.KeyCode.from_char("a"))
    assert r.events == []


def test_records_events_relative_to_start(clock):
    r = Recorder()
    r.start()
    clock.now = 100.5
    r.on_click(10, 20, mouse.Button.left, True)
    clock.now = 100.75
    r.on_scroll(10, 20, 0, -1)
    clock.now = 101.0
    r.on_press(keyboard.KeyCode.from_char("x"))
    r.on_release(keyboard.Key.enter)
    assert r.events == [
        {
            "time": 0.5,
            "type": "click",
            "x": 10,
            "y": 20,
            "button": "left",
            "pressed": True,
        },
        {"time": 0.75, "type": "scroll", "x": 10, "y": 20, "dx": 0, "dy": -1},
        {"time": 1.0, "type": "key", "key": "x", "pressed": True},
        {"time": 1.0, "type": "key", "key": "enter", "pressed": False},
    ]


def test_time_is_rounded_to_four_decimals(clock):
    r = Recorder()
    r.start()
    clock.now = 100.123456
    r.on_press(keyboard.KeyCode.from_char("a"))
    assert r.events[0]["time"] == 0.1235


def test_mouse_moves_are_throttled(clock):
    r = Recorder()
    r.start()
    r.on_move(1, 1)
    clock.now = 100.005  # less than MOVE_INTERVAL later -> dropped
    r.on_move(2, 2)
    clock.now = 100.02
    r.on_move(3, 3)
    assert [(e["x"], e["y"]) for e in r.events] == [(1, 1), (3, 3)]


def test_stop_saves_events_and_returns_count(clock):
    r = Recorder()
    r.start()
    r.on_click(1, 2, mouse.Button.right, False)
    assert r.stop() == 1
    assert r.recording is False
    assert common.load_events() == r.events


def test_stop_with_no_events_saves_empty_list(clock):
    r = Recorder()
    r.start()
    assert r.stop() == 0
    assert common.load_events() == []


def test_start_clears_previous_events(clock):
    r = Recorder()
    r.start()
    r.on_press(keyboard.KeyCode.from_char("a"))
    r.stop()
    r.start()
    assert r.events == []


def test_nothing_slips_in_while_stopping():
    """Events arrive on another thread; what is saved must match what is kept."""
    r = Recorder()
    r.start()
    done = threading.Event()

    def spam():
        a = keyboard.KeyCode.from_char("a")
        while not done.is_set():
            r.on_press(a)

    t = threading.Thread(target=spam)
    t.start()
    try:
        time.sleep(0.05)
        count = r.stop()
        time.sleep(0.05)
    finally:
        done.set()
        t.join(5)
    assert count > 0
    assert len(common.load_events()) == count == len(r.events)


def press(x, button="left"):
    return {
        "time": 0,
        "type": "click",
        "x": x,
        "y": 0,
        "button": button,
        "pressed": True,
    }


def release(x, button="left"):
    return press(x, button) | {"pressed": False}


def test_without_last_click_drops_the_final_left_click():
    first, stop = press(1), press(2)
    events = [first, release(1), {"time": 0, "type": "move", "x": 2, "y": 0}]
    events += [stop, release(2)]
    assert recorder_module.without_last_click(events) == events[:3]


def test_without_last_click_ignores_other_buttons():
    events = [press(1, "right"), release(1, "right")]
    assert recorder_module.without_last_click(events) == events


def test_stop_can_drop_the_last_click(clock):
    r = Recorder()
    r.start()
    r.on_press(keyboard.KeyCode.from_char("a"))
    r.on_click(5, 5, mouse.Button.left, True)
    r.on_click(5, 5, mouse.Button.left, False)
    assert r.stop(drop_last_click=True) == 1
    assert [e["type"] for e in common.load_events()] == ["key"]
