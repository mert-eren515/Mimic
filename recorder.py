import threading
import time

from common import MOVE_INTERVAL, key_name, save_events


def without_last_click(events):
    """Events up to (not including) the last left-button press."""
    for i in range(len(events) - 1, -1, -1):
        e = events[i]
        if e["type"] == "click" and e["button"] == "left" and e["pressed"]:
            return events[:i]
    return events


class Recorder:
    """Collects input events. The on_* callbacks run on pynput's listener
    threads while start/stop run on the UI thread, hence the lock."""

    def __init__(self):
        self._lock = threading.Lock()
        self.events = []
        self.recording = False
        self.t0 = 0.0
        self.last_move = 0.0

    def start(self):
        with self._lock:
            self.events = []
            self.t0 = time.perf_counter()
            self.last_move = 0.0
            self.recording = True

    def stop(self, drop_last_click=False):
        """Stop and save; returns the number of saved events.

        drop_last_click removes the final left click, i.e. the click on the
        app's own Stop button, so playback won't press that button again."""
        with self._lock:
            self.recording = False
            if drop_last_click:
                self.events = without_last_click(self.events)
            events = list(self.events)
        save_events(events)
        return len(events)

    def add(self, **event):
        with self._lock:
            if not self.recording:
                return
            t = round(time.perf_counter() - self.t0, 4)
            self.events.append({"time": t, **event})

    def on_move(self, x, y):
        with self._lock:
            if not self.recording:
                return
            now = time.perf_counter()
            if now - self.last_move < MOVE_INTERVAL:
                return
            self.last_move = now
        self.add(type="move", x=x, y=y)

    def on_click(self, x, y, button, pressed):
        self.add(type="click", x=x, y=y, button=button.name, pressed=pressed)

    def on_scroll(self, x, y, dx, dy):
        self.add(type="scroll", x=x, y=y, dx=dx, dy=dy)

    def on_press(self, key):
        self.add(type="key", key=key_name(key), pressed=True)

    def on_release(self, key):
        self.add(type="key", key=key_name(key), pressed=False)
