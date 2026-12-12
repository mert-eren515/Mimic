"""Shared test helpers.

Nothing here ever sends real input: the player's mouse and keyboard
controllers are swapped for stubs that only write to a log.
"""

import gc
import threading
import time
import tkinter as tk
from unittest.mock import Mock

import pytest

import main
from player import Player


class StubMouse:
    def __init__(self, log):
        self.log = log
        self._position = (0, 0)

    @property
    def position(self):
        return self._position

    @position.setter
    def position(self, value):
        self._position = value
        self.log.append(("mouse.move", value))

    def press(self, button):
        self.log.append(("mouse.press", button))

    def release(self, button):
        self.log.append(("mouse.release", button))

    def scroll(self, dx, dy):
        self.log.append(("mouse.scroll", dx, dy))


class StubKeyboard:
    def __init__(self, log):
        self.log = log

    def press(self, key):
        self.log.append(("key.press", key))

    def release(self, key):
        self.log.append(("key.release", key))


def attach_stubs(player):
    """Replace the real controllers; returns the shared call log."""
    log = []
    player.mouse = StubMouse(log)
    player.keyboard = StubKeyboard(log)
    return log


@pytest.fixture(autouse=True)
def collect_old_tk_objects():
    """Free Tk variables left over from earlier tests here, on the main
    thread. If a player thread's garbage collection frees them instead,
    each one blocks that thread for ~1 s and timing-based tests fail."""
    gc.collect()


@pytest.fixture(autouse=True)
def isolated_cwd(tmp_path, monkeypatch):
    """recording.json is relative, so every test gets its own folder."""
    monkeypatch.chdir(tmp_path)
    return tmp_path


@pytest.fixture
def player():
    finished = threading.Event()
    errors = []

    def on_finish(error):
        errors.append(error)
        finished.set()

    p = Player(on_finish)
    p.log = attach_stubs(p)
    p.finished = finished
    p.errors = errors  # what on_finish received
    yield p
    p.stop()
    if p.thread is not None:
        p.thread.join(5)


@pytest.fixture
def app(monkeypatch):
    """An App with no global listeners and stubbed playback."""

    def fake_listeners(self):
        self.mouse_listener = Mock()
        self.kb_listener = Mock()

    monkeypatch.setattr(main.App, "_start_listeners", fake_listeners)
    root = tk.Tk()
    root.withdraw()
    a = main.App(root)
    a.log = attach_stubs(a.player)
    yield a
    a.player.stop()
    if a.player.thread is not None:
        a.player.thread.join(5)
    try:
        root.destroy()
    except tk.TclError:
        pass  # the test already closed the window


@pytest.fixture
def run_until():
    """Run the Tk main loop until cond() is true (or timeout)."""

    def run(root, cond, timeout=3.0):
        deadline = time.monotonic() + timeout

        def check():
            if cond() or time.monotonic() > deadline:
                root.quit()
            else:
                root.after(10, check)

        root.after(0, check)
        root.mainloop()
        assert cond(), "condition not reached before timeout"

    return run
