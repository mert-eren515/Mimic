import copy
import json

import pytest
from pynput import keyboard

import common


@pytest.mark.parametrize(
    "key, expected",
    [
        (keyboard.KeyCode.from_char("a"), "a"),
        (keyboard.KeyCode.from_char("A"), "A"),
        (keyboard.KeyCode.from_char("1"), "1"),
        (keyboard.Key.space, "space"),
        (keyboard.Key.ctrl_l, "ctrl_l"),
        (keyboard.Key.f6, "f6"),
        (keyboard.KeyCode.from_vk(96), "<96>"),
    ],
)
def test_key_name_returns_plain_string(key, expected):
    assert common.key_name(key) == expected


@pytest.mark.parametrize(
    "name, expected",
    [
        ("a", "a"),
        ("A", "A"),
        (" ", " "),
        ("space", keyboard.Key.space),
        ("ctrl_l", keyboard.Key.ctrl_l),
        ("enter", keyboard.Key.enter),
    ],
)
def test_key_object_returns_pynput_key(name, expected):
    assert common.key_object(name) == expected


def test_key_object_returns_unknown_names_unchanged():
    assert common.key_object("not_a_key") == "not_a_key"


@pytest.mark.parametrize(
    "key", [keyboard.Key.shift, keyboard.Key.esc, keyboard.Key.backspace]
)
def test_special_keys_round_trip(key):
    assert common.key_object(common.key_name(key)) == key


def test_save_events_writes_indented_json():
    events = [{"time": 0.5, "type": "move", "x": 1, "y": 2}]
    common.save_events(events)
    with open(common.RECORDING_FILE, encoding="utf-8") as f:
        assert f.read() == json.dumps(events, indent=1)


def test_load_events_reads_what_was_saved():
    events = [
        {"time": 0.0, "type": "key", "key": "a", "pressed": True},
        {"time": 0.1, "type": "key", "key": "a", "pressed": False},
    ]
    common.save_events(events)
    assert common.load_events() == events


def test_load_events_without_file_raises():
    with pytest.raises(FileNotFoundError):
        common.load_events()


def test_reverse_events_mirrors_timeline_and_flips_presses():
    events = [
        {"time": 0.0, "type": "key", "key": "a", "pressed": True},
        {"time": 0.25, "type": "move", "x": 5, "y": 6},
        {
            "time": 1.0,
            "type": "click",
            "x": 5,
            "y": 6,
            "button": "left",
            "pressed": False,
        },
    ]
    assert common.reverse_events(events) == [
        {
            "time": 0.0,
            "type": "click",
            "x": 5,
            "y": 6,
            "button": "left",
            "pressed": True,
        },
        {"time": 0.75, "type": "move", "x": 5, "y": 6},
        {"time": 1.0, "type": "key", "key": "a", "pressed": False},
    ]


def test_reverse_events_does_not_change_its_input():
    events = [
        {"time": 0.0, "type": "key", "key": "a", "pressed": True},
        {"time": 1.0, "type": "key", "key": "a", "pressed": False},
    ]
    before = copy.deepcopy(events)
    common.reverse_events(events)
    assert events == before


def click(**changes):
    """A valid click event, with some fields changed."""
    event = {"time": 0, "type": "click", "x": 1, "y": 2, "button": "left"}
    event["pressed"] = True
    event.update(changes)
    return event


def test_check_events_accepts_every_event_type():
    common.check_events([])
    common.check_events(
        [
            {"time": 0, "type": "move", "x": 1, "y": 2},
            click(time=0.1),
            {"time": 0.2, "type": "scroll", "x": 1, "y": 2, "dx": 0, "dy": 1},
            {"time": 0.3, "type": "key", "key": "a", "pressed": False},
        ]
    )


@pytest.mark.parametrize(
    "events, message",
    [
        ({"time": 0}, "expected a list of events"),
        ([42], "event 0 has no valid time"),
        ([{"type": "move", "x": 1, "y": 1}], "event 0 has no valid time"),
        ([{"time": "soon", "type": "move"}], "event 0 has no valid time"),
        ([{"time": 0, "type": "jump"}], "event 0 has an unknown type"),
        ([{"time": 0, "type": "move", "x": 1}], "event 0 is missing y"),
        (
            [
                {"time": 0, "type": "move", "x": 1, "y": 1},
                {"time": 1, "type": "key"},
            ],
            "event 1 is missing key, pressed",
        ),
        ([click(button="nope")], "event 0 has an unknown button"),
        (
            [{"time": 0, "type": "key", "key": 5, "pressed": True}],
            "event 0 has an invalid key",
        ),
    ],
)
def test_check_events_rejects_bad_recordings(events, message):
    with pytest.raises(ValueError, match=message):
        common.check_events(events)


def test_key_object_turns_virtual_key_codes_into_keycodes():
    assert common.key_object("<96>") == keyboard.KeyCode.from_vk(96)


def test_keys_without_a_character_round_trip():
    key = keyboard.KeyCode.from_vk(96)
    assert common.key_object(common.key_name(key)) == key


@pytest.mark.parametrize("name", ["<>", "<abc>", "<-1>"])
def test_key_object_leaves_other_bracketed_names_alone(name):
    assert common.key_object(name) == name
