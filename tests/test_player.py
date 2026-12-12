import time

from pynput import keyboard, mouse


def move(t, x=0, y=0):
    return {"time": t, "type": "move", "x": x, "y": y}


def wait_finished(player, timeout=5):
    assert player.finished.wait(timeout), "on_finish was not called"
    player.thread.join(timeout)


def test_dispatches_every_event_type(player):
    events = [
        move(0, 1, 2),
        {"time": 0, "type": "click", "x": 3, "y": 4, "button": "left", "pressed": True},
        {
            "time": 0,
            "type": "click",
            "x": 3,
            "y": 4,
            "button": "left",
            "pressed": False,
        },
        {"time": 0, "type": "scroll", "x": 5, "y": 6, "dx": 0, "dy": -2},
        {"time": 0, "type": "key", "key": "a", "pressed": True},
        {"time": 0, "type": "key", "key": "a", "pressed": False},
        {"time": 0, "type": "key", "key": "shift", "pressed": True},
        {"time": 0, "type": "key", "key": "shift", "pressed": False},
    ]
    player.start(events, 1)
    wait_finished(player)
    assert player.log == [
        ("mouse.move", (1, 2)),
        ("mouse.move", (3, 4)),
        ("mouse.press", mouse.Button.left),
        ("mouse.move", (3, 4)),
        ("mouse.release", mouse.Button.left),
        ("mouse.move", (5, 6)),
        ("mouse.scroll", 0, -2),
        ("key.press", "a"),
        ("key.release", "a"),
        ("key.press", keyboard.Key.shift),
        ("key.release", keyboard.Key.shift),
    ]


def test_repeat_plays_the_recording_n_times(player):
    player.start([move(0, 1, 1), move(0.01, 2, 2)], 3)
    wait_finished(player)
    assert player.log == [("mouse.move", (1, 1)), ("mouse.move", (2, 2))] * 3


def test_repeat_zero_plays_nothing(player):
    player.start([move(0, 1, 1)], 0)
    wait_finished(player)
    assert player.log == []


def test_minus_one_plays_once_in_reverse(player):
    events = [
        {"time": 0.0, "type": "key", "key": "a", "pressed": True},
        move(0.02, 7, 8),
    ]
    player.start(events, -1)
    wait_finished(player)
    assert player.log == [("mouse.move", (7, 8)), ("key.release", "a")]


def test_events_wait_until_their_time(player):
    start = time.perf_counter()
    player.start([move(0), move(0.1)], 1)
    wait_finished(player)
    assert time.perf_counter() - start >= 0.09


def test_playing_is_true_only_while_running(player):
    assert not player.playing
    player.start([move(0), move(0.2)], 1)
    assert player.playing
    wait_finished(player)
    assert not player.playing


def test_on_finish_gets_none_after_normal_playback(player):
    player.start([move(0)], 1)
    wait_finished(player)
    assert player.errors == [None]


def test_error_during_playback_is_reported(player):
    bad_click = {"time": 0, "type": "click", "x": 0, "y": 0, "button": "nope"}
    bad_click["pressed"] = True
    player.start([bad_click], 1)
    wait_finished(player)
    assert len(player.errors) == 1
    assert isinstance(player.errors[0], KeyError)
    assert not player.playing


def test_stop_ends_playback_early(player):
    player.start([move(0, 1, 1), move(0.3, 2, 2), move(0.6, 3, 3)], 1)
    time.sleep(0.05)
    player.stop()
    wait_finished(player)
    assert len(player.log) < 3


def test_stop_is_quick_and_skips_the_rest(player):
    player.start([move(0, 1, 1), move(2.0, 2, 2)], 1)
    time.sleep(0.05)
    stopped_at = time.perf_counter()
    player.stop()
    wait_finished(player)
    assert time.perf_counter() - stopped_at < 0.5
    assert player.log == [("mouse.move", (1, 1))]


def test_stop_before_the_first_event(player):
    player.start([move(0.5, 1, 1)], 1)
    player.stop()
    wait_finished(player)
    assert player.log == []


def test_plays_keys_without_a_character(player):
    player.start([{"time": 0, "type": "key", "key": "<96>", "pressed": True}], 1)
    wait_finished(player)
    assert player.errors == [None]
    assert player.log[0] == ("key.press", keyboard.KeyCode.from_vk(96))


def test_stopping_releases_held_keys_and_buttons(player):
    events = [
        {"time": 0, "type": "key", "key": "shift", "pressed": True},
        {"time": 0, "type": "click", "x": 1, "y": 1, "button": "left", "pressed": True},
        {"time": 2.0, "type": "key", "key": "shift", "pressed": False},
    ]
    player.start(events, 1)
    time.sleep(0.05)
    player.stop()
    wait_finished(player)
    assert player.log[-2:] == [
        ("mouse.release", mouse.Button.left),
        ("key.release", keyboard.Key.shift),
    ]


def test_key_still_down_at_the_end_is_released(player):
    player.start([{"time": 0, "type": "key", "key": "a", "pressed": True}], 2)
    wait_finished(player)
    assert player.log == [
        ("key.press", "a"),
        ("key.press", "a"),
        ("key.release", "a"),
    ]


def test_released_keys_are_not_released_again(player):
    events = [
        {"time": 0, "type": "key", "key": "a", "pressed": True},
        {"time": 0, "type": "key", "key": "a", "pressed": False},
    ]
    player.start(events, 1)
    wait_finished(player)
    assert player.log == [("key.press", "a"), ("key.release", "a")]
