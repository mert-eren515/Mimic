import json
import tkinter as tk

from pynput import keyboard, mouse

from common import (
    MAX_REPEAT,
    MIN_REPEAT,
    RECORDING_FILE,
    REVERSE,
    check_events,
    load_events,
)
from player import Player
from recorder import Recorder

INFO = (
    "Press ESC to quit\n"
    "Please don't use your mouse when Player is playing\n"
    "\n"
    f"Maximum repeat is {MAX_REPEAT} and if you want it to\n"
    f"play it in reverse write {REVERSE} in Repeat"
)


def parse_repeat(text):
    """Repeat box text -> int. Raises ValueError with a message for the user."""
    try:
        repeat = int(text)
    except ValueError:
        raise ValueError("Repeat must be a whole number") from None
    if not MIN_REPEAT <= repeat <= MAX_REPEAT:
        raise ValueError(f"Repeat must be between {MIN_REPEAT} and {MAX_REPEAT}")
    if repeat == 0:
        raise ValueError(f"Repeat must be 1-{MAX_REPEAT}, or {REVERSE} for reverse")
    return repeat


class App:
    def __init__(self, root):
        self.root = root
        self.closing = False
        root.title("Mimic")
        root.resizable(False, False)

        self.recorder = Recorder()
        self.player = Player(self._player_finished)

        self._build_ui()
        self._start_listeners()
        root.protocol("WM_DELETE_WINDOW", self.quit)

    # -- ui ---------------------------------------------------------------
    def _build_ui(self):
        root = self.root
        root.columnconfigure(0, weight=1)

        tk.Label(root, text=INFO, justify="left").grid(
            row=0, column=0, sticky="nw", padx=16, pady=(14, 0)
        )

        repeat_box = tk.Frame(root)
        repeat_box.grid(row=0, column=1, sticky="ne", padx=16, pady=(14, 0))

        tk.Label(repeat_box, text="Repeat:").grid(row=0, column=0, padx=(0, 6))

        vcmd = (root.register(self._validate_repeat), "%P")
        self.repeat_var = tk.StringVar(value="1")
        tk.Entry(
            repeat_box,
            textvariable=self.repeat_var,
            width=6,
            justify="right",
            validate="key",
            validatecommand=vcmd,
        ).grid(row=0, column=1)

        self.status_var = tk.StringVar(value="Ready")
        tk.Label(root, textvariable=self.status_var, fg="#555").grid(
            row=1, column=0, columnspan=2, sticky="w", padx=16, pady=(18, 0)
        )

        buttons = tk.Frame(root)
        buttons.grid(row=2, column=0, columnspan=2, pady=(24, 18))

        self._record_button_clicked = False
        record_button = tk.Button(
            buttons,
            text="Start/Stop\nRecording (F6)",
            width=20,
            height=3,
            command=self._record_button_command,
        )
        record_button.grid(row=0, column=0, padx=18)
        record_button.bind("<ButtonRelease-1>", self._on_record_button_release)

        tk.Button(
            buttons,
            text="Start/Stop Player\n(F7)",
            width=20,
            height=3,
            command=self.toggle_player,
        ).grid(row=0, column=1, padx=18)

    @staticmethod
    def _validate_repeat(value):
        """Called on every keystroke. Lets through half-typed values ("", "-",
        or "0" while editing "10"); parse_repeat has the final say on Play."""
        if value in ("", "-"):
            return True
        try:
            return MIN_REPEAT <= int(value) <= MAX_REPEAT
        except ValueError:
            return False

    def set_status(self, text):
        self.status_var.set(text)

    # -- global hotkeys ---------------------------------------------------
    def _start_listeners(self):
        self.mouse_listener = mouse.Listener(
            on_move=self.recorder.on_move,
            on_click=self.recorder.on_click,
            on_scroll=self.recorder.on_scroll,
        )
        self.kb_listener = keyboard.Listener(
            on_press=self._on_press, on_release=self._on_release
        )
        self.mouse_listener.start()
        self.kb_listener.start()

    def _on_press(self, key):
        # hotkeys control the app and are never recorded
        if key == keyboard.Key.f6:
            self.root.after(0, self.toggle_recording)
        elif key == keyboard.Key.f7:
            self.root.after(0, self.toggle_player)
        elif key == keyboard.Key.esc:
            self.root.after(0, self.quit)
        else:
            self.recorder.on_press(key)

    def _on_release(self, key):
        if key in (keyboard.Key.f6, keyboard.Key.f7, keyboard.Key.esc):
            return
        self.recorder.on_release(key)

    # -- record button ----------------------------------------------------
    def _on_record_button_release(self, event):
        # Runs just before Tk calls the button's command, which it does only
        # if the pointer is still on the button. The recorder has seen this
        # click too (pynput gets it before Tk does).
        w = event.widget
        inside = 0 <= event.x < w.winfo_width() and 0 <= event.y < w.winfo_height()
        self._record_button_clicked = inside

    def _record_button_command(self):
        # a mouse click on Stop must not end up in the recording; the button
        # can also be pressed with the keyboard (Tab + Space), then keep all
        clicked, self._record_button_clicked = self._record_button_clicked, False
        self.toggle_recording(drop_last_click=clicked)

    # -- actions ----------------------------------------------------------
    def toggle_recording(self, drop_last_click=False):
        if self.player.playing:
            self.set_status("Player is running")
            return
        if self.recorder.recording:
            try:
                count = self.recorder.stop(drop_last_click)
            except OSError as e:
                self.set_status(f"Could not save {RECORDING_FILE}: {e.strerror or e}")
                return
            self.set_status(f"Saved {count} events to {RECORDING_FILE}")
        else:
            self.recorder.start()
            self.set_status("Recording...")

    def toggle_player(self):
        if self.recorder.recording:
            self.set_status("Recorder is running")
            return
        if self.player.playing:
            self.player.stop()
            self.set_status("Stopping...")
            return

        try:
            repeat = parse_repeat(self.repeat_var.get())
        except ValueError as e:
            self.set_status(str(e))
            return

        try:
            events = load_events()
            check_events(events)
        except FileNotFoundError:
            self.set_status(f"{RECORDING_FILE} not found - record something first")
            return
        except OSError as e:
            self.set_status(f"Could not read {RECORDING_FILE}: {e.strerror or e}")
            return
        except json.JSONDecodeError:  # must come before ValueError (its base class)
            self.set_status(f"{RECORDING_FILE} is not valid JSON")
            return
        except ValueError as e:
            self.set_status(f"Invalid recording: {e}")
            return
        if not events:
            self.set_status("Recording is empty")
            return

        self.player.start(events, repeat)
        self.set_status("Playing - reverse" if repeat == REVERSE else "Playing...")

    def _player_finished(self, error):
        # called from the player thread: update the UI on the main thread
        if self.closing:
            return
        text = "Ready" if error is None else f"Playback failed: {error}"
        try:
            self.root.after(0, lambda: self.set_status(text))
        except (RuntimeError, tk.TclError):
            pass  # the window was closed in the meantime

    # -- quit -------------------------------------------------------------
    def quit(self):
        self.closing = True
        self.player.stop()
        if self.recorder.recording:
            try:
                self.recorder.stop()
            except OSError:
                pass  # nowhere left to show it; close anyway
        self.mouse_listener.stop()
        self.kb_listener.stop()
        self.root.destroy()


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
