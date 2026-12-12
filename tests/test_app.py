from types import SimpleNamespace

import pytest
from pynput import keyboard, mouse

import common
import main


def write_recording(text):
    with open(common.RECORDING_FILE, "w", encoding="utf-8") as f:
        f.write(text)


def test_window_title(app):
    assert app.root.title() == "Mimic"


def test_info_text():
    assert main.INFO == (
        "Press ESC to quit\n"
        "Please don't use your mouse when Player is playing\n"
        "\n"
        "Maximum repeat is 999 and if you want it to\n"
        "play it in reverse write -1 in Repeat"
    )


def test_initial_state(app):
    assert app.status_var.get() == "Ready"
    assert app.repeat_var.get() == "1"


@pytest.mark.parametrize("text, expected", [("-1", -1), ("1", 1), ("999", 999)])
def test_parse_repeat_returns_number(text, expected):
    assert main.parse_repeat(text) == expected


@pytest.mark.parametrize(
    "text, message",
    [
        ("", "Repeat must be a whole number"),
        ("abc", "Repeat must be a whole number"),
        ("1000", "Repeat must be between -1 and 999"),
        ("-2", "Repeat must be between -1 and 999"),
        ("0", "Repeat must be 1-999, or -1 for reverse"),
    ],
)
def test_parse_repeat_rejects_with_message(text, message):
    with pytest.raises(ValueError, match=message):
        main.parse_repeat(text)


@pytest.mark.parametrize("value", ["", "-", "-1", "0", "1", "999"])
def test_repeat_box_accepts(value):
    assert main.App._validate_repeat(value) is True


@pytest.mark.parametrize("value", ["-2", "1000", "abc", "1.5", "--"])
def test_repeat_box_rejects(value):
    assert main.App._validate_repeat(value) is False


def test_recording_start_and_stop(app):
    app.toggle_recording()
    assert app.status_var.get() == "Recording..."
    assert app.recorder.recording
    app.recorder.on_press(keyboard.KeyCode.from_char("a"))
    app.toggle_recording()
    assert app.status_var.get() == "Saved 1 events to recording.json"
    assert len(common.load_events()) == 1


def test_play_without_recording_file(app):
    app.toggle_player()
    assert app.status_var.get() == "recording.json not found - record something first"


def test_play_with_invalid_json(app):
    write_recording("{")
    app.toggle_player()
    assert app.status_var.get() == "recording.json is not valid JSON"


def test_play_with_empty_recording(app):
    write_recording("[]")
    app.toggle_player()
    assert app.status_var.get() == "Recording is empty"


@pytest.mark.parametrize("value", ["", "-"])
def test_play_rejects_incomplete_number(app, value):
    write_recording('[{"time": 0, "type": "move", "x": 1, "y": 1}]')
    app.repeat_var.set(value)
    app.toggle_player()
    assert app.status_var.get() == "Repeat must be a whole number"


@pytest.mark.parametrize("value", ["1000", "-2"])
def test_play_rejects_out_of_range(app, value):
    write_recording('[{"time": 0, "type": "move", "x": 1, "y": 1}]')
    app.repeat_var.set(value)
    app.toggle_player()
    assert app.status_var.get() == "Repeat must be between -1 and 999"


def test_play_then_back_to_ready(app, run_until):
    common.save_events([{"time": 0, "type": "move", "x": 1, "y": 1}])
    app.toggle_player()
    assert app.status_var.get() == "Playing..."
    run_until(app.root, lambda: app.status_var.get() == "Ready")
    assert app.log == [("mouse.move", (1, 1))]


def test_playback_error_is_shown(app, run_until, monkeypatch):
    def broken_dispatch(event):
        raise RuntimeError("boom")

    monkeypatch.setattr(app.player, "_dispatch", broken_dispatch)
    common.save_events([{"time": 0, "type": "move", "x": 1, "y": 1}])
    app.toggle_player()
    run_until(app.root, lambda: app.status_var.get() == "Playback failed: boom")
    assert not app.player.playing


def test_closing_while_playing_is_clean(app):
    # an exception in the player thread would fail this test (see pyproject)
    common.save_events(
        [
            {"time": 0, "type": "move", "x": 1, "y": 1},
            {"time": 0.2, "type": "move", "x": 2, "y": 2},
        ]
    )
    app.toggle_player()
    app.quit()
    app.player.thread.join(5)
    assert not app.player.playing


def test_play_in_reverse_status(app, run_until):
    common.save_events([{"time": 0, "type": "move", "x": 1, "y": 1}])
    app.repeat_var.set("-1")
    app.toggle_player()
    assert app.status_var.get() == "Playing - reverse"
    run_until(app.root, lambda: app.status_var.get() == "Ready")


