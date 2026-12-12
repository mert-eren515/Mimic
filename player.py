import threading
import time

from pynput import keyboard, mouse

from common import REVERSE, key_object, reverse_events

# Long waits are slept in slices this long so Stop takes effect quickly.
# (time.sleep, not Event.wait: on Windows Event.wait rounds up to ~15 ms,
# which would make mouse movement jerky.)
STOP_CHECK_INTERVAL = 0.05


class Player:
    def __init__(self, on_finish):
        self.on_finish = on_finish
        self.stop_event = threading.Event()
        self.thread = None
        self.mouse = mouse.Controller()
        self.keyboard = keyboard.Controller()

    @property
    def playing(self):
        return self.thread is not None and self.thread.is_alive()

    def start(self, events, repeat):
        self.stop_event.clear()
        self.thread = threading.Thread(
            target=self._run, args=(events, repeat), daemon=True
        )
        self.thread.start()

    def stop(self):
        self.stop_event.set()

    def _run(self, events, repeat):
        """Thread body. on_finish always gets called: with None, or the error."""
        try:
            self._play(events, repeat)
        except Exception as e:
            self.on_finish(e)
        else:
            self.on_finish(None)

    def _play(self, events, repeat):
        if repeat == REVERSE:  # play backwards, once
            events = reverse_events(events)
            passes = 1
        else:
            passes = repeat

        for _ in range(passes):
            if self.stop_event.is_set():
                break
            start = time.perf_counter()
            for e in events:
                # time each event from the start of the pass so delays don't add up
                if not self._wait_until(start + e["time"]):
                    break
                self._dispatch(e)

    def _wait_until(self, deadline):
        """Sleep until deadline (perf_counter time). False if stopped meanwhile."""
        while not self.stop_event.is_set():
            remaining = deadline - time.perf_counter()
            if remaining <= 0:
                return True
            time.sleep(min(remaining, STOP_CHECK_INTERVAL))
        return False

    def _dispatch(self, e):
        kind = e["type"]
        if kind == "move":
            self.mouse.position = (e["x"], e["y"])
        elif kind == "click":
            self.mouse.position = (e["x"], e["y"])
            button = mouse.Button[e["button"]]
            if e["pressed"]:
                self.mouse.press(button)
            else:
                self.mouse.release(button)
        elif kind == "scroll":
            self.mouse.position = (e["x"], e["y"])
            self.mouse.scroll(e["dx"], e["dy"])
        elif kind == "key":
            key = key_object(e["key"])
            if e["pressed"]:
                self.keyboard.press(key)
            else:
                self.keyboard.release(key)