def test_cannot_record_while_playing(app, run_until):
    common.save_events(
        [
            {"time": 0, "type": "move", "x": 1, "y": 1},
            {"time": 0.3, "type": "move", "x": 2, "y": 2},
        ]
    )
    app.toggle_player()
    app.toggle_recording()
    assert app.status_var.get() == "Player is running"
    assert not app.recorder.recording
    run_until(app.root, lambda: app.status_var.get() == "Ready")


def test_cannot_play_while_recording(app):
    app.toggle_recording()
    app.toggle_player()
    assert app.status_var.get() == "Recorder is running"
    assert not app.player.playing
    app.toggle_recording()


def test_toggle_player_again_stops_playback(app, run_until):
    common.save_events(
        [
            {"time": 0, "type": "move", "x": 1, "y": 1},
            {"time": 0.3, "type": "move", "x": 2, "y": 2},
        ]
    )
    app.toggle_player()
    app.toggle_player()
    assert app.status_var.get() == "Stopping..."
    run_until(app.root, lambda: app.status_var.get() == "Ready")


def test_hotkeys_are_not_recorded(app, run_until):
    a = keyboard.KeyCode.from_char("a")
    app.toggle_recording()
    app._on_press(a)
    app._on_release(a)
    app._on_press(keyboard.Key.f6)  # stops the recording via root.after
    app._on_release(keyboard.Key.f6)
    run_until(app.root, lambda: not app.recorder.recording)
    events = common.load_events()
    assert [(e["key"], e["pressed"]) for e in events] == [("a", True), ("a", False)]
    assert app.status_var.get() == "Saved 2 events to recording.json"


def test_esc_quits(app):
    app._on_press(keyboard.Key.esc)
    app.root.after(2000, app.root.quit)  # safety net
    app.root.mainloop()
    app.mouse_listener.stop.assert_called_once()
    app.kb_listener.stop.assert_called_once()


def test_quit_saves_a_running_recording(app):
    app.toggle_recording()
    app.recorder.on_press(keyboard.KeyCode.from_char("a"))
    app.quit()
    assert len(common.load_events()) == 1


def failing_save(events):
    raise PermissionError(13, "Permission denied")


def test_save_error_is_shown(app, monkeypatch):
    monkeypatch.setattr("recorder.save_events", failing_save)
    app.toggle_recording()
    app.toggle_recording()
    assert app.status_var.get() == "Could not save recording.json: Permission denied"
    assert not app.recorder.recording


def test_quit_closes_even_if_saving_fails(app, monkeypatch):
    monkeypatch.setattr("recorder.save_events", failing_save)
    app.toggle_recording()
    app.quit()
    app.kb_listener.stop.assert_called_once()


def test_play_with_unreadable_file(app, monkeypatch):
    def failing_load():
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(main, "load_events", failing_load)
    app.toggle_player()
    assert app.status_var.get() == "Could not read recording.json: Permission denied"


@pytest.mark.parametrize(
    "text, message",
    [
        ('{"a": 1}', "Invalid recording: expected a list of events"),
        (
            '[{"time": 0, "type": "jump"}]',
            "Invalid recording: event 0 has an unknown type",
        ),
    ],
)
def test_play_with_invalid_recording(app, text, message):
    write_recording(text)
    app.toggle_player()
    assert app.status_var.get() == message
    assert not app.player.playing


def record_two_clicks(app):
    """A click on something else, then (presumably) the click on Stop."""
    app.toggle_recording()
    app.recorder.on_click(5, 5, mouse.Button.left, True)
    app.recorder.on_click(5, 5, mouse.Button.left, False)
    app.recorder.on_click(300, 300, mouse.Button.left, True)
    app.recorder.on_click(300, 300, mouse.Button.left, False)


def release_event(x, y):
    button = SimpleNamespace(winfo_width=lambda: 100, winfo_height=lambda: 50)
    return SimpleNamespace(widget=button, x=x, y=y)


def test_mouse_click_on_stop_is_not_recorded(app):
    record_two_clicks(app)
    app._on_record_button_release(release_event(10, 10))
    app._record_button_command()
    assert [e["x"] for e in common.load_events()] == [5, 5]
    assert app.status_var.get() == "Saved 2 events to recording.json"


def test_stop_by_keyboard_keeps_the_last_click(app):
    record_two_clicks(app)
    app._record_button_command()  # Tab + Space: no mouse release first
    assert len(common.load_events()) == 4


def test_release_outside_the_button_is_not_a_click(app):
    app._on_record_button_release(release_event(150, 10))
    assert app._record_button_clicked is False


def test_stop_with_f6_keeps_every_click(app):
    record_two_clicks(app)
    app.toggle_recording()
    assert len(common.load_events()) == 4


def test_play_refuses_zero_repeats(app):
    write_recording('[{"time": 0, "type": "move", "x": 1, "y": 1}]')
    app.repeat_var.set("0")
    app.toggle_player()
    assert app.status_var.get() == "Repeat must be 1-999, or -1 for reverse"
    assert not app.player.playing
